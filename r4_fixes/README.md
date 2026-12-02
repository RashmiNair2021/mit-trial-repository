# RMSC-Net R4 fixes

There are two ways to apply the fixes, depending on which notebook you run.

| Notebook you run | What to use |
|---|---|
| `RMSC_Net_Colab_R4.ipynb` (base R4) | `../RMSC_Net_Colab_R4_fixed.ipynb`, which already has every fix applied. Open it in Colab and run it top to bottom. |
| `RMSC_Net_Colab_R4_1.ipynb` (R4.1/R4.2 with MCNN/SANet baselines, extra datasets and the attack envelope) | The paste-in cells in this folder (`RMSC_Net_R4_1_fix_cells.ipynb`, or the `cell_*.py` files). |

## What each fix does

| Cell | Problem in R4 | Change |
|---|---|---|
| `cell_1_mobilenet_encoder.py` | The encoder is trained from random weights on 270 images and overfits: training loss keeps falling while validation MAE stalls after about 10–30 epochs. | Uses an ImageNet-pretrained MobileNetV2 encoder. MSRM, DAA, fusion and the decoder are unchanged. The variant `full_scratch` keeps R4's encoder. The MCNN/SANet baselines are not touched. |
| `cell_2_augmentation.py` | Training uses 512-px crops plus a horizontal flip only. Most images are barely larger than 512 px, so the crops are nearly identical. | Adds random rescaling (0.7–1.3×), 256-px crops (8 per image in Stage I, 4 in Stages II/III), random greyscale, and mild saturation/hue jitter. It adds no brightness, contrast, blur or noise, because those are corruption families held out for evaluation. |
| `cell_3_stage3_attack.py` | Stage III trains against a density-MSE attack but is selected and evaluated against a count attack. As a result, count-PGD MAE rose from about 4,000 to about 8,000. | The training attack cycles through `ADV_OBJ_TRAIN = ("count_abs", "density_mse")`, one objective per batch. `LR_S3` goes from 2e-5 to 5e-5. |
| `cell_4_fast_eval.py` | Sec. 16 takes hours per run and saves nothing until the end, so an interrupted run loses every number. | Adds `EVAL_PRESET = "quick"` and `EVAL_PHASES`. Each (checkpoint, phase) result is cached on Drive as soon as it is computed, and results are written after every checkpoint. Re-running the cell resumes where it stopped. |

## Where to paste the cells (R4_1)

1. Run Secs. 0–12b as usual. The 12b tests must pass.
2. Paste and run `cell_0_helpers.py`, then cells 1, 2 and 3, in a new cell **after 12b and before Sec. 13/14**.
3. Run Sec. 13 (optional), Sec. 14 (training) and Sec. 14b (baselines).
4. Replace the Sec. 16 cell with `cell_4_fast_eval.py`. Then run Secs. 16b–24 unchanged.

Notes:

- Cells 1 and 2 change the run identity, so Stages I–III are retrained in new checkpoint folders. Cell 3 on its own changes only the Stage III folder.
- The fix cells fold their own source into the checkpoint-folder hash, so they never resume an old R4 checkpoint. Running a fix cell a second time is safe.
- **To evaluate checkpoints you already trained**, run only `cell_4_fast_eval.py` in place of Sec. 16, in a session where you have *not* run cells 0–3. Otherwise the code hash differs and the old checkpoint folders are not found.
- If you re-run Sec. 4, 7, 8 or 12, re-run the fix cells after them.

## Still to do (not changed here)

- `DEN_LOSS_SCALE` and the crops-per-image values are still marked provisional. Run the Sec. 13 sweep.
- `GT_SIGMA = 3` density cells (24 px) is very blurred for ShanghaiTech A. Values of 1–1.5 cells are worth trying.
- B_sanet's output layer died in training (its train-mode output went to zero). Set `CFG["OUT_ACT"] = "softplus"` for **all** models and seeds if you want that baseline.
