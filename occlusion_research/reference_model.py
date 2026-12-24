"""Reference implementation of the proposed OccluCrowdFormer components.

Contents
    OccluCrowdFormer        ConvNeXt-T encoder, FPN, evidence-weighted context, 3 heads
    place_occluder          label-independent occluder placement (count is preserved)
    paired_loss             density + occluded-region + evidence-partition + NB terms
    recovery_hallucination  recovery and hallucination metrics on paired images
    class_recovery          per-occlusion-class recovery for ANY density model (least squares)
    MondrianConformal       group-conditional split-conformal count intervals

Status: design reference. Shapes, parameter count and FLOPs are checked by
`python reference_model.py`; it has NOT been trained on any crowd dataset.
Requires torch and torchvision.
"""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import convnext_tiny

STRIDE = 8  # density-map stride
BLOCK = 8   # NB regions are BLOCK x BLOCK density cells, i.e. 64 x 64 input pixels


class EvidenceContext(nn.Module):
    """Self-attention on stride-32 tokens; keys with little visible evidence are down-weighted.

    A_ij = softmax_j(q_i.k_j / sqrt(d) + log(v_j + eps)), v_j in (0, 1) = predicted visibility.
    """

    def __init__(self, dim, heads=4):
        super().__init__()
        self.heads = heads
        self.norm = nn.LayerNorm(dim)
        self.qkv = nn.Linear(dim, 3 * dim)
        self.proj = nn.Linear(dim, dim)
        self.pos = nn.Conv2d(dim, dim, 3, padding=1, groups=dim)

    def forward(self, x, vis):
        b, c, h, w = x.shape
        t = self.norm((x + self.pos(x)).flatten(2).transpose(1, 2))
        q, k, v = self.qkv(t).reshape(b, h * w, 3, self.heads, c // self.heads).permute(2, 0, 3, 1, 4)
        bias = torch.log(vis.flatten(2).clamp_min(1e-4)).unsqueeze(2)  # B,1,1,N
        y = F.scaled_dot_product_attention(q, k, v, attn_mask=bias.to(q.dtype))
        y = self.proj(y.transpose(1, 2).reshape(b, h * w, c))
        return x + y.transpose(1, 2).reshape(b, c, h, w)


class OccluCrowdFormer(nn.Module):
    def __init__(self, dim=128, weights=None):
        super().__init__()
        self.stages = convnext_tiny(weights=weights).features  # strides 4/8/16/32
        self.lat = nn.ModuleList(nn.Conv2d(c, dim, 1) for c in (192, 384, 768))
        self.vis = nn.Conv2d(dim, 1, 1)
        self.context = EvidenceContext(dim)
        self.smooth = nn.ModuleList(
            nn.Sequential(nn.Conv2d(dim, dim, 3, padding=1, groups=dim), nn.Conv2d(dim, dim, 1),
                          nn.GroupNorm(8, dim), nn.GELU()) for _ in range(2))
        self.density = nn.Sequential(nn.Conv2d(dim, 64, 3, padding=1), nn.GELU(), nn.Conv2d(64, 1, 1))
        self.partition = nn.Conv2d(dim, 3, 1)   # visible / partially / fully occluded (JHU label names)
        self.dispersion = nn.Conv2d(dim, 1, 1)  # NB dispersion per region

    def forward(self, x):
        feats = []
        for i, stage in enumerate(self.stages):
            x = stage(x)
            if i in (3, 5, 7):
                feats.append(x)
        p8, p16, p32 = (l(f) for l, f in zip(self.lat, feats))
        vis = torch.sigmoid(self.vis(p32))
        p32 = self.context(p32, vis)
        p16 = self.smooth[0](p16 + F.interpolate(p32, size=p16.shape[-2:], mode="nearest"))
        p8 = self.smooth[1](p8 + F.interpolate(p16, size=p8.shape[-2:], mode="nearest"))
        total = F.softplus(self.density(p8))
        parts = total * torch.softmax(self.partition(p8), 1)  # sums to `total` by construction
        alpha = F.softplus(self.dispersion(F.avg_pool2d(p8, BLOCK, ceil_mode=True))) + 1e-3
        return {"total": total, "parts": parts, "alpha": alpha, "vis": vis}


def block_sum(d):
    return F.avg_pool2d(d, BLOCK, ceil_mode=True, divisor_override=1)


def count_and_sigma(out):
    """Image count and NB standard deviation (regions treated as independent; fixed by conformal)."""
    mu = block_sum(out["total"])
    var = mu + out["alpha"] * mu ** 2
    return mu.sum((1, 2, 3)), var.sum((1, 2, 3)).sqrt()


def place_occluder(img, rgba, generator=None):
    """Paste an RGBA occluder at a position drawn WITHOUT looking at the head annotations.

    img: 3xHxW, rgba: 4xhxw (alpha last), both in [0, 1]. Returns the occluded image and the 1xHxW mask.
    The head points are returned untouched by the caller: people behind the occluder still count.
    """
    _, H, W = img.shape
    _, h, w = rgba.shape
    top = int(torch.randint(0, H - h + 1, (1,), generator=generator))
    left = int(torch.randint(0, W - w + 1, (1,), generator=generator))
    out, mask = img.clone(), torch.zeros(1, H, W)
    a = rgba[3:]
    out[:, top:top + h, left:left + w] = a * rgba[:3] + (1 - a) * out[:, top:top + h, left:left + w]
    mask[:, top:top + h, left:left + w] = a
    return out, mask


def nb_nll(n, mu, alpha):
    r = 1.0 / alpha
    return -(torch.lgamma(n + r) - torch.lgamma(r) - torch.lgamma(n + 1)
             + r * torch.log(r / (r + mu)) + n * torch.log(mu / (r + mu) + 1e-8))


def paired_loss(clean, occ, gt, mask, gt_parts=None, base_loss=None, w=(1.0, 0.1, 0.1)):
    """gt: Bx1xhxw ground-truth head mass at stride 8 (identical for both views).

    mask: Bx1xHxW occluder alpha (training only; never an input to the network).
    gt_parts: Bx3xhxw per-class head mass, or None for datasets without occlusion labels.
    base_loss: density loss for the total map; DM-Count or Bayesian loss in practice, L1 here.
    """
    base = base_loss or (lambda p, g: (p - g).abs().sum((1, 2, 3)).mean())
    m = (F.avg_pool2d(mask, STRIDE) > 0.5).float()
    n = (gt * m).sum((1, 2, 3))
    pred = (occ["total"] * m).sum((1, 2, 3))
    terms = {
        "density": 0.5 * (base(clean["total"], gt) + base(occ["total"], gt)),
        "region": ((pred - n) ** 2 / (n + 1)).mean(),  # squared error: minimiser is E[n | image]
        "nb": 0.5 * sum(nb_nll(block_sum(gt), block_sum(o["total"].detach()) + 1e-6, o["alpha"]).mean()
                        for o in (clean, occ)),
    }
    terms["partition"] = gt.new_zeros(())
    if gt_parts is not None:
        logp = torch.log(clean["parts"] / clean["total"].clamp_min(1e-8) + 1e-8)
        terms["partition"] = -(gt_parts * logp).sum() / gt_parts.sum().clamp_min(1)
    total = terms["density"] + w[0] * terms["region"] + w[1] * terms["partition"] + w[2] * terms["nb"]
    return total, terms


def recovery_hallucination(pred_in_mask, true_in_mask):
    """Recovery = predicted / true heads behind occluders covering people (ideal 1).
    Hallucination = mean people predicted behind occluders covering nobody (ideal 0)."""
    has = true_in_mask > 0
    return ((pred_in_mask[has].sum() / true_in_mask[has].sum()).item(),
            pred_in_mask[~has].mean().item())


def class_recovery(pred_blocks, class_counts):
    """Least squares of region predictions on region counts per occlusion class, plus intercept.

    pred_blocks: R, class_counts: Rx3. Returns [visible, partial, full, background] coefficients:
    a perfect counter gives [1, 1, 1, 0]. Needs no occlusion output from the model being tested.
    """
    X = torch.cat([class_counts, torch.ones(len(class_counts), 1)], 1).double()
    return torch.linalg.lstsq(X, pred_blocks.double().unsqueeze(1), driver="gelsd").solution.squeeze(1)


class MondrianConformal:
    """Split conformal intervals with one quantile per group (e.g. predicted-occlusion tertile)."""

    def __init__(self, level=0.9):
        self.level, self.q = level, {}

    def fit(self, y, mu, sigma, group):
        for g in group.unique().tolist():
            i = group == g
            s = ((y - mu).abs() / sigma)[i].sort().values
            k = math.ceil((len(s) + 1) * self.level)
            self.q[g] = s[k - 1].item() if k <= len(s) else math.inf
        return self

    def predict(self, mu, sigma, group):
        q = torch.tensor([self.q[g] for g in group.tolist()], dtype=mu.dtype)
        return (mu - q * sigma).clamp_min(0), mu + q * sigma


if __name__ == "__main__":
    from torch.utils.flop_counter import FlopCounterMode

    torch.manual_seed(0)
    net = OccluCrowdFormer().eval()
    print(f"params: {sum(p.numel() for p in net.parameters()) / 1e6:.2f} M")
    for hw in ((384, 384), (512, 512), (768, 1024)):
        with FlopCounterMode(display=False) as fc, torch.no_grad():
            o = net(torch.zeros(1, 3, *hw))
        print(hw, f"{fc.get_total_flops() / 1e9:.1f} GFLOPs (2 x MACs)", {k: tuple(v.shape) for k, v in o.items()})
        assert torch.allclose(o["parts"].sum(1, keepdim=True), o["total"], atol=1e-5)

    # one training step: every term finite, gradients reach every parameter
    net.train()
    img = torch.rand(2, 3, 256, 256)
    pairs = [place_occluder(i, torch.cat([torch.rand(3, 96, 96), torch.ones(1, 96, 96)])) for i in img]
    gt_parts = torch.poisson(torch.full((2, 3, 32, 32), 0.05))
    loss, terms = paired_loss(net(img), net(torch.stack([p[0] for p in pairs])), gt_parts.sum(1, keepdim=True),
                              torch.stack([p[1] for p in pairs]), gt_parts)
    loss.backward()
    assert all(torch.isfinite(t) for t in terms.values())
    assert all(p.grad is not None for p in net.parameters())
    print("loss terms:", {k: round(v.item(), 3) for k, v in terms.items()})

    # class_recovery finds known per-class recovery rates from region totals alone
    n = torch.poisson(torch.tensor([4.0, 2.0, 0.7]).expand(20000, 3))
    seen = n @ torch.tensor([0.98, 0.80, 0.35]) + 0.1 + 0.5 * torch.randn(20000)
    est = class_recovery(seen, n)
    print("class recovery (true .98 .80 .35 | .10):", [round(v, 3) for v in est.tolist()])
    assert torch.allclose(est, torch.tensor([0.98, 0.80, 0.35, 0.10]).double(), atol=0.03)

    # group-conditional coverage when sigma is wrong by a different factor in each group
    g = torch.randint(0, 3, (6000,))
    mu, sg = 200 + 300 * torch.rand(6000), torch.full((6000,), 20.0)
    y = mu + sg * torch.tensor([0.5, 1.0, 2.5])[g] * torch.randn(6000)
    lo, hi = MondrianConformal(0.9).fit(y[:3000], mu[:3000], sg[:3000], g[:3000]).predict(mu[3000:], sg[3000:], g[3000:])
    cov = [((y[3000:] >= lo) & (y[3000:] <= hi))[g[3000:] == k].float().mean().item() for k in range(3)]
    print("90% interval coverage per group:", [round(c, 3) for c in cov])
    assert all(abs(c - 0.9) < 0.04 for c in cov)
