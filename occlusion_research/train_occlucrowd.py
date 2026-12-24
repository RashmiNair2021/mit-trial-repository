"""Train and test OccluCrowdFormer on ShanghaiTech with count-preserving occluders.

  python train_occlucrowd.py --data /path/to/ShanghaiTech --placement independent
  python train_occlucrowd.py --self-test          # synthetic images, a few minutes on a CPU

--placement   independent  occluders placed without looking at the annotations (proposed)
              anchored     occluders centred on annotated heads (the common practice, for comparison)
              none         no occluders in training
Everything else is identical between the three, so their difference is the effect of placement.

Rules the code enforces
  * The ground-truth count never changes: people behind an occluder still count.
  * The network receives the image only. Masks are used in the training loss and for scoring.
  * The checkpoint is chosen on CLEAN validation images; test images are used once, at the end.
  * Test occluders use shapes never seen in training, and the same ones for every model.

Severity is the share of the IMAGE AREA covered. Results at a given severity are comparable with
another study only if it uses the same occluded images.
"""
import argparse, copy, glob, json, math, os, time

import cv2
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from PIL import Image
from scipy.io import loadmat
from torch.utils.data import DataLoader, Dataset

from reference_model import STRIDE, OccluCrowdFormer

cv2.setNumThreads(0)
MEAN, STD = np.float32([.485, .456, .406]), np.float32([.229, .224, .225])
SEVERITIES = [0, 10, 20, 30, 40, 50, 60, 70]
TRAIN_SHAPES, TEST_SHAPES = ("panel", "pole", "polygon"), ("tree", "vehicle", "umbrella")


# ---------------------------------------------------------------- data
def find_split(root, part, split):
    for d in sorted(glob.glob(os.path.join(root, "**", f"{split}_data"), recursive=True)):
        if f"part_{part}".lower() in d.lower():
            gt = [g for g in glob.glob(os.path.join(d, "ground*truth*")) if os.path.isdir(g)]
            if gt and os.path.isdir(os.path.join(d, "images")):
                items = []
                for f in sorted(glob.glob(os.path.join(d, "images", "*.jpg"))):
                    n = os.path.splitext(os.path.basename(f))[0]
                    items.append((f, os.path.join(gt[0], f"GT_{n}.mat")))
                return items
    raise SystemExit(f"Could not find part_{part}*/{split}_data with images and ground truth under {root}")


def read(item, max_side=2048):
    img = np.asarray(Image.open(item[0]).convert("RGB"))
    pts = np.asarray(loadmat(item[1])["image_info"][0, 0][0, 0][0], np.float32).reshape(-1, 2)
    s = max_side / max(img.shape[:2])
    if s < 1:
        img, pts = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), pts * s
    return img, pts


def to_tensor(img):
    return torch.from_numpy(((img.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1).copy())


def cells(pts, h, w):
    """Head count per stride-8 cell. Points on or past the border go to the nearest cell, so none is lost."""
    g = np.zeros((h // STRIDE, w // STRIDE), np.float32)
    if len(pts):
        x = np.clip(pts[:, 0] // STRIDE, 0, g.shape[1] - 1).astype(int)
        y = np.clip(pts[:, 1] // STRIDE, 0, g.shape[0] - 1).astype(int)
        np.add.at(g, (y, x), 1)
    return g


# ---------------------------------------------------------------- occluders
def draw(rng, kind, h, w):
    """Procedural occluder: uint8 colour patch and boolean mask, both h x w."""
    a = np.zeros((h, w), np.uint8)
    col = rng.integers(20, 236, 3).astype(float)
    if kind == "pole":
        k = max(4, w // 5); a[:, w // 2 - k // 2: w // 2 - k // 2 + k] = 1
    elif kind == "polygon":
        t = np.sort(rng.uniform(0, 2 * np.pi, rng.integers(5, 10))); r = rng.uniform(.6, 1, len(t))
        cv2.fillPoly(a, [np.stack([w / 2 * (1 + r * np.cos(t)), h / 2 * (1 + r * np.sin(t))], 1).astype(np.int32)], 1)
    elif kind == "tree":
        col = np.array([rng.integers(20, 90), rng.integers(70, 150), rng.integers(20, 80)], float)
        for _ in range(14):
            c = (int(rng.uniform(.2, .8) * w), int(rng.uniform(.15, .6) * h))
            cv2.circle(a, c, max(2, int(rng.uniform(.12, .25) * min(h, w))), 1, -1)
        a[h // 2:, int(.44 * w): int(.56 * w) + 1] = 1
    elif kind == "vehicle":
        a[int(.3 * h):int(.9 * h)] = 1; a[int(.02 * h):int(.3 * h) + 1, int(.15 * w):int(.85 * w)] = 1
        for x in (.22, .78): cv2.circle(a, (int(x * w), int(.87 * h)), max(2, int(.12 * h)), 1, -1)
    elif kind == "umbrella":
        cv2.ellipse(a, (w // 2, int(.6 * h)), (w // 2, int(.58 * h)), 0, 180, 360, 1, -1)
        a[int(.55 * h):, w // 2 - max(1, w // 60): w // 2 + max(1, w // 60) + 1] = 1
    else:
        a[:] = 1
    yy, xx = np.mgrid[0:h, 0:w]
    shade = 1 + rng.uniform(-.35, .35) * (yy / h - .5) + rng.uniform(-.35, .35) * (xx / w - .5)
    if rng.random() < .5:
        shade = shade * np.where(((xx + yy * rng.integers(0, 2)) // rng.integers(6, 40)) % 2, 1, rng.uniform(.5, .9))
    if kind == "vehicle":
        shade[int(.08 * h):int(.28 * h), int(.2 * w):int(.8 * w)] *= .4
    grain = cv2.resize(rng.normal(0, 1, (h // 4 + 1, w // 4 + 1)).astype(np.float32), (w, h)) * (28 if kind == "tree" else 9)
    return np.clip(col * shade[..., None] + grain[..., None], 0, 255).astype(np.uint8), a.astype(bool)


def paste(img, mask, rng, kinds, h, w, cy, cx):
    H, W = mask.shape
    h, w = max(12, int(h)), max(12, int(w))
    patch, a = draw(rng, kinds[rng.integers(len(kinds))], h, w)
    t, l = int(cy - h / 2), int(cx - w / 2)
    y0, x0, y1, x1 = max(t, 0), max(l, 0), min(t + h, H), min(l + w, W)
    if y1 <= y0 or x1 <= x0: return 0
    a, patch = a[y0 - t:y1 - t, x0 - l:x1 - l], patch[y0 - t:y1 - t, x0 - l:x1 - l]
    img[y0:y1, x0:x1][a] = patch[a]
    m = mask[y0:y1, x0:x1]; new = int((a & ~m).sum()); m |= a
    return new


def occlude(img, rng, cover, kinds, anchors=None):
    """Cover about `cover` of the image. With anchors (head points) occluders are centred on people."""
    img, mask = img.copy(), np.zeros(img.shape[:2], bool)
    H, W = mask.shape
    goal, done = cover * H * W, 0
    for _ in range(600):
        left = goal - done
        if left <= .01 * H * W and done: break
        side = min(rng.uniform(.12, .45) * min(H, W), 1.25 * math.sqrt(max(left, 200)))
        r = math.exp(rng.uniform(-.5, .5))
        # Centres may fall anywhere in the image, regardless of where people are, unless anchored.
        cy, cx = (anchors[rng.integers(len(anchors))][::-1] if anchors is not None and len(anchors)
                  else (rng.uniform(0, H), rng.uniform(0, W)))
        done += paste(img, mask, rng, kinds, side * r, side / r, cy, cx)
        if anchors is not None and _ > 60: anchors = None      # heads all covered: fill the rest freely
    return img, mask


class Crops(Dataset):
    def __init__(self, items, a):
        self.a, self.epoch, self.items = a, 0, items
        self.mem = [read(i) for i in items]

    def __len__(self): return len(self.mem) * self.a.crops

    def __getitem__(self, i):
        a, rng = self.a, np.random.default_rng((self.a.seed, self.epoch, i))
        img, pts = self.mem[i % len(self.mem)]
        s = max(rng.uniform(.75, 1.25), a.crop / min(img.shape[:2]))
        h, w = (max(a.crop, round(x * s)) for x in img.shape[:2])
        y, x = rng.integers(0, h - a.crop + 1), rng.integers(0, w - a.crop + 1)
        img, pts = cv2.resize(img, (w, h))[y:y + a.crop, x:x + a.crop], pts * s - np.float32([x, y])
        pts = pts[((pts >= 0) & (pts < a.crop)).all(1)]
        if rng.random() < .5: img, pts = img[:, ::-1], np.stack([a.crop - 1e-3 - pts[:, 0], pts[:, 1]], 1)
        img = np.clip(img.astype(np.float32) * rng.uniform(.7, 1.3) + rng.uniform(-25, 25), 0, 255)
        if rng.random() < .1: img = np.repeat(img.mean(2, keepdims=True), 3, 2)
        img = img.astype(np.uint8)
        if a.placement == "none":
            occ, mask = img, np.zeros(img.shape[:2], bool)
        else:
            occ, mask = occlude(img, rng, rng.uniform(.05, .7), TRAIN_SHAPES, pts if a.placement == "anchored" else None)
        return to_tensor(img), to_tensor(occ), torch.from_numpy(mask.astype(np.float32))[None], \
            torch.from_numpy(cells(pts, a.crop, a.crop))[None], torch.from_numpy(np.asarray(pts, np.float32))


def collate(b):
    c = list(zip(*b)); return [torch.stack(x) for x in c[:4]] + [list(c[4])]


class TestSet(Dataset):
    """Same occluded images for every model. The generator never receives the head points."""

    def __init__(self, items, conditions, sites=0, variants=3):
        self.items = items
        self.jobs = [(i, s, v) for i in range(len(items)) for s in conditions for v in range(variants if s else 1)]
        self.jobs += [(i, -1, v) for i in range(len(items)) for v in range(sites)]   # -1: one occluder per image

    def __len__(self): return len(self.jobs)

    def __getitem__(self, j):
        i, s, v = self.jobs[j]
        img, pts = read(self.items[i]); rng = np.random.default_rng((77, i, s + 1, v))
        H, W = img.shape[:2]; mask = np.zeros((H, W), bool)
        if s > 0: img, mask = occlude(img, rng, s / 100, TEST_SHAPES)
        elif s < 0:
            img = img.copy(); k = rng.uniform(.15, .35) * min(H, W)
            paste(img, mask, rng, TEST_SHAPES, k, k, rng.uniform(k / 2, H - k / 2), rng.uniform(k / 2, W - k / 2))
        h, w = -(-H // 32) * 32, -(-W // 32) * 32
        img, mask = (np.pad(x, ((0, h - H), (0, w - W)) + ((0, 0),) * (x.ndim - 2)) for x in (img, mask))
        return to_tensor(img), torch.from_numpy(mask.astype(np.float32))[None], torch.from_numpy(cells(pts, h, w))[None], \
            len(pts), float(mask.sum() / (H * W)), j


# ---------------------------------------------------------------- loss
def bayesian_loss(d, pts, keep=None, sigma=8.0, bg=.15):
    """Point-supervised Bayesian loss (Ma et al., ICCV 2019) with a background term.
    keep: cells to score; density elsewhere is ignored here and handled by region_loss."""
    b, _, h, w = d.shape
    ys, xs = (torch.arange(n, device=d.device) * STRIDE + STRIDE / 2 for n in (h, w))
    grid = torch.stack([xs.repeat(h), ys.repeat_interleave(w)], 1).float()
    tot = d.sum() * 0
    for i in range(b):
        v, p = d[i].flatten(), pts[i]
        if keep is not None: v = v * keep[i].flatten()
        if len(p) == 0: tot = tot + v.sum(); continue
        dist = torch.cdist(p, grid) ** 2
        near = dist.min(0, keepdim=True).values
        dist = torch.cat([dist, (min(h, w) * STRIDE * bg) ** 2 / (near + 1e-5)])
        e = (torch.softmax(-dist / (2 * sigma ** 2), 0) * v).sum(1)
        tot = tot + (1 - e[:-1]).abs().sum() + e[-1].abs()
    return tot / b


def region_loss(d, gt, m, block=8):
    """Squared count error behind occluders, over blocks and in total. Its minimiser is the EXPECTED
    number of hidden people, which is why it is squared and why it replaces the L1 loss there."""
    dm, gm = d * m, gt * m
    n, p = gm.sum((1, 2, 3)), dm.sum((1, 2, 3))
    k = lambda x: F.avg_pool2d(x, block, divisor_override=1)
    local = ((k(dm) - k(gm)) ** 2).sum((1, 2, 3))
    return (((p - n) ** 2 + local) / (n + 1)).mean()


def cell_mask(mask): return (F.avg_pool2d(mask, STRIDE) > .5).float()


def losses(net, clean, occ, mask, gt, pts, placement, amp):
    dev = clean.device.type
    def run(x):
        with torch.autocast(dev, torch.float16, enabled=amp): return net(x)["total"]
    d = run(clean).float()
    if placement == "none": return bayesian_loss(d, pts), torch.zeros(())
    o, m = run(occ).float(), cell_mask(mask)
    vis = []
    for i, p in enumerate(pts):
        c = (p // STRIDE).long().clamp(0, m.shape[-1] - 1)
        vis.append(p[m[i, 0, c[:, 1], c[:, 0]] == 0])
    base, reg = .5 * (bayesian_loss(d, pts) + bayesian_loss(o, vis, 1 - m)), region_loss(o, gt, m)
    return base + reg, reg.detach()


# ---------------------------------------------------------------- evaluation
@torch.no_grad()
def evaluate(net, ds, a, name):
    net.eval(); rows = []
    dl = DataLoader(ds, batch_size=1, num_workers=a.workers)
    for img, mask, gt, n, cov, j in dl:
        with torch.autocast(a.device, torch.float16, enabled=a.device == "cuda"):
            d = net(img.to(a.device, memory_format=torch.channels_last))["total"].float().cpu()
        i, s, v = ds.jobs[int(j)]; m = cell_mask(mask)
        rows.append(dict(model=name, image=os.path.basename(ds.items[i][0]), severity=s, variant=v, gt=int(n),
                         pred=d.sum().item(), hidden=(gt * m).sum().item(), pred_hidden=(d * m).sum().item(), covered=float(cov)))
    return pd.DataFrame(rows)


def summarise(p):
    c = p[p.severity >= 0].assign(e=lambda x: x["pred"] - x["gt"])
    t = c.groupby("severity").agg(MAE=("e", lambda e: e.abs().mean()), RMSE=("e", lambda e: (e ** 2).mean() ** .5),
                                  bias=("e", "mean"), covered=("covered", "mean"), hidden=("hidden", "mean"))
    out, s = {}, p[p.severity < 0]
    if len(s):
        full, empty = s[s.hidden > 0], s[s.hidden == 0]
        out = dict(recovery=float(full.pred_hidden.sum() / full.hidden.sum()) if len(full) else None, sites_with_people=len(full),
                   hallucination=float(empty.pred_hidden.mean()) if len(empty) else None, empty_sites=len(empty))
    return t, out


# ---------------------------------------------------------------- training
def main(a):
    a.device = "cuda" if torch.cuda.is_available() else "cpu"
    name = a.name or f"{a.placement}-s{a.seed}"
    out = os.path.join(a.out, name); os.makedirs(out, exist_ok=True)
    torch.manual_seed(a.seed); torch.backends.cudnn.benchmark = True
    train, test = find_split(a.data, a.part, "train"), find_split(a.data, a.part, "test")
    order = np.random.default_rng(2026).permutation(len(train))       # same split for every seed and placement
    nv = max(1, len(train) // 10); val = [train[i] for i in order[:nv]]; train = [train[i] for i in order[nv:]]
    if a.limit_test: test = test[:a.limit_test]
    heads = sum(len(read(i)[1]) for i in train + val + test)
    print(f"{name} on {a.device}: {len(train)} train, {len(val)} validation, {len(test)} test images; {heads:,} heads")

    net = OccluCrowdFormer(weights="DEFAULT" if a.pretrained else None)
    torch.nn.init.constant_(net.density[-1].bias, -4.5)               # start near 0.01 people per cell
    for p in (*net.partition.parameters(), *net.dispersion.parameters()): p.requires_grad_(False)   # not used on ShanghaiTech
    for s in net.stages[:a.freeze]:
        for p in s.parameters(): p.requires_grad_(False)
    net = net.to(a.device).to(memory_format=torch.channels_last)
    enc = [p for p in net.stages.parameters() if p.requires_grad]; ids = {id(p) for p in enc}
    head = [p for p in net.parameters() if p.requires_grad and id(p) not in ids]
    opt = torch.optim.AdamW([dict(params=enc, lr=a.lr), dict(params=head, lr=a.lr * a.head_lr)], weight_decay=1e-4)
    ds = Crops(train, a)
    per = max(1, len(ds) // a.batch); total = a.epochs * per; warm = max(1, min(per * 3, total // 10))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / warm, .01 + .99 * .5 * (1 + math.cos(math.pi * min(1, s / total)))))
    amp = a.device == "cuda"; scaler = torch.amp.GradScaler(enabled=amp)
    ema, start, best, log = copy.deepcopy(net).eval(), 0, math.inf, []
    last, bestf = os.path.join(out, "last.pt"), os.path.join(out, "best.pt")
    if os.path.exists(last):
        k = torch.load(last, map_location=a.device, weights_only=True)
        if k["epochs"] != a.epochs: raise SystemExit(f"{last} is from a {k['epochs']}-epoch run. Use another --name.")
        net.load_state_dict(k["net"]); ema.load_state_dict(k["ema"]); opt.load_state_dict(k["opt"]); sched.load_state_dict(k["sched"])
        scaler.load_state_dict(k["scaler"]); start, best, log = k["epoch"], k["best"], k["log"]; print("resumed at epoch", start)
    vset, step = TestSet(val, [0]), start * per
    for ep in range(start, a.epochs):
        ds.epoch = ep; net.train(); t0, tot, reg, nb = time.time(), 0., 0., 0
        g = torch.Generator().manual_seed(a.seed * 10007 + ep)
        for clean, occ, mask, gt, pts in DataLoader(ds, a.batch, shuffle=True, drop_last=len(ds) >= a.batch, num_workers=a.workers, collate_fn=collate, generator=g):
            clean, occ, mask, gt = (x.to(a.device, non_blocking=True) for x in (clean, occ, mask, gt))
            loss, r = losses(net, clean, occ, mask, gt, [p.to(a.device) for p in pts], a.placement, amp)
            if not torch.isfinite(loss): raise SystemExit(f"Loss became {loss.item()} at epoch {ep + 1}. Lower --lr.")
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(enc + head, 5 * a.batch); scaler.step(opt); scaler.update(); sched.step(); step += 1
            decay = min(a.ema, (1 + step) / (10 + step))
            with torch.no_grad():
                for e, p in zip(ema.parameters(), net.parameters()): e.lerp_(p, 1 - decay)
            tot += loss.item(); reg += r.item(); nb += 1
        line = dict(epoch=ep + 1, loss=tot / nb, region=reg / nb, minutes=(time.time() - t0) / 60)
        if (ep + 1) % a.eval_every == 0 or ep + 1 == a.epochs:
            v = evaluate(ema, vset, a, name); line["val_mae"] = float((v["pred"] - v["gt"]).abs().mean())
            if line["val_mae"] < best: best = line["val_mae"]; torch.save(ema.state_dict(), bestf)
        log.append(line); print("  ".join(f"{k} {x:.3g}" if isinstance(x, float) else f"{k} {x}" for k, x in line.items()), flush=True)
        torch.save(dict(net=net.state_dict(), ema=ema.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), scaler=scaler.state_dict(),
                        epoch=ep + 1, best=best, log=log, epochs=a.epochs), last + ".tmp"); os.replace(last + ".tmp", last)
    pd.DataFrame(log).to_csv(os.path.join(out, "log.csv"), index=False)

    ema.load_state_dict(torch.load(bestf, map_location=a.device, weights_only=True))
    p = evaluate(ema, TestSet(test, SEVERITIES, a.sites, a.variants), a, name)
    p[p.severity >= 0].to_csv(os.path.join(out, "predictions.csv"), index=False)
    p[p.severity < 0].to_csv(os.path.join(out, "sites.csv"), index=False)
    t, s = summarise(p); t.to_csv(os.path.join(out, "metrics.csv"))
    json.dump(dict(args=vars(a), heads=heads, best_val_mae=best, **s), open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(t.round(2).to_string()); print(s); return p


def fake_dataset(root, n=(24, 8), hw=(256, 320), seed=0):
    """Tiny synthetic scenes in ShanghaiTech format. For testing the code only."""
    from scipy.io import savemat
    rng = np.random.default_rng(seed)
    for split, k in zip(("train", "test"), n):
        d = os.path.join(root, "part_B", f"{split}_data")
        os.makedirs(d + "/images", exist_ok=True); os.makedirs(d + "/ground-truth", exist_ok=True)
        for i in range(k):
            img = np.full((*hw, 3), rng.integers(120, 200), np.uint8); c = rng.integers(5, 60)
            pts = np.stack([rng.uniform(6, hw[1] - 6, c), rng.uniform(6, hw[0] - 6, c)], 1)
            for x, y in pts: cv2.circle(img, (int(x), int(y)), 5, (30, 30, 30), -1)
            Image.fromarray(img).save(f"{d}/images/IMG_{i + 1}.jpg", quality=95)
            inner = np.empty((1, 1), dtype=[("location", object), ("number", object)]); inner[0, 0] = (pts, c)
            o = np.empty((1, 1), dtype=object); o[0, 0] = inner; savemat(f"{d}/ground-truth/GT_IMG_{i + 1}.mat", {"image_info": o})


def self_test(parser):
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        fake_dataset(t)
        # occluders: right coverage, no use of labels, anchoring really does cover more people
        rng, img = np.random.default_rng(0), np.zeros((384, 512, 3), np.uint8)
        for s in SEVERITIES[1:]:
            c = np.mean([occlude(img, rng, s / 100, TEST_SHAPES)[1].mean() for _ in range(10)])
            assert abs(c - s / 100) < .03, (s, c)
        pts = np.stack([rng.uniform(0, 120, 60), rng.uniform(0, 120, 60)], 1).astype(np.float32)
        hid = [np.mean([(cells(pts, 384, 512) * cell_mask(torch.from_numpy(occlude(img, rng, .2, TRAIN_SHAPES, q)[1][None, None].astype(np.float32)))[0, 0].numpy()).sum()
                        for _ in range(40)]) / 60 for q in (None, pts)]
        print(f"people hidden at 20% coverage: independent {hid[0]:.2f}, anchored {hid[1]:.2f}"); assert hid[1] > 2 * hid[0]
        assert cells(np.float32([[-3, 5], [600, 400]]), 384, 512).sum() == 2
        # Bayesian loss: near zero for correct density, larger when people are missed or invented
        p = [torch.tensor([[60., 60.], [180., 100.]])]; g = torch.from_numpy(cells(p[0].numpy(), 256, 256))[None, None]
        L = [bayesian_loss(x, p).item() for x in (g, g * 0, g + .01)]; print("Bayesian loss (right, missed, invented):", [round(x, 2) for x in L])
        assert L[0] < .1 and L[1] > 1.9 and L[2] > 1
        res = {}
        for pl in ("none", "anchored", "independent"):
            a = parser.parse_args(["--data", t, "--placement", pl, "--epochs", "2", "--crop", "256", "--batch", "4", "--no-pretrained", "--workers", "2",
                                   "--out", t + "/runs", "--sites", "2", "--eval-every", "1"])
            res[pl] = main(a)
        k = ["image", "severity", "variant", "gt", "hidden", "covered"]
        assert res["none"][k].equals(res["independent"][k]) and res["none"][k].equals(res["anchored"][k])
        main(a)                                                       # finished run resumes and repeats its evaluation
        assert (res["independent"].groupby("image")["gt"].nunique() == 1).all()
    print("\nSelf-test passed. The numbers above mean nothing: two epochs on synthetic dots.")


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("--data", default="."); q.add_argument("--part", default="B", choices=["A", "B"])
    q.add_argument("--placement", default="independent", choices=["independent", "anchored", "none"])
    q.add_argument("--epochs", type=int, default=150); q.add_argument("--crop", type=int, default=384, help="multiple of 64")
    q.add_argument("--crops", type=int, default=2, help="crops per image per epoch"); q.add_argument("--batch", type=int, default=8)
    q.add_argument("--lr", type=float, default=5e-5, help="encoder learning rate"); q.add_argument("--head-lr", type=float, default=5, help="head multiplier")
    q.add_argument("--ema", type=float, default=.998); q.add_argument("--freeze", type=int, default=0, help="encoder stages to freeze (of 8)")
    q.add_argument("--seed", type=int, default=0); q.add_argument("--workers", type=int, default=2)
    q.add_argument("--eval-every", type=int, default=5); q.add_argument("--sites", type=int, default=4, help="single-occluder tests per image")
    q.add_argument("--variants", type=int, default=3, help="occluded versions per image and severity")
    q.add_argument("--limit-test", type=int, default=0); q.add_argument("--out", default="runs"); q.add_argument("--name", default="")
    q.add_argument("--no-pretrained", dest="pretrained", action="store_false"); q.add_argument("--self-test", action="store_true")
    z = q.parse_args()
    if z.crop % 64: q.error("--crop must be a multiple of 64")
    self_test(q) if z.self_test else main(z)
