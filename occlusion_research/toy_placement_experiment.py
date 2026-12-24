"""Toy test of one claim: occluder PLACEMENT during training decides whether a counter hallucinates.

Synthetic data only (blobs on noise), NOT crowd images. It checks the mechanism, nothing more.
Three training regimes, identical network and budget:
    none      never sees occluders
    anchored  occluder centred on a randomly chosen annotated person (as in CountOCC, arXiv:2511.12702)
    independent  occluder position drawn without looking at the annotations (proposed)
Test occluders are label-independent. Usage: python toy_placement_experiment.py [seed ...]
"""
import sys

import torch
import torch.nn as nn
import torch.nn.functional as F

S, M = 64, 20  # image and occluder side


def batch(n, g):
    """Clustered crowds: people fall inside 1-2 discs, so surroundings are informative but not certain."""
    yy, xx = torch.meshgrid(torch.arange(S), torch.arange(S), indexing="ij")
    rate = torch.zeros(n, S, S)
    for _ in range(2):
        c, r = torch.rand(n, 2, 1, 1, generator=g) * S, 8 + 14 * torch.rand(n, 1, 1, generator=g)
        on = torch.rand(n, 1, 1, generator=g) < 0.7
        rate += on * (((yy - c[:, 0]) ** 2 + (xx - c[:, 1]) ** 2) < r ** 2) * 0.03
    pts = (torch.rand(n, S, S, generator=g) < rate).float()
    k = torch.exp(-((torch.arange(7) - 3.0) ** 2) / 2.5)
    img = F.conv2d(pts[:, None], (k[:, None] * k[None])[None, None], padding=3).clamp(max=1.3)
    return img + 0.25 * torch.randn(n, 1, S, S, generator=g), pts[:, None]


def occlude(img, pts, how, g):
    n = len(img)
    pos = torch.randint(0, S - M + 1, (n, 2), generator=g)
    if how == "anchored":
        for i in range(n):
            p = pts[i, 0].nonzero()
            if len(p):
                pos[i] = (p[torch.randint(len(p), (1,), generator=g)][0] - M // 2).clamp(0, S - M)
    img, mask = img.clone(), torch.zeros_like(img)
    for i, (t, l) in enumerate(pos.tolist()):
        img[i, :, t:t + M, l:l + M], mask[i, :, t:t + M, l:l + M] = -1.0, 1.0
    return img, mask


def net():
    """Outputs people per 4x4-pixel cell; the output bias starts near the true mean rate."""
    layers, c = [nn.PixelUnshuffle(2)], 4
    for i, d in enumerate((1, 1, 1, 2, 4, 2, 1)):
        layers += [nn.Conv2d(c, 32, 3, stride=2 if i == 1 else 1, padding=d, dilation=d), nn.GELU()]
        c = 32
    head = nn.Conv2d(32, 1, 1)
    nn.init.constant_(head.bias, -2.0)
    return nn.Sequential(*layers, head, nn.Softplus())


def cells(x, s=4):
    return F.avg_pool2d(x, s) * s * s


def run(how, seed, steps=1500):
    torch.manual_seed(seed)
    g, f = torch.Generator().manual_seed(seed), net()
    opt = torch.optim.AdamW(f.parameters(), 1e-3)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps)
    for _ in range(steps):
        x, p = batch(32, g)
        if how != "none":
            keep = torch.rand(32, generator=g) < 0.5
            x = torch.where(keep[:, None, None, None], x, occlude(x, p, how, g)[0])
        d, y = f(x), cells(p)
        loss = (d - y).pow(2).mean() + (cells(d) - cells(y)).pow(2).mean() / 16
        opt.zero_grad(); loss.backward(); opt.step(); sch.step()
    t = torch.Generator().manual_seed(10_000)  # same test set for every regime and seed
    a = {k: [] for k in ("pred", "true", "occ_err", "clean_err", "n")}
    with torch.no_grad():
        for _ in range(32):
            x, p = batch(64, t)
            xo, m = occlude(x, p, "independent", t)
            do, dc, s, m4 = f(xo), f(x), (1, 2, 3), F.avg_pool2d(m, 4)
            a["pred"].append((do * m4).sum(s)); a["true"].append((p * m).sum(s))
            a["occ_err"].append((do.sum(s) - p.sum(s))); a["clean_err"].append((dc.sum(s) - p.sum(s)))
            a["n"].append(p.sum(s))
    a = {k: torch.cat(v) for k, v in a.items()}
    has = a["true"] > 0
    return dict(recovery=(a["pred"][has].sum() / a["true"][has].sum()).item(),
                halluc=a["pred"][~has].mean().item(), mae_occ=a["occ_err"].abs().mean().item(),
                bias_occ=a["occ_err"].mean().item(), mae_clean=a["clean_err"].abs().mean().item(),
                mean_count=a["n"].mean().item(), empty_sites=(~has).float().mean().item())


if __name__ == "__main__":
    torch.set_num_threads(1)
    for seed in [int(s) for s in sys.argv[1:]] or [0]:
        for how in ("none", "anchored", "independent"):
            print(seed, how, " ".join(f"{k}={v:.3f}" for k, v in run(how, seed).items()), flush=True)
