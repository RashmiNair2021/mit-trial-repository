"""Train and test OccluCrowdFormer on ShanghaiTech or UCF-QNRF with count-preserving occluders.

  python train_occlucrowd.py --data /path/to/ShanghaiTech --placement independent
  python train_occlucrowd.py --data /path/to/UCF-QNRF_ECCV18 --part QNRF --crop 512 --crops 1
  python train_occlucrowd.py --self-test          # synthetic images, a few minutes on a CPU

--placement   independent  occluders placed without looking at the annotations (proposed)
              anchored     occluders centred on annotated heads (the common practice, for comparison)
              none         no occluders in training
Everything else is identical between the three, so their difference is the effect of placement.

Rules the code enforces
  * The ground-truth count never changes: people behind an occluder still count.
  * The network receives the image only. Masks are used only for scoring.
  * The checkpoint is chosen on CLEAN validation images; test images are used once, at the end.
  * Test occluders use shapes never seen in training, and the same ones for every model.

Severity is the share of the IMAGE AREA covered. Results at a given severity are comparable with
another study only if it uses the same occluded images.
"""
import argparse, copy, glob, hashlib, json, math, os, time
from concurrent.futures import ThreadPoolExecutor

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
    """[(image, annotation), ...]. part: A or B (ShanghaiTech) or QNRF."""
    if part == "QNRF":
        for d in sorted(glob.glob(os.path.join(root, "**", split.capitalize()), recursive=True) + glob.glob(os.path.join(root, "**", split), recursive=True)):
            items = [(f, os.path.splitext(f)[0] + "_ann.mat") for f in sorted(glob.glob(os.path.join(d, "*.jpg")))]
            if not items:  # Kaggle copy: train/images/img_0001.jpg and train/gt/img_0001_ann.mat
                items = [(f, os.path.join(d, "gt", os.path.splitext(os.path.basename(f))[0] + "_ann.mat")) for f in sorted(glob.glob(os.path.join(d, "images", "*.jpg")))]
            if items and all(os.path.exists(m) for _, m in items):
                want = {"train": 1201, "test": 334}[split]
                if len(items) != want: print(f"WARNING: {len(items)} {split} images; the official UCF-QNRF split has {want}")
                return items
        raise SystemExit(f"Could not find {split.capitalize()}/img_XXXX.jpg with img_XXXX_ann.mat under {root}")
    for d in sorted(glob.glob(os.path.join(root, "**", f"{split}_data"), recursive=True)):
        if f"part_{part}".lower() in d.lower():
            gt = [g for g in glob.glob(os.path.join(d, "ground*truth*")) if os.path.isdir(g)]
            if gt and os.path.isdir(os.path.join(d, "images")):
                return [(f, os.path.join(gt[0], f"GT_{os.path.splitext(os.path.basename(f))[0]}.mat"))
                        for f in sorted(glob.glob(os.path.join(d, "images", "*.jpg")))]
    raise SystemExit(f"Could not find part_{part}*/{split}_data with images and ground truth under {root}")


def load_points(mat, w, h):
    """Head points and the share of them that lie clearly outside a w x h image."""
    m = loadmat(mat); pts = np.asarray(m["annPoints"] if "annPoints" in m else m["image_info"][0, 0][0, 0][0], np.float32).reshape(-1, 2)
    return pts, ((pts < -.02 * max(h, w)) | (pts > np.float32([w, h]) + .02 * max(h, w))).any(1).mean() if len(pts) else 0


def drop_mislabelled(items):
    """Leave out TRAINING images whose points do not fit the image. In UCF-QNRF as published these are img_0191, img_1066 and
    img_1070: part of their points were saved at another scale. Test images are never dropped."""
    def bad(it):
        with Image.open(it[0]) as im: return load_points(it[1], *im.size)[1] > .05
    with ThreadPoolExecutor(4) as x: flags = list(x.map(bad, items))
    out = [os.path.basename(i[0]) for i, b in zip(items, flags) if b]
    if len(out) > max(1, .01 * len(items)): raise SystemExit(f"{len(out)} of {len(items)} training images have points outside the image. Wrong files or swapped x and y?")
    if out: print("left out of training, labels do not fit the image:", ", ".join(out))
    return [i for i, b in zip(items, flags) if not b]


def read(item, max_side=2048):
    """RGB image with its longer side limited to max_side, and head points (x, y) in the same frame."""
    img = np.asarray(Image.open(item[0]).convert("RGB")); h, w = img.shape[:2]; pts, bad = load_points(item[1], w, h)
    if bad > .05: raise SystemExit(f"{item[1]}: {bad:.0%} of the points lie outside the {w} x {h} image. Wrong file or swapped x and y?")
    s = max_side / max(h, w)
    if s < 1:
        size = (round(w * s), round(h * s))
        img, pts = cv2.resize(img, size, interpolation=cv2.INTER_AREA), pts * np.float32([size[0] / w, size[1] / h])
    return img, pts


class Store:
    """Decoded, resized images on local disk, opened one at a time. UCF-QNRF would need about 10 GB of memory otherwise."""

    def __init__(self, items, folder):
        os.makedirs(folder, exist_ok=True); self.names = [os.path.basename(i[0]) for i in items]
        self.base = [os.path.join(folder, hashlib.md5(os.path.abspath(i[0]).encode()).hexdigest()) for i in items]
        def make(k):
            b = self.base[k]
            if not os.path.exists(b + "_p.npy"):
                img, pts = read(items[k]); np.save(b + "_t.npy", img); os.replace(b + "_t.npy", b + "_i.npy")
                np.save(b + "_t.npy", pts); os.replace(b + "_t.npy", b + "_p.npy")          # written last: marks the pair as complete
        with ThreadPoolExecutor(4) as x: list(x.map(make, range(len(items))))
        self.pts = [np.load(b + "_p.npy") for b in self.base]

    def __len__(self): return len(self.base)
    def __getitem__(self, i): return np.load(self.base[i] + "_i.npy", mmap_mode="r"), self.pts[i]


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
    def __init__(self, store, a): self.a, self.epoch, self.mem = a, 0, store

    def __len__(self): return len(self.mem) * self.a.crops

    def __getitem__(self, i):
        a, rng = self.a, np.random.default_rng((self.a.seed, self.epoch, i))
        img, pts = self.mem[i % len(self.mem)]
        c = min(round(a.crop / rng.uniform(.75, 1.25)), *img.shape[:2])        # window in the source image
        y, x = rng.integers(0, img.shape[0] - c + 1), rng.integers(0, img.shape[1] - c + 1)
        img, pts = cv2.resize(np.array(img[y:y + c, x:x + c]), (a.crop, a.crop)), (pts - np.float32([x, y])) * (a.crop / c)
        pts = pts[((pts >= 0) & (pts < a.crop)).all(1)]
        if rng.random() < .5: img, pts = img[:, ::-1], np.stack([a.crop - 1e-3 - pts[:, 0], pts[:, 1]], 1)
        img = np.clip(img.astype(np.float32) * rng.uniform(.7, 1.3) + rng.uniform(-25, 25), 0, 255)
        if rng.random() < .1: img = np.repeat(img.mean(2, keepdims=True), 3, 2)
        img = img.astype(np.uint8)
        if a.placement == "none":
            occ = img
        else:
            occ, _ = occlude(img, rng, rng.uniform(.05, .7), TRAIN_SHAPES, pts if a.placement == "anchored" else None)
        return to_tensor(img), to_tensor(occ), torch.from_numpy(cells(pts, a.crop, a.crop))[None]


class TestSet(Dataset):
    """Same occluded images for every model. The generator never receives the head points."""

    def __init__(self, store, conditions, sites=0, variants=3):
        self.items = store
        self.jobs = [(i, s, v) for i in range(len(store)) for s in conditions for v in range(variants if s else 1)]
        self.jobs += [(i, -1, v) for i in range(len(store)) for v in range(sites)]   # -1: one occluder per image

    def __len__(self): return len(self.jobs)

    def __getitem__(self, j):
        i, s, v = self.jobs[j]
        img, pts = self.items[i]; img = np.array(img); rng = np.random.default_rng((77, i, s + 1, v))
        H, W = img.shape[:2]; mask = np.zeros((H, W), bool)
        if s > 0: img, mask = occlude(img, rng, s / 100, TEST_SHAPES)
        elif s < 0:
            k = rng.uniform(.15, .35) * min(H, W)
            paste(img, mask, rng, TEST_SHAPES, k, k, rng.uniform(k / 2, H - k / 2), rng.uniform(k / 2, W - k / 2))
        h, w = -(-H // 32) * 32, -(-W // 32) * 32
        img, mask = (np.pad(x, ((0, h - H), (0, w - W)) + ((0, 0),) * (x.ndim - 2)) for x in (img, mask))
        return to_tensor(img), torch.from_numpy(mask.astype(np.float32))[None], torch.from_numpy(cells(pts, h, w))[None], \
            len(pts), float(mask.sum() / (H * W)), j


# ---------------------------------------------------------------- loss
def count_loss(d, gt):
    """Poisson likelihood of head counts in blocks of 8, 16, 32, 64 and 128 pixels.

    Its minimiser is the EXPECTED count given the image, which is the right target both where people are
    visible and behind an occluder, so one loss covers both. Absolute-error losses target the median
    instead. In sparse scenes the median of a cell is zero: with the Bayesian loss this network
    collapsed to predicting nobody on ShanghaiTech B."""
    t = 0
    for k in (1, 2, 4, 8, 16):
        p, g = (F.avg_pool2d(x, k, divisor_override=1) for x in (d, gt))
        t = t + (p - g * torch.log(p + 1e-6)).sum((1, 2, 3)).mean()
    return t


def cell_mask(mask): return (F.avg_pool2d(mask, STRIDE) > .5).float()


def losses(net, clean, occ, gt, placement, amp):
    def run(x):
        with torch.autocast(clean.device.type, torch.float16, enabled=amp): return net(x)["total"]
    a = count_loss(run(clean).float(), gt)
    return a if placement == "none" else .5 * (a + count_loss(run(occ).float(), gt))


# ---------------------------------------------------------------- evaluation
@torch.no_grad()
def evaluate(net, ds, a, name):
    net.eval(); rows = []
    dl = DataLoader(ds, batch_size=1, num_workers=a.workers)
    for img, mask, gt, n, cov, j in dl:
        with torch.autocast(a.device, torch.float16, enabled=a.device == "cuda"):
            d = net(img.to(a.device, memory_format=torch.channels_last))["total"].float().cpu()
        i, s, v = ds.jobs[int(j)]; m = cell_mask(mask)
        rows.append(dict(model=name, image=ds.items.names[i], severity=s, variant=v, gt=int(n),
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
    name = a.name or ("" if a.part == "B" else a.part + "-") + f"{a.placement}-s{a.seed}"
    out = os.path.join(a.out, name); os.makedirs(out, exist_ok=True)
    torch.manual_seed(a.seed); torch.backends.cudnn.benchmark = True
    train, test = find_split(a.data, a.part, "train"), find_split(a.data, a.part, "test")
    train = drop_mislabelled(train)
    order = np.random.default_rng(2026).permutation(len(train))       # same split for every seed and placement
    nv = max(1, len(train) // 10); val = [train[i] for i in order[:nv]]; train = [train[i] for i in order[nv:]]
    if a.limit_test: test = test[:a.limit_test]
    t0 = time.time(); train, val, test = (Store(x, os.path.join(a.cache, a.part)) for x in (train, val, test))
    heads = sum(len(p) for s in (train, val, test) for p in s.pts)
    if time.time() - t0 > 20: print(f"images prepared in {(time.time() - t0) / 60:.1f} minutes")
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
        ds.epoch = ep; net.train(); t0, tot, nb = time.time(), 0., 0
        g = torch.Generator().manual_seed(a.seed * 10007 + ep)
        for clean, occ, gt in DataLoader(ds, a.batch, shuffle=True, drop_last=len(ds) >= a.batch, num_workers=a.workers, generator=g):
            clean, occ, gt = (x.to(a.device, non_blocking=True) for x in (clean, occ, gt))
            loss = losses(net, clean, occ, gt, a.placement, amp)
            if not torch.isfinite(loss): raise SystemExit(f"Loss became {loss.item()} at epoch {ep + 1}. Lower --lr.")
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(enc + head, 5 * a.batch); scaler.step(opt); scaler.update(); sched.step(); step += 1
            decay = min(a.ema, (1 + step) / (10 + step))
            with torch.no_grad():
                for e, p in zip(ema.parameters(), net.parameters()): e.lerp_(p, 1 - decay)
            tot += loss.item(); nb += 1
        line = dict(epoch=ep + 1, loss=tot / nb, minutes=(time.time() - t0) / 60)
        if (ep + 1) % a.eval_every == 0 or ep + 1 == a.epochs:
            v = evaluate(ema, vset, a, name); line["val_mae"] = float((v["pred"] - v["gt"]).abs().mean())
            line["val_bias"] = float((v["pred"] - v["gt"]).mean())
            if ep >= 1 and v["pred"].sum() < .1 * v["gt"].sum():
                raise SystemExit("Training collapsed: the model predicts almost nobody. Lower --lr or change --seed.")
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


def fake_dataset(root, n=(24, 8), hw=(256, 320), seed=0, qnrf=False):
    """Tiny synthetic scenes in ShanghaiTech or UCF-QNRF format. For testing the code only."""
    from scipy.io import savemat
    rng = np.random.default_rng(seed)
    for split, k in zip(("train", "test"), n):
        d = os.path.join(root, "part_B", f"{split}_data")
        if qnrf: d = os.path.join(root, "UCF-QNRF_ECCV18", split.capitalize()); os.makedirs(d, exist_ok=True)
        else: os.makedirs(d + "/images", exist_ok=True); os.makedirs(d + "/ground-truth", exist_ok=True)
        for i in range(k):
            img = np.full((*hw, 3), rng.integers(120, 200), np.uint8); c = rng.integers(5, 60)
            pts = np.stack([rng.uniform(6, hw[1] - 6, c), rng.uniform(6, hw[0] - 6, c)], 1)
            for x, y in pts: cv2.circle(img, (int(x), int(y)), 5, (30, 30, 30), -1)
            if qnrf:
                Image.fromarray(img).save(f"{d}/img_{i + 1:04d}.jpg", quality=95); savemat(f"{d}/img_{i + 1:04d}_ann.mat", {"annPoints": pts}); continue
            Image.fromarray(img).save(f"{d}/images/IMG_{i + 1}.jpg", quality=95)
            inner = np.empty((1, 1), dtype=[("location", object), ("number", object)]); inner[0, 0] = (pts, c)
            o = np.empty((1, 1), dtype=object); o[0, 0] = inner; savemat(f"{d}/ground-truth/GT_IMG_{i + 1}.mat", {"image_info": o})


def self_test(parser):
    import tempfile
    from scipy.io import savemat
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
        # UCF-QNRF: large images are shrunk, points move with them, and no head is lost
        fake_dataset(t + "/q", (3, 2), (1600, 2560), qnrf=True)
        it = find_split(t + "/q", "QNRF", "train"); st = Store(it, t + "/qc"); im, p = st[0]; raw = loadmat(it[0][1])["annPoints"]
        savemat(it[1][1], {"annPoints": loadmat(it[1][1])["annPoints"] * 3}); assert drop_mislabelled(it) == [it[0], it[2]]   # wrong scale
        dark = [im[int(y), int(x)].mean() for x, y in p]
        assert im.shape == (1280, 2048, 3) and len(p) == len(raw) and np.allclose(p, raw * .8, atol=.01) and max(dark) < 60, (im.shape, max(dark))
        ds = Crops(st, argparse.Namespace(seed=0, crop=256, crops=1, placement="independent")); assert ds[0][0].shape == (3, 256, 256)
        # the loss is minimised by the mean count, not by zero, when most cells are empty
        g = (torch.rand(1, 1, 256, 256, generator=torch.Generator().manual_seed(0)) < .01).float()
        lev = [0.0, .003, g.mean().item(), .03]; L = [count_loss(torch.full_like(g, x), g).item() for x in lev]
        print("loss at constant density", dict(zip([round(x, 4) for x in lev], [round(x) for x in L]))); assert min(L) == L[2]
        res = {}
        for pl in ("none", "anchored", "independent"):
            a = parser.parse_args(["--data", t, "--placement", pl, "--epochs", "2", "--crop", "256", "--batch", "4", "--no-pretrained", "--workers", "1",
                                   "--out", t + "/runs", "--cache", t + "/cache", "--sites", "2", "--eval-every", "1"])
            res[pl] = main(a)
        k = ["image", "severity", "variant", "gt", "hidden", "covered"]
        assert res["none"][k].equals(res["independent"][k]) and res["none"][k].equals(res["anchored"][k])
        fake_dataset(t + "/q2", (10, 3), (400, 560), qnrf=True)
        q = main(parser.parse_args(["--data", t + "/q2", "--part", "QNRF", "--epochs", "1", "--crop", "256", "--batch", "4", "--no-pretrained", "--workers", "1",
                                    "--out", t + "/runs", "--cache", t + "/cache", "--sites", "1", "--variants", "1"]))
        assert os.path.exists(t + "/runs/QNRF-independent-s0/summary.json") and len(q) == 3 * 9
        main(a)                                                       # finished run resumes and repeats its evaluation
        assert (res["independent"].groupby("image")["gt"].nunique() == 1).all()
    print("\nSelf-test passed. The numbers above mean nothing: two epochs on synthetic dots.")


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("--data", default="."); q.add_argument("--part", default="B", choices=["A", "B", "QNRF"], help="ShanghaiTech part, or QNRF")
    q.add_argument("--cache", default="crowd_cache", help="folder on a LOCAL disk; about 13 GB for UCF-QNRF")
    q.add_argument("--placement", default="independent", choices=["independent", "anchored", "none"])
    q.add_argument("--epochs", type=int, default=150); q.add_argument("--crop", type=int, default=384, help="multiple of 64")
    q.add_argument("--crops", type=int, default=2, help="crops per image per epoch"); q.add_argument("--batch", type=int, default=8)
    q.add_argument("--lr", type=float, default=1e-4, help="encoder learning rate"); q.add_argument("--head-lr", type=float, default=5, help="head multiplier")
    q.add_argument("--ema", type=float, default=.998); q.add_argument("--freeze", type=int, default=0, help="encoder stages to freeze (of 8)")
    q.add_argument("--seed", type=int, default=0); q.add_argument("--workers", type=int, default=2)
    q.add_argument("--eval-every", type=int, default=5); q.add_argument("--sites", type=int, default=4, help="single-occluder tests per image")
    q.add_argument("--variants", type=int, default=3, help="occluded versions per image and severity")
    q.add_argument("--limit-test", type=int, default=0); q.add_argument("--out", default="runs"); q.add_argument("--name", default="")
    q.add_argument("--no-pretrained", dest="pretrained", action="store_false"); q.add_argument("--self-test", action="store_true")
    z = q.parse_args()
    if z.crop % 64: q.error("--crop must be a multiple of 64")
    self_test(q) if z.self_test else main(z)
