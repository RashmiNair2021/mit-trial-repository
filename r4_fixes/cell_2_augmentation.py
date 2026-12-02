# ── R4-fix 2  Training augmentation: random scale, smaller crops, colour ────────────────────
# Why: R4 trains on 512x512 crops with a horizontal flip only. Most ShanghaiTech A images are
# not much larger than 512 px, so the "4 crops per image" are almost the same crop, and the
# model sees every image at one scale only.
#
# What changes (train mode only; validation/test loading is untouched):
#   1. random rescale of the whole image by s in AUG_SCALE, head points scaled with it;
#   2. 256x256 crops (CROP_SIZE) and more crops per image, so each epoch covers the same number
#      of pixels as before but from many more distinct places and scales;
#   3. random greyscale (ShanghaiTech A contains greyscale photos) and mild saturation/hue jitter.
#
# Deliberately NOT used: brightness, contrast, gamma, blur or noise. Those are the corruption
# families of Stage II, and contrast / low_light / blur are held out as UNSEEN corruptions. Using
# them in Stage I would leak into the "unseen corruption" robustness claim.
#
# Crop offsets stay on the 8-pixel density grid and sum(density) == number of heads exactly,
# as in R4. All randomness comes from `random`, which R4 seeds per worker and per stage.
from PIL import Image as _PILImage

CFG.update(
    CROP_SIZE=256,              # R4: 512
    S1_CROPS_PER_IMAGE=8,       # R4: 4  (8 x 256^2 px = half of R4's pixels per epoch, twice the crops)
    S23_CROPS_PER_IMAGE=4,      # R4: 1  (4 x 256^2 px = R4's pixels per Stage II/III epoch)
    AUG_SCALE=(0.7, 1.3),       # random rescale range (1.0, 1.0) disables it
    AUG_GRAY_P=0.1,             # probability of converting the crop to greyscale
    AUG_SATURATION=0.2,         # saturation factor drawn from [1-a, 1+a]
    AUG_HUE=0.03,               # hue shift drawn from [-a, a]
    AUG_VERSION="fix2-v1",
)
if SMOKE:
    CFG.update(CROP_SIZE=128, S1_CROPS_PER_IMAGE=1, S23_CROPS_PER_IMAGE=1)
add_stage_keys(1, ["AUG_SCALE", "AUG_GRAY_P", "AUG_SATURATION", "AUG_HUE", "AUG_VERSION"])


# Subclass R4's own dataset class, also when this cell is run a second time.
if not getattr(ShanghaiTechDataset, "_is_augmented", False):
    _R4_ShanghaiTechDataset = ShanghaiTechDataset


class AugmentedShanghaiTechDataset(_R4_ShanghaiTechDataset):
    """R4's dataset with scale and colour augmentation in train mode."""
    _is_augmented = True

    def __getitem__(self, idx):
        if self.mode != "train":
            return super().__getitem__(idx)
        path = self.paths[idx % len(self.paths)]
        img = _PILImage.open(path).convert("RGB")
        w, h = img.size
        points, _ = validate_points(load_points(path), h, w)

        lo, hi = CFG["AUG_SCALE"]
        if (lo, hi) != (1.0, 1.0):
            s = random.uniform(lo, hi)
            nw, nh = max(1, round(w * s)), max(1, round(h * s))
            img = img.resize((nw, nh), _PILImage.BILINEAR)
            points = points * np.array([[nw / w, nh / h]])
            w, h = nw, nh
            points, _ = validate_points(points, h, w, one_based=False, tol=float("inf"))

        cs = self.crop_size
        if h < cs or w < cs:                                    # pad with the mean colour
            nw, nh = max(w, cs), max(h, cs)
            canvas = _PILImage.new("RGB", (nw, nh), tuple(int(round(m * 255)) for m in self.MEAN))
            canvas.paste(img, (0, 0))
            img, w, h = canvas, nw, nh
        top = DENSITY_SCALE * random.randint(0, (h - cs) // DENSITY_SCALE)
        left = DENSITY_SCALE * random.randint(0, (w - cs) // DENSITY_SCALE)
        img = TF.crop(img, top, left, cs, cs)
        inside = ((points[:, 0] >= left) & (points[:, 0] < left + cs) &
                  (points[:, 1] >= top) & (points[:, 1] < top + cs))
        crop_pts = points[inside] - np.array([[left, top]], dtype=np.float64)
        density = self._make_density_map(crop_pts, cs, cs)
        count = float(len(crop_pts))

        if random.random() > 0.5:
            img = TF.hflip(img)
            density = np.fliplr(density).copy()
        if random.random() < CFG["AUG_GRAY_P"]:
            img = TF.rgb_to_grayscale(img, num_output_channels=3)
        a = CFG["AUG_SATURATION"]
        if a > 0:
            img = TF.adjust_saturation(img, random.uniform(1 - a, 1 + a))
        a = CFG["AUG_HUE"]
        if a > 0:
            img = TF.adjust_hue(img, random.uniform(-a, a))
        return (self.norm(TF.to_tensor(img)), torch.from_numpy(density).unsqueeze(0),
                torch.tensor(count, dtype=torch.float32))


# make_train_loader() and diagnostic_batch() look this name up when they are called, so every
# training stage, every baseline and the gradient diagnostics use the augmented dataset.
ShanghaiTechDataset = AugmentedShanghaiTechDataset
extend_code_hash("data", "fix2-augmentation")

# Check: sum(density) == heads in the crop, for 50 random augmented crops.
_ds = ShanghaiTechDataset(TRAIN_IMGS, "train", CFG["CROP_SIZE"])
_worst = 0.0
for _i in np.random.RandomState(1).choice(len(_ds), size=min(50, len(_ds)), replace=False):
    _x, _d, _c = _ds[int(_i)]
    assert tuple(_x.shape) == (3, CFG["CROP_SIZE"], CFG["CROP_SIZE"])
    _worst = max(_worst, abs(_d.sum().item() - _c.item()))
assert _worst < 1e-2, _worst
print(f"augmented train crops OK: {CFG['CROP_SIZE']}px, scale {CFG['AUG_SCALE']}, "
      f"max |sum(density) - count| = {_worst:.1e}")
del _ds, _x, _d, _c
