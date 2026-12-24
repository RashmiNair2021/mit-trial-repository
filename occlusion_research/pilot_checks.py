"""Three checks on saved crowd-counting predictions. No retraining, no GPU.

  1. Does each model beat a constant guess (the training-set median count)?
  2. Do its predictions follow the true count (slope and correlation)?
  3. Is it biased, and does occlusion only look harmless because errors cancel?

Usage
  python pilot_checks.py predictions.csv --train-gt part_B_final/train_data/ground_truth
  python pilot_checks.py --self-test

predictions.csv has one row per model, image, severity and occlusion variant:
  model, image, severity, gt, pred      (optional: variant)
Common alternative names are recognised; otherwise use --columns gt=my_name pred=other.
Every model must be scored on the same images and conditions. gt must be the ORIGINAL count.
--train-gt takes a folder of ShanghaiTech or UCF-QNRF .mat files, or a CSV with a count column.
"""
import argparse, glob, os, sys
import numpy as np, pandas as pd

ALIASES = {
    "model": ["model", "model_name", "method", "network"],
    "image": ["image", "image_id", "img", "filename", "file", "name", "image_name"],
    "severity": ["severity", "occlusion", "occlusion_level", "occ", "level", "occlusion_pct"],
    "gt": ["gt", "gt_count", "true", "true_count", "target", "actual", "ground_truth", "count_gt"],
    "pred": ["pred", "pred_count", "predicted", "prediction", "predicted_count", "estimate", "count_pred"],
}


def load(path, mapping):
    d = pd.read_csv(path)
    low = {c.strip().lower(): c for c in d.columns}
    ren = {}
    for k, names in ALIASES.items():
        c = mapping.get(k) or next((low[n] for n in names if n in low), None)
        if c is None or c not in d.columns:
            sys.exit(f"No column found for '{k}'. Columns are {list(d.columns)}. Use --columns {k}=NAME.\n"
                     "A summary table of MAE values is not enough: these checks need one row per image.")
        ren[c] = k
    return validate(d.rename(columns=ren))


def validate(d):
    for k in ("gt", "pred"):
        d[k] = pd.to_numeric(d[k], errors="coerce")
    if not pd.api.types.is_numeric_dtype(d["severity"]):
        d["severity"] = d["severity"].astype(str).str.rstrip("% ")
    d["severity"] = pd.to_numeric(d["severity"], errors="coerce")
    bad = ~np.isfinite(d[["gt", "pred", "severity"]]).all(axis=1)
    if bad.any():
        sys.exit(f"{bad.sum()} rows have a missing or non-numeric gt, pred or severity. Fix them first.")
    if d.severity.max() <= 1 and d.severity.max() > 0:
        d["severity"] *= 100
    d["severity"] = d.severity.round(4)
    if 0 not in set(d.severity):
        sys.exit("No clean images (severity 0) found.")
    if (d.groupby("image")["gt"].nunique() > 1).any():
        sys.exit("gt changes between conditions of the same image. The original count must be kept.")
    sets = {m: g.groupby(["image", "severity"]).size() for m, g in d.groupby("model")}
    first = next(iter(sets.values()))
    if any(not s.equals(first) for s in sets.values()):
        sys.exit("The models were not scored on the same images and conditions, so they cannot be compared.")
    return d


def train_counts(path):
    if os.path.isdir(path):
        from scipy.io import loadmat
        files = sorted(glob.glob(os.path.join(path, "*.mat")))
        if not files:
            sys.exit(f"No .mat files in {path}")
        mats = (loadmat(f) for f in files)
        return np.array([len(m["annPoints"] if "annPoints" in m else m["image_info"][0, 0][0, 0][0]) for m in mats], float)
    c = pd.read_csv(path)
    col = next((x for x in c.columns if x.lower() in ["count"] + ALIASES["gt"]), None)
    if col is None:
        sys.exit(f"No count column in {path}")
    return c[col].to_numpy(float)


def fit(gt, pred):
    """Slope of prediction on true count, and Pearson r."""
    g, p = gt - gt.mean(), pred - pred.mean()
    r = (g @ p) / np.sqrt((g @ g) * (p @ p)) if p.std() > 1e-9 else 0.0
    return (g @ p) / (g @ g), r


def analyse(d, const, boots=5000, seed=0):
    """Variants are averaged within an image first, so the image is the resampling unit."""
    d = d.assign(ae=(d.pred - d["gt"]).abs(), err=d.pred - d["gt"])
    rng, rows, notes = np.random.default_rng(seed), [], {}
    for m, dm in d.groupby("model", sort=False):
        P = {}
        for s, g in dm.groupby("severity"):
            a = g.groupby("image")[["gt", "pred", "ae", "err"]].mean()
            P[s] = a
            gain = (a["gt"] - const).abs() - a.ae               # > 0: better than the constant guess
            idx = rng.integers(0, len(a), (boots, len(a)))
            lo, hi = np.percentile(gain.to_numpy()[idx].mean(1), [2.5, 97.5])
            blo, bhi = np.percentile(a.err.to_numpy()[idx].mean(1), [2.5, 97.5])
            k, r = fit(a["gt"].to_numpy(), a.pred.to_numpy())
            rows.append(dict(model=m, severity=s, images=len(a), mae=a.ae.mean(),
                             rmse=np.sqrt((g.err ** 2).mean()), constant_mae=(a["gt"] - const).abs().mean(),
                             gain_vs_constant=gain.mean(), gain_lo=lo, gain_hi=hi, slope=k, r=r,
                             bias=a.err.mean(), bias_lo=blo, bias_hi=bhi))
        t = pd.DataFrame([x for x in rows if x["model"] == m]).set_index("severity")
        c, n = t.loc[0], []
        if c.gain_lo <= 0:
            n.append("CLEAN COUNTING: not shown to beat a constant guess. Do not interpret its occlusion curve.")
        if c.slope < 0.5:
            n.append(f"WEAK TRACKING: predictions rise by only {c.slope:.2f} per extra true person on clean images. "
                     "A flat occlusion curve is not evidence of robustness.")
        best = t.mae.idxmin()
        if best > 0:
            why = ("It over-counts clean images, so hidden people cancel part of the error."
                   if c.bias_lo > 0 and t.bias[best] < c.bias else
                   "Clean over-counting does not explain this; check the pipeline or treat it as noise.")
            n.append(f"MAE IS LOWEST AT {best:g}% OCCLUSION, not on clean images. {why}")
        worst = t.index.max()
        if worst > 0:
            shift = P[worst].pred.reindex(P[0].index) - P[0].pred
            n.append(f"RESPONSE: from 0% to {worst:g}%, the mean prediction changes by {shift.mean():+.1f} people "
                     f"and MAE by {t.mae[worst] - c.mae:+.1f}.")
        notes[m] = n
    return pd.DataFrame(rows), notes


def plot(d, const, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    models, worst = list(dict.fromkeys(d.model)), d.severity.max()
    fig, ax = plt.subplots(2, len(models), figsize=(3.6 * len(models), 7), squeeze=False, sharex=True, sharey=True)
    top = max(d["gt"].max(), d.pred.max()) * 1.05
    for j, m in enumerate(models):
        for i, s in enumerate((0, worst)):
            a, q = ax[i, j], d[(d.model == m) & (d.severity == s)].groupby("image")[["gt", "pred"]].mean()
            a.plot([0, top], [0, top], color="#52514e", lw=1, label="perfect")
            a.axhline(const, color="#52514e", lw=1, ls="--", label="constant guess")
            a.scatter(q["gt"], q.pred, s=14, color="#2a78d6", alpha=.6, lw=0, label="test image")
            a.set_title(f"{m}, {s:g}% occlusion", fontsize=10, loc="left")
            a.spines[["top", "right"]].set_visible(False)
            if i: a.set_xlabel("True count")
            if not j: a.set_ylabel("Predicted count")
    ax[0, 0].legend(fontsize=8, frameon=False)
    fig.tight_layout(); fig.savefig(out, dpi=160); plt.close(fig)


def report(d, train, out):
    const = float(np.median(train)) if train is not None else float(d.drop_duplicates("image")["gt"].median())
    src = (f"median of {len(train)} training images" if train is not None else
           "TEST median: an oracle that is slightly too strong; pass --train-gt for the fair baseline")
    tab, notes = analyse(d, const)
    n = d.image.nunique()
    print(f"{n} test images, {d.drop_duplicates('image')['gt'].sum():,.0f} people | constant guess = {const:g} ({src})\n")
    show = tab.drop(columns=["images"]).round(2)
    print(show.to_string(index=False), "\n")
    for m, ns in notes.items():
        print(m); [print("  -", x) for x in ns]
    print("\nIntervals are 95% bootstraps over test images. They do not cover variation between training seeds.")
    os.makedirs(out, exist_ok=True)
    tab.to_csv(os.path.join(out, "checks.csv"), index=False)
    plot(d, const, os.path.join(out, "predicted_vs_true.png"))
    print(f"Saved checks.csv and predicted_vs_true.png in {out}")
    return tab, notes


def simulated(seed=0):
    """Invented predictions with known faults. Not real results."""
    rng = np.random.default_rng(seed)
    gt = np.clip(rng.lognormal(4.55, .7, 316), 9, 578).round()
    rows = []
    for s in range(0, 80, 10):
        for v in range(3 if s else 1):
            hid = gt * s / 100 * .5
            for m, p in {"sound": gt - hid + rng.normal(0, 8, 316),
                         "constant": np.full(316, 100.) + rng.normal(0, 3, 316),
                         "over-counts": gt * 1.25 - hid + rng.normal(0, 8, 316)}.items():
                rows += [dict(model=m, image=i, severity=s, variant=v, gt=g, pred=q) for i, (g, q) in enumerate(zip(gt, p))]
    return pd.DataFrame(rows)


def self_test(out):
    print("SELF-TEST on invented predictions\n")
    d = validate(simulated())
    tab, notes = report(d, np.median(d["gt"]) * np.ones(400), out)
    txt = {m: " ".join(n) for m, n in notes.items()}
    c = tab[tab.severity == 0].set_index("model")
    assert "CLEAN" not in txt["sound"] and "WEAK" not in txt["sound"] and "LOWEST" not in txt["sound"]
    assert "CLEAN" in txt["constant"] and "WEAK" in txt["constant"]
    assert "cancel" in txt["over-counts"] and "WEAK" not in txt["over-counts"]
    assert abs(c.slope["sound"] - 1) < .05 and abs(c.slope["constant"]) < .05 and abs(c.slope["over-counts"] - 1.25) < .05
    x = d[(d.model == "sound") & (d.severity == 70)]          # MAE and RMSE against a direct calculation
    y = tab[(tab.model == "sound") & (tab.severity == 70)].iloc[0]
    assert np.isclose(y.mae, (x.pred - x["gt"]).abs().mean()) and np.isclose(y.rmse, ((x.pred - x["gt"]) ** 2).mean() ** .5)
    for broken in (d.iloc[1:], d.assign(gt=d["gt"] - (d.severity > 0))):   # unpaired models; changed ground truth
        try: validate(broken.copy())
        except SystemExit: continue
        raise AssertionError("invalid input was accepted")
    print("\nSelf-test passed")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("predictions", nargs="?")
    a.add_argument("--train-gt"); a.add_argument("--out", default="pilot_checks_output")
    a.add_argument("--columns", nargs="*", default=[], metavar="KEY=NAME")
    a.add_argument("--self-test", action="store_true")
    z = a.parse_args()
    if z.self_test: self_test(z.out)
    elif z.predictions:
        report(load(z.predictions, dict(x.split("=", 1) for x in z.columns)), train_counts(z.train_gt) if z.train_gt else None, z.out)
    else: a.error("give predictions.csv or --self-test")
