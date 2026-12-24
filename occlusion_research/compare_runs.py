"""Compare finished training runs with each other and with the first Part B pilot.

  python compare_runs.py runs/independent-s0 runs/anchored-s0 runs/none-s0

The first run is the reference. Intervals resample test images; they do not cover training seeds.
"""
import json, os, sys
import numpy as np, pandas as pd

PILOT = {"severity": [0, 10, 20, 30, 40, 50, 60, 70],
         "pilot MMNet-inspired": [46.09, 48.26, 49.38, 50.11, 51.15, 52.18, 55.39, 59.60],
         "pilot CSONet-adapted": [41.76, 41.84, 40.51, 39.42, 39.73, 41.65, 44.69, 49.40],
         "pilot prototype": [55.57, 56.64, 55.38, 55.17, 55.29, 54.80, 54.65, 56.88]}


def boot(x, f=np.mean, n=5000, seed=0):
    r = np.random.default_rng(seed); x = np.asarray(x, float)
    return np.percentile([f(x[r.integers(0, len(x), len(x))]) for _ in range(n)], [2.5, 97.5])


def per_image(p, occluded):
    p = p[(p.severity > 0) if occluded else (p.severity == 0)]
    return p.assign(e=(p["pred"] - p["gt"]).abs()).groupby("image").e.mean()


def site_scores(s):
    a = s[["hidden", "pred_hidden"]].to_numpy(float); full = a[:, 0] > 0
    return a[full, 1].sum() / a[full, 0].sum(), a[~full, 1].mean()


def main(dirs):
    P = {json.load(open(f"{d}/summary.json"))["args"]["placement"] + "-s" + str(json.load(open(f"{d}/summary.json"))["args"]["seed"]): d for d in dirs}
    pred = {k: pd.read_csv(f"{d}/predictions.csv") for k, d in P.items()}
    site = {k: pd.read_csv(f"{d}/sites.csv") for k, d in P.items()}
    ref = next(iter(P)); key = ["image", "severity", "variant", "gt", "hidden"]
    for k in P:
        if not pred[k][key].equals(pred[ref][key]): sys.exit(f"{k} was not tested on the same images as {ref}")
    t = pd.DataFrame({k: p.assign(e=(p["pred"] - p["gt"]).abs()).groupby("severity").e.mean() for k, p in pred.items()})
    parts = {json.load(open(f"{d}/summary.json"))["args"]["part"] for d in dirs}
    if len(parts) > 1: sys.exit(f"These runs use different datasets: {parts}")
    part = parts.pop(); print(f"Dataset: {part}. MAE by share of image covered.")
    if part == "B":
        print("The pilot's occluded images were made differently, so only the 0% row is like for like.")
        t = t.join(pd.DataFrame(PILOT).set_index("severity"))
    print("\n" + t.round(2).to_string(), "\n")
    rows = []
    for k in P:
        rec, hal = site_scores(site[k]); ids = site[k].image.unique(); g = {i: x for i, x in site[k].groupby("image")}
        r = np.random.default_rng(0); b = np.array([site_scores(pd.concat([g[i] for i in r.choice(ids, len(ids))])) for _ in range(300)])
        c, o = per_image(pred[k], False), per_image(pred[k], True); q = np.percentile(b, [2.5, 97.5], 0)
        rows.append({"run": k, "clean MAE": f"{c.mean():.2f} [{boot(c)[0]:.2f}, {boot(c)[1]:.2f}]", "occluded MAE": f"{o.mean():.2f} [{boot(o)[0]:.2f}, {boot(o)[1]:.2f}]",
                     "recovery": f"{rec:.2f} [{q[0, 0]:.2f}, {q[1, 0]:.2f}]", "hallucination": f"{hal:.2f} [{q[0, 1]:.2f}, {q[1, 1]:.2f}]"})
    print(pd.DataFrame(rows).to_string(index=False), "\n")
    for k in list(P)[1:]:
        for name, occ in (("clean", False), ("occluded", True)):
            d = per_image(pred[k], occ) - per_image(pred[ref], occ); lo, hi = boot(d)
            print(f"{name} MAE, {k} minus {ref}: {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}]" + ("" if lo > 0 or hi < 0 else "  (no clear difference)"))
    pd.concat([p.assign(model=k) for k, p in pred.items()]).to_csv(os.path.join(os.path.dirname(dirs[0].rstrip("/")) or ".", f"all_predictions_{part}.csv"), index=False)


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1:])
