# ── R4-fix 3  Stage III: train against the attack it is selected and evaluated on ─────────────
# Why: Stage III generated its training attack with objective="density_mse" (per-pixel density error),
# but chose checkpoints and was evaluated with a COUNT attack (objective="count_abs"). Those are
# different directions in input space, so the count-PGD MAE rose (~4,000 -> ~8,000) while the
# training loss fell. LR_S3 = 2e-5 also left little room to move away from the Stage II weights.
#
# What changes: inside train_stage3 every call that asks for the density-MSE training attack is
# served by the next objective in CFG["ADV_OBJ_TRAIN"], cycling batch by batch (default: count_abs,
# density_mse, count_abs, ...). Selection and evaluation attacks (objective="count_abs" etc.) pass
# through unchanged. LR_S3 goes to 5e-5. Both settings are part of the Stage III folder name, so
# your Stage I and II checkpoints are reused and only Stage III is retrained.
CFG.update(
    LR_S3=5e-5,                                     # R4: 2e-5
    ADV_OBJ_TRAIN=("count_abs", "density_mse"),     # R4: density_mse only; ("count_abs",) = count attack only
)
assert set(CFG["ADV_OBJ_TRAIN"]) <= {"count_abs", "density_mse", "overcount", "undercount"}, CFG["ADV_OBJ_TRAIN"]
add_stage_keys(3, ["ADV_OBJ_TRAIN"])

# Keep handles on R4's own functions, also when this cell is run a second time.
if not getattr(train_stage3, "_fix3", False):
    _R4_train_stage3 = train_stage3
if not getattr(pgd_attack, "_fix3", False):
    _R4_pgd_attack = pgd_attack


def train_stage3(seed, variant="full"):
    """R4's train_stage3, with the training attack's objective taken from CFG["ADV_OBJ_TRAIN"]."""
    objs, calls = tuple(CFG["ADV_OBJ_TRAIN"]), [0]

    def pgd_attack_for_training(model, imgs, dens, eps, *args, objective="count_abs", **kw):
        if objective == "density_mse":              # only the Stage III training attack asks for this
            objective = objs[calls[0] % len(objs)]
            calls[0] += 1
        return _R4_pgd_attack(model, imgs, dens, eps, *args, objective=objective, **kw)
    pgd_attack_for_training._fix3 = True

    g = globals()
    g["pgd_attack"] = pgd_attack_for_training       # train_stage3 looks pgd_attack up at call time
    try:
        return _R4_train_stage3(seed, variant)
    finally:
        g["pgd_attack"] = _R4_pgd_attack


train_stage3._fix3 = True
print(f"Stage III fix ready: LR_S3={CFG['LR_S3']}, training attack objectives cycle {CFG['ADV_OBJ_TRAIN']}")
