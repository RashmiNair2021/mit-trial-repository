# ── R4-fix 1  ImageNet-pretrained MobileNetV2 encoder ───────────────────────────────────────
# Why: R4 trains the whole encoder from random weights on 270 images, so the training loss keeps
# falling while validation MAE stops improving after ~10-30 epochs (overfitting). Nearly every
# lightweight counter with a competitive ShanghaiTech A result starts from ImageNet features.
#
# What changes: only the stem + encoder. MobileNetV2 stages give F1 (/4, 24 ch), F2 (/8, 32 ch),
# F3 (/16, 96 ch) and F4 (/32, 160 ch); a 1x1 conv + BN + ReLU projects each to R4's widths
# (64, 128, 256, 256), so MSRM, DAA, fusion and decoder are unchanged. As in R4, F4 is computed
# from the raw F3 and MSRM/DAA act on F3 as a side branch. Fusion already resamples every scale
# to /8, so F4 at /32 (instead of /16) needs no other change. Input normalisation is already the
# ImageNet mean/std, which is what the pretrained weights expect.
#
# Every RMSC-Net variant (full and the retrained ablations) gets the new encoder. The external
# baselines (B_mcnn, B_sanet) are untouched. "full_scratch" keeps R4's original encoder so the
# paper can report what pre-training contributes. RMSCNet() itself is unchanged, so Sec. 5,
# the 12b tests and the Sec. 15 R3 diagnostic still work.
import os
import torchvision

ENCODER = "mnv2"                 # "mnv2" (recommended) or "scratch" (R4 behaviour)
PRETRAINED_ENCODER = not SMOKE   # ImageNet weights (downloaded once, cached on Drive); the CPU smoke test skips them

# Cache the ImageNet weights on Drive so each new Colab session does not download them again.
os.environ.setdefault("TORCH_HOME", os.path.join(PROJECT_DIR, "torch_hub"))


class MobileNetV2Encoder(nn.Module):
    """ImageNet MobileNetV2 front-end -> (F1, F2, F3, F4) with RMSC-Net channel widths."""
    SPLITS = ((0, 4), (4, 7), (7, 14), (14, 17))     # end strides /4, /8, /16, /32
    IN_CH = (24, 32, 96, 160)

    def __init__(self, channels=(64, 128, 256, 256), pretrained=True):
        super().__init__()
        weights = torchvision.models.MobileNet_V2_Weights.IMAGENET1K_V1 if pretrained else None
        feats = torchvision.models.mobilenet_v2(weights=weights).features
        self.stages = nn.ModuleList([feats[a:b] for a, b in self.SPLITS])
        self.proj = nn.ModuleList([
            nn.Sequential(nn.Conv2d(cin, cout, 1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True))
            for cin, cout in zip(self.IN_CH, channels)])

    def forward(self, x):
        out = []
        for stage, proj in zip(self.stages, self.proj):
            x = stage(x)                 # the raw MobileNet feature feeds the next stage
            out.append(proj(x))
        return tuple(out)


class RMSCNetMNV2(RMSCNet):
    """RMSC-Net with a selectable encoder. encoder="scratch" is exactly R4's RMSCNet."""
    def __init__(self, *args, encoder="scratch", pretrained=True, **kw):
        super().__init__(*args, **kw)
        self.encoder_type = encoder
        if encoder == "mnv2":
            enc_ch = kw.get("enc_ch", (64, 128, 256, 256))
            self.stem = nn.Identity()            # MobileNetV2 has its own stride-2 stem
            self.encoder = MobileNetV2Encoder(enc_ch, pretrained=pretrained)
        elif encoder != "scratch":
            raise ValueError(f"unknown encoder {encoder!r}")


ARCHS["rmscnet"] = RMSCNetMNV2

# Give every RMSC-Net variant the chosen encoder (it becomes part of the checkpoint folder name).
for _name, _spec in ABLATION_VARIANTS.items():
    _m = _spec.setdefault("model", {})
    if _m.get("arch", "rmscnet") == "rmscnet" and _name != "full_scratch":
        _m["encoder"] = ENCODER
        if ENCODER == "mnv2":
            _m["pretrained"] = PRETRAINED_ENCODER
        else:
            _m.pop("pretrained", None)
ABLATION_VARIANTS["full_scratch"] = {"model": {"encoder": "scratch"}}    # R4 encoder, for the paper

extend_code_hash("model", "fix1-mnv2-encoder")

_m = make_model("full")
_n = sum(p.numel() for p in _m.parameters())
_enc = sum(p.numel() for p in _m.encoder.parameters())
with torch.no_grad():
    _y = _m.eval()(torch.randn(1, 3, 256, 320, device=DEVICE))
assert tuple(_y.shape) == (1, 1, 32, 40), _y.shape
print(f"full model: encoder={ENCODER} pretrained={PRETRAINED_ENCODER} | parameters {_n:,} "
      f"(encoder {_enc:,}) | output {tuple(_y.shape)} for a 256x320 input")
del _m, _y
