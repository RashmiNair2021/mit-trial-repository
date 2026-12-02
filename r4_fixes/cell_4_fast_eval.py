# ── R4-fix 4  Fast, resumable evaluation (replaces the Sec. 16 cell) ─────────────────────────
# Why: Sec. 16 evaluated every checkpoint fully (clean, 13 corruptions x 5 severities, FGSM + PGD with
# 3 objectives x 20 steps x 3 restarts at 4 eps values) and saved nothing until the very end. One
# interruption (Colab timeout or KeyboardInterrupt) lost every number.
#
# What changes: each (checkpoint, phase) result is cached on Drive the moment it is computed, and
# results_all_stages.csv / per_image_records.csv.gz are rewritten after every checkpoint. Re-running the
# cell skips everything already done. EVAL_PRESET="quick" uses one eps and a 5-step count PGD;
# "paper" restores the full R4 grid. Start with EVAL_PHASES=("clean",) to get test MAE in minutes.
#
# The outputs keep R4's names (results, records, show, the corr_*/ENV/pgd_* columns, the protocol
# names in records), so Secs. 16b, 16c, 17, 20 and 22 run unchanged afterwards.
# This cell needs no other fix cell: you can run it on checkpoints you trained with R4.
import pandas as pd

EVAL_PRESET = "quick"                         # "quick" | "paper"
EVAL_PHASES = ("clean", "corrupt", "attack")  # first look: ("clean",)
EVAL_STAGES = (1, 2, 3)
EVAL_VARIANTS = ["full"] + list(globals().get("BASELINES_TRAINED", []))
EVAL_SEEDS = globals().get("SEEDS_OK") or SEEDS
EVAL_MAX_IMAGES = None
MIXED_SEVERITY = 3
if EVAL_PRESET == "paper":
    EVAL_EPS = [1/255, 2/255, 4/255, 8/255]
    ATTACK_STEPS, ATTACK_RESTARTS = 20, 3     # raise to 50 x 5 for the final paper numbers
    ATTACK_OBJECTIVES = ("count_abs", "overcount", "undercount")
else:
    EVAL_EPS = [4/255]
    ATTACK_STEPS, ATTACK_RESTARTS = 5, 1
    ATTACK_OBJECTIVES = ("count_abs",)
if SMOKE:
    EVAL_EPS, ATTACK_STEPS, ATTACK_RESTARTS, EVAL_MAX_IMAGES = [4/255], 2, 1, 4
EVAL_CACHE = os.path.join(RESULT_DIR, "eval_cache")
os.makedirs(EVAL_CACHE, exist_ok=True)


def _phase_path(sha12, phase):
    spec = {"data": DATA_HASH, "max_images": EVAL_MAX_IMAGES}
    if phase == "corrupt":
        spec.update(seen=list(TRAIN_CORRUPTIONS), unseen=list(UNSEEN_CORRUPTIONS), mixed=MIXED_SEVERITY)
    if phase == "attack":
        spec.update(eps=EVAL_EPS, steps=ATTACK_STEPS, restarts=ATTACK_RESTARTS, objectives=list(ATTACK_OBJECTIVES))
    h = hashlib.sha1(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()[:8]
    return os.path.join(EVAL_CACHE, f"{sha12}_{phase}_{h}.json")


def _triples_to_records(prov, protocol, triples):
    recs = [{**prov, "protocol": protocol, "image": n, "gt": g, "pred": p, "abs_err": abs(p - g)} for n, g, p in triples]
    return count_metrics([t[2] for t in triples], [t[1] for t in triples]), recs


def _phase_clean(m, prov, seed):
    met, recs = _triples_to_records(prov, "clean", predict_counts(test_loader, m, max_images=EVAL_MAX_IMAGES))
    row = {**{f"test_{k}": v for k, v in met.items()},
           **{f"test_{k}": v for k, v in game_all(test_loader, m, EVAL_MAX_IMAGES).items()}}
    return {"row": row, "records": recs}


def _phase_corrupt(m, prov, seed):
    row, recs = {}, []
    for ct in list(TRAIN_CORRUPTIONS) + list(UNSEEN_CORRUPTIONS):
        maes = []
        for sv in range(1, 6):
            trip = predict_counts(test_loader, m, lambda x, ct=ct, sv=sv: corrupt_batch(x, ct, sv), EVAL_MAX_IMAGES, seed=1000 * sv)
            met, r = _triples_to_records(prov, f"{ct}|s{sv}", trip)
            maes.append(met["MAE"]); recs += r
        row[f"corr_{ct}"] = float(np.mean(maes))
    row["seen_mCorr_MAE"] = float(np.mean([row[f"corr_{c}"] for c in TRAIN_CORRUPTIONS]))
    row["unseen_mCorr_MAE"] = float(np.mean([row[f"corr_{c}"] for c in UNSEEN_CORRUPTIONS]))
    trip = predict_counts(test_loader, m, lambda x: corrupt_batch_mixed(x, UNSEEN_CORRUPTIONS, MIXED_SEVERITY),
                          EVAL_MAX_IMAGES, seed=77)
    met, r = _triples_to_records(prov, f"mixed_unseen|s{MIXED_SEVERITY}", trip)
    row["mixed_unseen_MAE"] = met["MAE"]; recs += r
    return {"row": row, "records": recs}


def _phase_attack(m, prov, seed):
    row, recs = {"attack_setting": f"{EVAL_PRESET}: {ATTACK_STEPS} steps x {ATTACK_RESTARTS} restarts, {'/'.join(ATTACK_OBJECTIVES)}"}, []
    for eps in EVAL_EPS:
        tag = f"{eps*255:.0f}/255"
        torch.manual_seed(seed)
        summ, df_adv = eval_attack_envelope(test_loader, m, eps, ATTACK_STEPS, ATTACK_RESTARTS, EVAL_MAX_IMAGES,
                                            ATTACK_OBJECTIVES)
        row[f"ENV {tag}"] = summ["envelope_MAE"]
        for k_ in [k for k in summ if k.startswith("pgd_") or k == "fgsm_MAE"]:
            row[f"{k_.replace('_MAE', '')} {tag}"] = summ[k_]
        row[f"dead/zero-grad-frac {tag}"] = f"{summ['dead_output_images']}/{summ['mean_zero_grad_step_frac']:.2f}"
        for _, r_ in df_adv.iterrows():
            recs.append({**prov, "protocol": f"attack_envelope|{tag}", "image": r_["image"], "gt": float(r_["gt"]),
                         "pred": float("nan"), "abs_err": float(r_["envelope_err"])})
    return {"row": row, "records": recs}


PHASE_FNS = {"clean": _phase_clean, "corrupt": _phase_corrupt, "attack": _phase_attack}


def _save_eval(rows, records):
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(RESULT_DIR, "results_all_stages.csv"), index=False)
    pd.DataFrame(records).to_csv(os.path.join(RESULT_DIR, "per_image_records.csv.gz"), index=False)
    return res


rows, records = [], []
for variant in EVAL_VARIANTS:
    for seed in EVAL_SEEDS:
        for s in EVAL_STAGES:
            try:
                c, sha = load_checked(s, seed, variant)
            except FileNotFoundError:
                print(f"missing stage {s} seed {seed} {variant} — skipped"); continue
            m = make_model(variant); m.load_state_dict(c["state_dict"]); m.eval()
            prov = {"variant": variant, "seed": seed, "stage": s, "epoch": int(c["epoch"]), "sha256": sha[:12]}
            row = {**prov, "val_MAE": float(c["val_mae"])}
            for phase in EVAL_PHASES:
                path, t0 = _phase_path(sha[:12], phase), time.time()
                if os.path.exists(path):
                    out, how = json.load(open(path)), "cached"
                else:
                    out = PHASE_FNS[phase](m, prov, seed); write_json(out, path); how = f"{time.time() - t0:.0f}s"
                row.update(out["row"]); records += out["records"]
                print(f"  {variant}|seed{seed}|stage{s} {phase:<7} {how}")
            rows.append(row)
            results = _save_eval(rows, records)          # saved after every checkpoint
            print(f"{variant}|seed{seed}|stage{s}: clean {row.get('test_MAE', float('nan')):.2f} | "
                  f"seen {row.get('seen_mCorr_MAE', float('nan')):.2f} | unseen {row.get('unseen_mCorr_MAE', float('nan')):.2f} | "
                  + " ".join(f"{k}={v:.1f}" for k, v in row.items() if k.startswith("ENV")))
            del m
            if DEVICE == "cuda":
                torch.cuda.empty_cache()

results = _save_eval(rows, records)
write_json({"preset": EVAL_PRESET, "phases": list(EVAL_PHASES),
            "attack": {"eps": EVAL_EPS, "steps": ATTACK_STEPS, "restarts": ATTACK_RESTARTS, "objectives": list(ATTACK_OBJECTIVES),
                       "envelope": "per-image max |error| over clean, FGSM and PGD(objectives)"},
            "corruptions": {"seen": list(TRAIN_CORRUPTIONS), "unseen": list(UNSEEN_CORRUPTIONS),
                            "per_image_seed": "1000*severity + image index", "mixed": f"2 unseen families at severity {MIXED_SEVERITY}"},
            "max_images": EVAL_MAX_IMAGES}, os.path.join(RESULT_DIR, "evaluation_protocol.json"))
show = [c for c in ["variant", "seed", "stage", "epoch", "sha256", "val_MAE", "test_MAE", "test_RMSE", "test_NAE",
                    "test_GAMEgrid3", "test_GAMEimg3", "seen_mCorr_MAE", "unseen_mCorr_MAE", "mixed_unseen_MAE"] if c in results]
show += [c for c in results.columns if c.startswith("ENV")]
print(f"\npredict-the-mean test MAE {MEAN_BASELINE['test']:.2f}  |  all-zero prediction test MAE {te_c.mean():.2f}")
if len(results):
    print(results[show].round(2).to_string(index=False))
if len(EVAL_SEEDS) > 1 and len(results):
    num = [c for c in show[6:] if c in results]
    print("\nmean ± sd over seeds:\n", results.groupby(["variant", "stage"])[num].agg(["mean", "std"]).round(2).to_string())
