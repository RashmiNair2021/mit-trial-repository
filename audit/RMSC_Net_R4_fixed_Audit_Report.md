# RMSC-Net: Technical and Scientific Audit of the Proposed Architecture and the R4-fix Colab Implementation

**Audited artefacts**

| # | Artefact | Role in this audit |
|---|---|---|
| 1 | `rmscnet_architecture (1).png` | Original design: whole network |
| 2 | `msrm_module (2).png` | Original design: MSRM |
| 3 | `daa_module (1).png` | Original design: DAA |
| 4 | `training_pipeline (1).png` | Original design: three-stage robust training |
| 5 | `RMSC_Net_Colab_R4_fixed.ipynb` (42 cells, Colab T4 metadata) | Refined implementation ("R4-fix") |

**Notation.** "Cell *n*" is the 0-based index of the cell in the `.ipynb` file. "§*k*" is the notebook's own section number (e.g. cell 6 = §4 Model). The notebook was **not modified**: it was copied to a scratch folder for reading and measurement.

**Evidence levels used throughout**

- **[V-exec]**: verified by running the notebook's own code here (CPU, PyTorch 2.15.0, torchvision 0.29.2, Intel Xeon @ 2.30 GHz, 4 threads). The model cell (cell 6) and the loss class (cell 14) were executed verbatim. ImageNet weights could not be downloaded (network policy), so the MobileNetV2 encoder used `pretrained=False`. This changes no shape, parameter or MAC count.
- **[V-static]**: verified by reading the code. It was not executed.
- **[Inference]**: a technical inference from the code. It needs experimental confirmation.
- **[Proposal]**: a recommended change. It does not exist in the notebook.
- **[Self-reported]**: a statement in the notebook's Markdown that cannot be checked from the available evidence.

**Execution limits (stated once, applies everywhere).** ShanghaiTech Part A, a GPU and the ImageNet weights were not available in this environment. **No training, evaluation, corruption benchmark or attack was run.** The notebook itself contains **no stored outputs**: all 42 cells have `execution_count = null` and `outputs = []`. As a result, **this audit contains no experimental result, and none could be extracted.**

---

## 1. Executive summary

1. **No experimental evidence exists.** The R4-fix notebook has never been saved with outputs. It says so itself: it was run "end to end only as a CPU smoke test on synthetic images" and "has **not** been trained on ShanghaiTech" (cell 0). The previous R4 run reportedly reached a validation MAE of about 220 and produced no test numbers (cell 1, [Self-reported]). Every accuracy, robustness, ablation and novelty claim is therefore currently **unsupported**.
2. **The implementation is a substantially different network from the diagrams.** It is a MobileNetV2 encoder. MSRM and DAA form a **side branch applied only to F3**. Fusion uses per-sample softmax weights. The decoder has **no upsampling** and outputs a density map at stride 8. Some deviations are well-justified engineering improvements: the pretrained encoder, the standard-convolution stem, the stride-8 output, the head initialisation, frozen BN running statistics, and the held-out corruption protocol. Others remove research content that the diagrams promise: the spatial reliability gate, the DAA residual, joint environmental and adversarial consistency, and the adversarial feature term.
3. **DAA is not degradation-aware as implemented.** It is CBAM (channel attention using both average and max pooling, then spatial attention without BN) followed by an SE gate. The "reliability gate" is **channel-only** (R ∈ [0,1]^{C×1×1}, [V-exec]). It receives **no degradation signal or supervision**. The DAA output has **no residual**, and the three cascaded sigmoids shrink the feature norm to 0.175× the input at initialisation ([V-exec]). The notebook itself flags the name as unjustified (cell 6, `[I-12]`).
4. **The original diagrams contain mathematical errors.**
   - The MSRM receptive fields 3/7/13/23 are those of a **sequential cascade** of d = 1, 2, 3, 5. The **parallel** branches drawn have RF 3/5/7/11 ([V-exec]).
   - The MSRM scale annotations are inverted: d = 1 is labelled "larger, nearby heads".
   - The DAA formula F_out = F_s ⊙ R + F contradicts the claim "R ≈ 0: suppress", because the residual passes F through unchanged.
   - The training-diagram consistency loss uses D_a in Stage II, before adversarial images exist.
5. **The training framework has three real stages, but they differ from the design.** Stage III trains on clean + adversarial images only. **Environmental corruptions are dropped in Stage III**, and Stage III checkpoint selection ignores corruption robustness. The final model may therefore lose Stage II robustness. This is not measured.
6. **There is a methodological risk in BatchNorm handling** ([Inference], mechanism shown by [V-exec] on random weights). Perturbed forward passes use *batch* statistics of the perturbed batch, but inference uses clean *running* statistics. Train-mode BN absorbed most of a global brightness shift: the relative feature change was 0.60 with batch statistics versus 2.19 with running statistics. In Stage III, the attack is crafted against the eval-mode network but trained through the train-mode network.
7. **The "lightweight" claim holds only relative to VGG-class models.** The trained model (`encoder="mnv2"`) has **2,287,239 parameters** (8.7 MB fp32), **2.51 GMAC at 512²** and **7.53 GMAC at 768×1024** ([V-exec]). MSRM alone is 26.4 % of the parameters and 24.4 % of the MACs. The notebook's paper notes (cell 41) still quote **1,152,743 parameters**, which is the *scratch* network that is **not** the trained model. The repository's `paper/sha_comparison_table.tex` quotes a third figure (1.65 M, 16.1 GFLOPs) from a different notebook lineage.
8. **The engineering hygiene is good.** The notebook has:
   - provenance hashing
   - per-stage checkpoints with parent SHA-256
   - stratified validation split
   - predict-the-mean baselines
   - pixel-space L∞ attacks with correct per-channel ε scaling
   - gradient-masking diagnostics
   - image-level MAE/RMSE, correctly labelled as RMSE
   - Holm-corrected paired tests
   - unit tests before training

   It also has real defects:
   - the evaluation cache key ignores code changes
   - `CFG["GT_SIGMA"]` has no effect on the data
   - peak GPU memory is never reset between measurements
   - the "unseen" corruption families heavily overlap the seen ones
9. **Recommendation: Option C, a hybrid.**
   - Keep the R4-fix engineering: encoder, stride-8 output, head init, protocol, provenance.
   - Update the diagrams to match it.
   - Restore and *test* the missing research mechanisms: a spatial reliability gate with residual, joint clean + corrupted + adversarial consistency in Stage III, and a principled BN treatment.
   - Run the essential experiment set in §14 before any manuscript work.
10. **Publication readiness: not ready for any venue.** No result exists. After the essential experiments (≥ 3 seeds, retrained ablations, strong attacks, a real-weather test set), an IEEE conference paper is plausible. A Q2 journal additionally needs the full ablation matrix, comparisons with CBAM/SE and robust-training baselines, and cross-dataset evaluation. A Q1 claim needs evidence that DAA/reliability gating is genuinely degradation-specific.

---

## 2. Original proposed architecture: reconstruction

### 2.1 Whole network (figure 1)

| Stage | As drawn | Tensor (as implied) | Ambiguities and problems |
|---|---|---|---|
| Input | 3 × H × W | 3×H×W | — |
| Robust Feature Stem | DWConv 3×3 + BN + ReLU → PWConv 1×1 + BN + ReLU | C×H/2×W/2 (label on arrow) | A depthwise 3×3 on a 3-channel input is only 27 weights, so it cannot mix colour channels before the 1×1. No stride is marked on any layer, yet the output is H/2. C is unspecified. |
| Encoder | DS-Conv blocks: F1 64 ch s1, F2 128 ch s2, F3 256 ch s2, F4 512 ch s2 | F1 64×H/2, F2 128×H/4, F3 256×H/8, F4 512×H/16 (cumulative, taking the stem as /2) | Strides are per block. The absolute strides are therefore /2, /4, /8, /16. |
| MSRM | Input "F". Four DWConv branches d = 1, 2, 3, 5 → concat → Conv1×1 → + residual from the encoder | Not stated | **Ambiguous:** arrows F1..F4 all point into MSRM's "F", but only one module is drawn. The figure does not say whether MSRM is applied per level, to the deepest level only, or to a concatenation (which is impossible without resampling, since channels and resolutions differ). |
| DAA | CA → SA → reliability gate → F_s ⊗ R + F | — | **Ambiguous:** DAA emits four arrows F1..F4 into fusion, which implies per-level application or reuse. Two long skip lines from the encoder also go to fusion, so it is unclear whether fusion receives raw or DAA-processed features. |
| Robust Multi-Scale Fusion | 4 × (Conv1×1 + Resize) → adaptive weighted sum Σ α_i F̂_i | Common resolution not stated | It is not stated whether α_i are normalised, scalar, channel-wise, spatial or input-dependent. |
| Density Decoder | Bilinear ↑×2 → DWConv 3×3 + BN + ReLU → PWConv 1×1 → Conv 1×1 → D(x,y) | Output resolution not stated | The fusion resolution is unknown, so the output stride cannot be derived. There is no output non-negativity (ReLU/Softplus) on the final map. |
| Count | C = Σ D(x,y) | scalar | Valid only if the GT density is built at the same resolution and with sum = N. |

**Unresolvable from the figures (not assumed here):** the level(s) MSRM/DAA act on, the fusion resolution and the output stride.

### 2.2 MSRM (figure 2)

As drawn: F (C×H×W) → split into 4 branches DWConv3×3 (d = 1, 2, 3, 5) → concat (4C) → Conv1×1 + BN + ReLU (→ C) → + F.

$$F'_{MS}=F+\mathrm{ReLU}\big(\mathrm{BN}(W_{1\times1}[B_1;B_2;B_3;B_4])\big),\qquad B_i=\mathrm{DW}^{3\times3}_{d_i}(F)$$

| Check | Result |
|---|---|
| Padding for size preservation | p = d for a 3×3 kernel with dilation d. Correct in code (`p = d*(k-1)//2`). |
| Concatenation | 4C channels. The 1×1 conv reduces to C, so the residual is shape-compatible. |
| **Receptive field per branch** | A single 3×3 kernel with dilation d spans **2d + 1**: **3, 5, 7, 11** for d = 1, 2, 3, 5 ([V-exec], gradient support of one output pixel). Each branch samples only 9 taps. |
| **Diagram values 3, 7, 13, 23** | These equal the **cumulative RF of a sequential cascade** d = 1 → 2 → 3 → 5 (3, 3+4 = 7, 7+6 = 13, 13+10 = 23; [V-exec]). They are **wrong for the parallel design drawn**. |
| Coverage | The union of the four parallel branches covers **33 of the 121** positions of the 11×11 window ([V-exec]). This sparse sampling is not the cascade "gridding" artefact of Wang et al. (2018), but the large-d branches remain sparse. |
| **Scale semantics** | Inverted. The diagram assigns d = 1 (RF 3) to "larger, nearby heads" and d = 5 (RF 11) to "tiny, distant heads". A larger receptive field is normally matched to *larger* objects (cf. MCNN's large filters for large heads). The intended logic of "more context for tiny heads in dense regions" must be argued explicitly if kept. |
| RF in pixels | The RF is in **feature cells**. At stride 16 (where the code applies MSRM) the module's own span is 48–176 px, *added* to the encoder's RF. The diagram gives no stride. |
| Parameters (pure-DW design, C = 256) | 4×(9C + 2C BN) + 4C² + 2C ≈ **274 K**. The 1×1 fusion dominates. |

**Correction to the diagram:** "Receptive field (per branch, in F-cells): 3×3, 5×5, 7×7, 11×11". Alternatively, change the module to a cascade (HDC style) if 23×23 is wanted.

### 2.3 DAA (figure 3)

Drawn as three columns from F, but the formulas chain them:

- Channel attention: A_c = σ(MLP(GAP(F))), r = 16; F_c = A_c ⊗ F.
- Spatial attention: A_s = σ(BN(Conv7×7([Avg_C; Max_C](F_c)))); F_s = A_s ⊗ F_c.
- Reliability gate: R = σ(g_θ(F_s)) ∈ [0,1]^{C×H×W}, with g_θ a "small conv network".
- Output: **F_out = F_s ⊗ R + F**.

**Sequential or parallel?** The layout looks parallel, but A_s acts on F_c and g_θ acts on F_s. The intended computation is therefore **sequential**: CA → SA → gate. The figure is internally inconsistent: the gate's input arrow comes from F, while its label says g_θ(F_s).

**Is the gate a corruption detector?** Nothing in the design makes it one. R is trained only through the counting and consistency losses, so it is a third, generic attention map. The "Clean: R ≈ 1.0 / Corrupted: R ≈ 0.3" inset is an unsupported illustration.

**Residual bypass.** In F_out = F_s⊗R + F, when R → 0 the output is F itself, *including the corrupted content*. The gate can only modulate an *additive* correction; it **cannot suppress** F. The "R ≈ 0: suppress" annotation therefore contradicts the formula. A gate that is meant to suppress must multiply the whole path, for example F_out = R ⊙ (F + F_s) or F_out = R⊙F_s + (1−R)⊙ψ(F) with a learned or neutral fill-in ψ.

### 2.4 Robust Multi-Scale Fusion (figure 1)

The intended formula is F_fusion = Σ_i α_i·Resize(Conv1×1(F_i)). The normalisation, granularity and input dependence of α_i are **unspecified**. The word "Robust" is attached to no mechanism.

### 2.5 Density Decoder (figure 1)

Bilinear ↑×2 → DW3×3 + BN + ReLU → PW1×1 → Conv1×1 → D. The output resolution depends on the unspecified fusion resolution. There is no non-negativity constraint. Count preservation under resizing is not discussed: bilinear up-sampling by ×2 multiplies the integral by about 4 unless the map is rescaled.

### 2.6 Training framework (figure 4)

- **Stage I:** L_density + L_count on clean images.
- **Stage II:** + L_consistency on corrupted images (noise, blur, fog, rain, low-light, JPEG).
- **Stage III:** + adversarial images (FGSM/PGD), "full loss".

Losses as drawn:

- L_density = ‖D_c − D_GT‖²₂
- L_count = |C_pred − C_GT| (titled "Count *Consistency* Loss", but it is GT supervision)
- L_consistency = ‖D_c − D_n‖₁ + ‖D_c − D_a‖₁
- L_feature = 1 − cos(F_c, F_n)
- Total: λ_d L_d + λ_c L_c + λ_cons L_cons + λ_f L_f

**Inconsistencies in the training diagram:**

- Stage II adds L_consistency, which contains D_a, before adversarial data exist.
- L_feature receives a dashed arrow from F_a, but its formula uses only F_n.
- The feature taps F_c, F_n, F_a are drawn under Encoder, MSRM and DAA respectively. This suggests three *different* layers for the three image types, which cannot be the intent.

---

## 3. Actual implemented architecture: reconstruction (cell 6, §4)

The **trained** model is `RMSCNet(**ABLATION_VARIANTS["full"])` with `ENCODER = "mnv2"` (cell 6, end; cell 19 `build_model`). The class default `RMSCNet()` is the *scratch* R3/R4 network. It is used in the §5 sanity check (cell 7), in several §12b tests (cell 21) and in the §15 legacy diagnostic (cell 27).

```text
x (B,3,H,W), ImageNet-normalised
└─ MobileNetV2.features[0:4]   → raw /4  (24 ch) ─ proj 1×1+BN+ReLU → F1 (64,  H/4,  W/4)
   └─ features[4:7]            → raw /8  (32 ch) ─ proj            → F2 (128, H/8,  W/8)
      └─ features[7:14]        → raw /16 (96 ch) ─ proj            → F3 (256, H/16, W/16)
         └─ features[14:17]    → raw /32 (160ch) ─ proj            → F4 (256, H/32, W/32)
F3 → MSRM → F3m → DAA → F3d                      (side branch; F4 is computed from RAW F3)
Fusion([F1, F2, F3d, F4]) at (H/8, W/8): align 1×1 (→256) + bilinear resize; per-sample softmax weights
Decoder: DSConv 256→128 → DSConv 128→64 → DSConv 64→32 → Conv1×1 32→1   (no up-sampling)
density = ReLU(z)   (or Softplus);   count = Σ density
```

Implementation details [V-static, confirmed by V-exec]:

| Module | Code | Exact operation |
|---|---|---|
| `MSRMBranch` | `DWConv(ch,d)` → `Conv1×1` → `BN` → `ReLU` | Each branch is a full **depthwise-separable** conv (DW3×3_d + BN + ReLU + PW1×1 + BN + ReLU), not a DWConv alone |
| `MSRM.forward` | `fuse(cat(branches)) + res_proj(x)` | fuse = Conv1×1(1024→256) + BN + ReLU. The residual is a **learned 1×1 projection** (`res_proj`), not identity. There is no activation after the sum. |
| `ChannelAttention` | `σ(fc(GAP x) + fc(GMP x))`, r = 16 | CBAM channel attention (avg **and** max). The diagram shows GAP only. |
| `SpatialAttention` | `σ(Conv7×7([mean_c; max_c]))`, no BN | CBAM spatial attention. The diagram shows BN. |
| `ReliabilityGate` | `σ(FC(ReLU(FC(GAP x)))) · x`, r = 4, with bias | **SE block.** R ∈ [0,1]^{C×1×1} |
| `DAA.forward` | `x=x*ca(x); x=x*sa(x); return gate(x)` | **No residual.** F_out = R ⊙ F_s |
| `RobustFusion` | `align` 1×1 (no BN/bias) + bilinear resize to (H/8, W/8). F1 resized **before** projection (`RESAMPLE_FIRST`). `weight_net` = GAP(concat) → Linear(1024→4) → softmax | α ∈ Δ³ per sample: **scalar, normalised, input-dependent** |
| `DensityDecoder` | `DensityDecoder(fusion_ch, n_upsample=3, upsample=False)` | Three DSConvs halve the channels. **`upsample=False` → no up-sampling** |
| `init_density_head` | weights ~ N(0, 1e-3), bias = mean GT density per 8×8 cell | Starts as the predict-the-mean model, with a live ReLU |
| `return_features=True` | returns `(density, f3m)` | The feature-consistency tap is the **MSRM output** (pre-DAA) |

---

## 4. Component-wise comparison matrix

| # | Component | Original design | Notebook implementation | Code evidence | Match status | Technical impact | Recommended action |
|---|---|---|---|---|---|---|---|
| 1 | Robust Feature Stem | DW3×3 + BN + ReLU → PW1×1 + BN + ReLU, output /2 | mnv2: `nn.Identity()`; MobileNetV2's own first layer (standard 3×3 s2 conv + BN + ReLU6). Scratch: 3×3 s2 standard conv + BN + ReLU → DSConv | cell 6 `RMSCNet.__init__`, `RobustStem` | Improved implementation | A standard first conv mixes RGB; a DW conv on 3 channels cannot. It also allows ImageNet pre-training. Nothing "robust" in either version. | **Retain; update diagram** ("MobileNetV2 stem"). Drop "Robust" from the name. |
| 2 | Lightweight Multi-Scale Encoder | 4 DS-Conv blocks, 64/128/256/512 ch, strides 1/2/2/2 after stem | ImageNet MobileNetV2 `features[0:17]` (inverted residuals), raw widths 24/32/96/160 projected by 1×1 + BN + ReLU to **64/128/256/256**, strides **/4, /8, /16, /32** | cell 6 `MobileNetV2Encoder` | Modified with justification ([Self-reported] R4-fix 1: scratch encoder overfitted on 270 images) | Probably large accuracy gain (standard practice). +1.13 M params vs scratch. F4 is 256 ch, not 512. | **Retain; update diagram**; report `full_scratch` as a retrained ablation (already defined). |
| 3 | MSRM | Parallel DW d = 1/2/3/5 → concat → 1×1 + BN + ReLU → + F (identity). Level ambiguous. | Same topology, but each branch adds PW1×1 + BN + ReLU, and the residual is a learned 1×1 projection. Applied **only to F3**, as a side branch. | cell 6 `MSRMBranch`, `MSRM`, `RMSCNet.features` | Partially implemented / modified without sufficient justification | 603,648 params (26.4 %), 0.613 GMAC at 512² (24.4 %) [V-exec]. About 330 K params above the pure-DW design. The projected residual removes the identity path. | **Retain subject to experimental validation**: ablate per-branch PW (MSRM-lite) and identity residual. Correct the RF labels. |
| 4 | Channel attention | GAP → MLP (r = 16) → σ → ⊗ | GAP **and** GMP → shared MLP (r = 16, no bias) → σ → ⊗ | cell 6 `ChannelAttention` | Functionally equivalent (CBAM variant) | Standard CBAM; negligible params (8,192) | Retain; update diagram (add GMP); cite CBAM. |
| 5 | Spatial attention | [Avg; Max] → Conv7×7 + BN → σ → ⊗ | Same **without BN** | cell 6 `SpatialAttention` | Functionally equivalent (CBAM) | 98 params; BN on a 1-channel map is unnecessary | Retain; remove BN from diagram. |
| 6 | Reliability gate | Small conv net on F_s → σ → R ∈ [0,1]^{C×H×W}, element-wise | SE gate: GAP → FC(256→64) → ReLU → FC(64→256) → σ → R ∈ [0,1]^{C×1×1} | cell 6 `ReliabilityGate` | **Incorrect implementation** of the stated design (different granularity) | Cannot suppress spatially local degradation (rain streaks, local blur, occlusion). Same mechanism as CA, applied twice. No degradation signal. | **Restore** a spatial gate (DW3×3 + PW1×1 → σ, C×H×W) and **ablate** it against the SE gate. Add optional degradation supervision (§15). |
| 7 | DAA residual | F_out = F_s ⊗ R + F | None: F_out = F_s ⊗ R | cell 6 `DAA.forward` | **Missing** | Feature norm × 0.175 at init [V-exec]. Three cascaded sigmoids attenuate gradients. Fusion `align` has no BN, so scale is restored only in the decoder BN. | **Restore a residual**, with the gate semantics fixed (§2.3, §15). Ablate with and without. |
| 8 | Robust Multi-Scale Fusion | Conv1×1 + Resize per level, Σ α_i F̂_i, α unspecified | 1×1 align (no BN) + bilinear to /8; α = softmax(Linear(GAP(concat))) **per sample, scalar** | cell 6 `RobustFusion` | Functionally equivalent (now specified) | 184,324 params. "Robust" is not substantiated (stated by the notebook itself, cell 41). | Retain; rename "Adaptive multi-scale fusion"; ablate against `uniform` (variant exists). |
| 9 | Density decoder | ↑×2 bilinear → DW3×3 + BN + ReLU → PW1×1 → Conv1×1 | 3 × DSConv (256→128→64→32) → Conv1×1, **no up-sampling**, output **/8**, then ReLU (or Softplus) | cell 6 `DensityDecoder(..., upsample=False)` | Modified with justification ([Inference]: GT built at /8, so no resizing and exact count conservation) | 47,521 params; avoids the integral scaling of up-sampling | **Retain; update diagram** (no ↑, output H/8 × W/8, ReLU output). |
| 10 | Crowd count | C = Σ D | `pred.sum()`; GT density built at /8 with ΣD = N exactly (renormalised) | cells 10, 14, 29 | Exact match | Count is exact by construction; §7b checks \|ΣD − N\| < 1e-2 | Retain. |
| 11 | Environmental robustness | Noise, blur, fog, rain, low-light, JPEG in Stage II | Stage II trains on **gaussian_noise, impulse_noise, defocus_blur, brightness, jpeg** (`heldout`). Fog (`haze`), rain and low-light are **evaluation-only** (unseen). 13 families × 5 severities. | cell 16 `PROTOCOLS`, `SEVERITY_PARAMS` | Modified with justification (held-out evaluation is better methodology) | Diagram's training set ≠ implementation. "Unseen" overlaps seen (§8). Fog and rain are synthetic, not physically based. | Retain protocol; **update diagram**; add a real-weather test set; re-tier unseen families (§8). |
| 12 | Adversarial robustness | FGSM/PGD in Stage III | PGD-7 training (ε = 4/255 pixel L∞, α = 1/255, random start, objective alternating count_abs / density_mse). FGSM + PGD evaluation (count_abs). | cells 13, 17, 19 | Exact match in spirit; more rigorous in detail | The "quick" evaluation preset (5 steps, 1 restart, ε = train ε) is weak | Retain; make the "paper" preset (and stronger attacks) mandatory for reported numbers. |
| 13 | Consistency learning | ‖D_c−D_n‖₁ + ‖D_c−D_a‖₁ jointly | Stage II: s²·MSE(sg(D_c), D_n). Stage III: s²·MSE(sg(D_c), D_a). **Never joint; L2 not L1; clean target detached.** | cell 14 `RMSCNetLoss.terms`; cell 19 | Partially implemented / modified without sufficient justification | Environmental consistency is absent in Stage III, so forgetting is possible | **Restore** the joint term in Stage III (§15). Document L2 + stop-gradient. |
| 14 | Feature-level robustness | 1 − cos(F_c, F_n) | λ_f·mean_b(1 − cos(vec F3m_c, vec F3m_n)) on the MSRM output, Stage II only. Clean features **not** detached. | cell 14; cell 6 `return_features` | Partially implemented | Not used in Stage III; tap is pre-DAA | Retain; document tap; optionally add the adversarial term in Stage III; ablate λ_f = 0. |
| 15 | Progressive training | 3 stages: clean → +env → +adv ("full loss") | 3 genuinely separate stages, each initialised from the previous **best** checkpoint (SHA-256 checked), new AdamW optimiser, cosine LR. Stage III = clean + adv only. Stage-specific selection rules. | cell 19 `train_stage1/2/3`, `run_pipeline` | Partially implemented (Stage III ≠ "full") | Weights transferred, optimiser state reset (reasonable). Selection logic is good. | Retain staging; make Stage III include env corruptions. |

**Effect of each deviation:**

| Deviation | Accuracy | Robustness | Generalisation | Efficiency | Stability | Novelty | Reproducibility |
|---|---|---|---|---|---|---|---|
| MobileNetV2 encoder | ↑ likely | ? | ↑ likely | ↓ (+1.13 M params) | ↑ | ↓ (standard backbone) | ↑ (standard) |
| Channel-only gate, no residual | ? | ↓ claim strength | ? | ≈ | ↓ (attenuation) | ↓ | ≈ |
| MSRM side branch on F3 only | ? | ? | ? | ≈ | ≈ | ≈ | — (diagram mismatch) |
| No decoder up-sampling | ≈ | ≈ | ≈ | ↑ | ↑ | ≈ | ↑ |
| Stage III without corruptions | ? | ↓ env (possible) | ? | ↑ | ≈ | ↓ (no joint objective) | ≈ |
| Held-out corruption protocol | ≈ | ↑ validity of claims | ↑ | ≈ | ≈ | ↑ methodology | ↑ |

(↑ better, ↓ worse, ≈ neutral, ? requires experiment.)

---

## 5. Tensor dimension and computational audit

**Measurement set-up.** [V-exec]: the notebook's cell 6 was executed verbatim. Input was 1×3×512×512 (the resolution used by §5, cell 7), batch 1, fp32. Hardware was CPU (Intel Xeon @ 2.30 GHz, 4 threads), PyTorch 2.15.0+cu132 running on CPU. MACs were counted with the notebook's own method (Conv2d + Linear only, cell 7 `conv_linear_macs`). Parameters are exact. Latency is CPU-only and indicative; it is **not** the T4 figure.

### 5.1 Trained model (`encoder="mnv2"`), 512×512 input

| Layer / module | Input shape | Operation | Kernel | Stride | Dilation | Output shape | Params |
|---|---|---|---|---|---|---|---|
| stem | 1×3×512×512 | Identity | — | — | — | 1×3×512×512 | 0 |
| encoder.stages[0] (mnv2 f[0:4]) | 1×3×512×512 | 3×3 conv s2 + 3 inverted residuals | 3×3 | /4 total | 1 | 1×24×128×128 | 15,792 |
| encoder.proj[0] | 1×24×128×128 | 1×1 + BN + ReLU | 1×1 | 1 | 1 | **F1** 1×64×128×128 | 1,664 |
| encoder.stages[1] (f[4:7]) | 1×24×128×128 | inverted residuals | 3×3 DW | 2 | 1 | 1×32×64×64 | 39,696 |
| encoder.proj[1] | 1×32×64×64 | 1×1 + BN + ReLU | 1×1 | 1 | 1 | **F2** 1×128×64×64 | 4,352 |
| encoder.stages[2] (f[7:14]) | 1×32×64×64 | inverted residuals | 3×3 DW | 2 | 1 | 1×96×32×32 | 487,040 |
| encoder.proj[2] | 1×96×32×32 | 1×1 + BN + ReLU | 1×1 | 1 | 1 | **F3** 1×256×32×32 | 25,088 |
| encoder.stages[3] (f[14:17]) | 1×96×32×32 (raw) | inverted residuals | 3×3 DW | 2 | 1 | 1×160×16×16 | 795,264 |
| encoder.proj[3] | 1×160×16×16 | 1×1 + BN + ReLU | 1×1 | 1 | 1 | **F4** 1×256×16×16 | 41,472 |
| msrm.branches[0..3] | 1×256×32×32 | DW3×3 + BN + ReLU → PW1×1 + BN + ReLU | 3×3 / 1×1 | 1 | 1, 2, 3, 5 | 4 × 1×256×32×32 | 4 × 68,864 |
| msrm (concat) | 4 × 1×256×32×32 | concat | — | — | — | 1×1024×32×32 | 0 |
| msrm.fuse | 1×1024×32×32 | 1×1 + BN + ReLU | 1×1 | 1 | 1 | 1×256×32×32 | 262,656 |
| msrm.res_proj + add | 1×256×32×32 | 1×1, sum | 1×1 | 1 | 1 | **F3m** 1×256×32×32 | 65,536 |
| daa.ca | 1×256×32×32 | GAP, GMP → MLP 256→16→256 → σ | 1×1 | — | — | 1×256×1×1 | 8,192 |
| daa.sa | 1×256×32×32 | [mean; max] → 7×7 → σ | 7×7 | 1 | 1 | 1×1×32×32 | 98 |
| daa.gate | 1×256×32×32 | GAP → FC 256→64 → ReLU → FC 64→256 → σ, × | 1×1 | — | — | **F3d** 1×256×32×32 | 33,088 |
| fusion.align[0] (after resize) | 1×64×64×64 | bilinear 128→64, then 1×1 | 1×1 | — | — | 1×256×64×64 | 16,384 |
| fusion.align[1] | 1×128×64×64 | 1×1 | 1×1 | 1 | 1 | 1×256×64×64 | 32,768 |
| fusion.align[2] | 1×256×32×32 | 1×1, then bilinear ×2 | 1×1 | — | — | 1×256×64×64 | 65,536 |
| fusion.align[3] | 1×256×16×16 | 1×1, then bilinear ×4 | 1×1 | — | — | 1×256×64×64 | 65,536 |
| fusion.weight_net | 1×1024×64×64 | GAP → Linear 1024→4 → softmax | — | — | — | 1×4 (Σ = 1, [V-exec]) | 4,100 |
| fusion (weighted sum) | 4 × 1×256×64×64 | Σ α_i F̂_i | — | — | — | 1×256×64×64 | — |
| decoder[0..2] | 1×256×64×64 | DSConv 256→128→64→32 | 3×3 DW + 1×1 | 1 | 1 | 1×32×64×64 | 47,488 |
| decoder[3] | 1×32×64×64 | 1×1 (head, bias = mean density) | 1×1 | 1 | 1 | 1×1×64×64 | 33 |
| output | 1×1×64×64 | ReLU | — | — | — | **D** 1×1×64×64 (= H/8) | — |

Other resolutions [V-exec]: 256² → 1×1×32×32; 768×1024 → 1×1×96×128; 259×351 → 1×1×32×43. Batch processing works for B = 2 (cell 21 tests). Shapes, broadcasting (`w[:, i:i+1]` (B,1,1,1) × (B,256,h,w)), concatenation and residual addition are all consistent. All parameters receive gradient (cell 21 test, [V-static]).

**Training-resolution observation [V-exec + Inference].** With 256-px training crops, F3 is **16×16** and F4 is **8×8**. The d = 5 branch then spans 11 of 16 cells, so most of its taps fall into zero padding near borders. At test time (full ShanghaiTech A images, typically up to 768×1024) F3 is about 48×64. This train/test context mismatch could hurt the large-dilation branch. It should be checked with the MSRM ablation at matched resolutions.

### 5.2 Totals

| Quantity | Trained model (mnv2) | Scratch (R3/R4) | Status |
|---|---|---|---|
| Total parameters (all trainable) | **2,287,239** | **1,152,743** | Measured; scratch figure matches the cell 7 assert |
| Encoder (backbone + proj) | 1,410,368 (1,337,792 + 72,576) | 273,568 + stem 2,304 | Measured |
| **MSRM** | **603,648 (26.4 %)**: branches 275,456 · fuse 262,656 · res_proj 65,536 | 603,648 (52.4 %) | Measured |
| **DAA** | **41,378 (1.8 %)**: CA 8,192 · SA 98 · gate 33,088 | same | Measured |
| **Fusion** | **184,324 (8.1 %)** | same | Measured |
| Decoder | 47,521 (2.1 %) | same | Measured |
| Conv + Linear MACs @ 512² | **2.509 G** (encoder 1.417 · MSRM 0.613 · DAA 0.0001 · fusion 0.285 · decoder 0.193) | **2.077 G** (matches cell 41's "2.08 G") | Measured |
| Conv + Linear MACs @ 768×1024 | **7.526 G** (≈ 15.05 GFLOPs at FLOPs = 2·MACs) | 6.231 G | Measured |
| Model size (fp32 weights) | 8.73 MB | 4.40 MB | Computed |
| CPU latency @ 512², median of 10 | 57.8 ms | 48.7 ms | Measured; CPU only |
| GPU latency / peak memory | **Not measured** (no GPU) | — | Cell 7 has the protocol, but see bug B-07 |

**Is "lightweight" justified?** Only relative to VGG-backbone counters. The repository table lists CSRNet at 16.26 M params and 651 GFLOPs at 1024×768; that is a repository figure, not re-measured here. Against that, 2.29 M params and about 15 GFLOPs is an order of magnitude smaller. It is **not** lightweight relative to MCNN (0.13 M) or SANet (0.91 M, repository table). Its encoder is half a MobileNetV2. The term should be qualified ("~2.3 M parameters, ~15 GFLOPs at 1024×768"), and parameters, FLOPs, input size and tool should be stated for every compared method. Note that the repository's `sha_comparison_table.tex` row for RMSC-Net (1.65 M, 16.1 GFLOPs) does **not** correspond to the R4-fix model.

---

## 6. Mathematical formulation comparison

| Loss component | Proposed equation | Implemented equation (cell 14 `RMSCNetLoss.terms`, [V-exec]) | Weight (CFG, cell 13) | Training stage | Mathematical validity | Recommendation |
|---|---|---|---|---|---|---|
| Density | ‖D_c − D_GT‖²₂ (sum) | λ_d · **mean** over B·h·w of (s·D − s·D_GT)² = λ_d s² · MSE | λ_d = 1, s = 25 → **effective 625** | I, II (clean only); III (clean **and** adversarial, each × ½) | Valid. Mean reduction makes the weight resolution-dependent relative to the count term. s is [Self-reported] provisional, with the sweep (§13) not run. | Report effective weights; run the s-sweep; write it as a mean. |
| Count | \|C_pred − C_GT\| | λ_c · (1/B) Σ_b \|Σ D_b − N_b\| (L1 on crop counts) | λ_c = 0.1 | I, II (clean); III (clean + adv) | Valid. This is **GT supervision**, not "consistency". | Rename "count loss". |
| Density consistency | ‖D_c−D_n‖₁ + ‖D_c−D_a‖₁ | Stage II: λ_cons s² · MSE(**sg**(D_c), D_n). Stage III: λ_cons s² · MSE(sg(D_c), D_a). **L2, never joint.** | λ_cons = 0.5 → **effective 312.5** | II (D_n), III (D_a) | Valid and spatially aligned (photometric corruptions and L∞ perturbations do not move heads). Same resolution (/8). Stop-gradient on the clean branch prevents the clean prediction being pulled toward the corrupted one. Collapse is prevented by GT supervision of D_c. | Document L2 + stop-gradient. **Restore the joint term in Stage III.** |
| Feature consistency | 1 − cos(F_c, F_n) | λ_f · (1/B) Σ_b [1 − cos(vec(F3m_c,b), vec(F3m_n,b))] via `cosine_embedding_loss(y = 1)`. Cosine over the flattened C·H·W tensor. Gradients flow into **both** branches. | λ_f = 0.1 | II only | Valid. Scale-invariant. Flattening the whole tensor makes it a global similarity that tolerates local differences. | Document the tap (MSRM output) and the dimension. Ablate. Optionally add the adversarial term in III. |
| Adversarial supervision | (not drawn separately) | ½·[L_d(D_a) + L_c(D_a)] | ½ | III | Valid (TRADES-like mix of clean and adversarial terms) | Document in the diagram. |
| Total | λ_d L_d + λ_c L_c + λ_cons L_cons + λ_f L_f | Stage-specific (below) | — | — | — | Use the stage-wise equations below in the paper. |

**Implemented objective (exact, from code; no extra terms).** Notation:

- D = f_θ(x) ∈ ℝ^{B×1×h×w}, with h = H/8 and w = W/8
- s = 25
- ⟨·⟩ is the mean over all elements
- sg is stop-gradient
- F3m is the MSRM output

$$\mathcal L_{\text{sup}}(D)=\lambda_d s^2\langle (D-D^{GT})^2\rangle+\lambda_c\tfrac1B\textstyle\sum_b\big|\sum_{x,y}D_b-N_b\big|$$

$$\textbf{Stage I: }\ \mathcal L_I=\mathcal L_{\text{sup}}(D_c)$$

$$\textbf{Stage II: }\ \mathcal L_{II}=\mathcal L_{\text{sup}}(D_c)+\lambda_{cons}s^2\langle(\mathrm{sg}(D_c)-D_n)^2\rangle+\lambda_f\tfrac1B\textstyle\sum_b\big(1-\cos(\mathrm{vec}\,F3m_{c,b},\mathrm{vec}\,F3m_{n,b})\big)$$

where D_n = f_θ(T(x)). T samples a family from {gaussian_noise, impulse_noise, defocus_blur, brightness, jpeg} and a severity from {1..5} independently per image. D_n and F3m_n are computed in train mode with BN **batch** statistics and running statistics frozen.

$$\textbf{Stage III: }\ \mathcal L_{III}=\tfrac12\mathcal L_{\text{sup}}(D_c)+\tfrac12\Big[\mathcal L_{\text{sup}}(D_a)+\lambda_{cons}s^2\langle(\mathrm{sg}(D_c)-D_a)^2\rangle\Big]$$

$$x_a=\mathrm{PGD}^{7}_{\epsilon=4/255,\ \alpha=1/255}\big(x;\ \ell_k\big),\quad \ell_k=\begin{cases}|\sum D-\sum D^{GT}| & k\ \text{even}\\ \langle(D-D^{GT})^2\rangle & k\ \text{odd}\end{cases}$$

Here k is the batch index. The attack starts from a uniform random point, is computed in eval mode (BN running statistics) and is projected in pixel space ([0,1], ‖δ‖∞ ≤ ε). The training forward pass on x_a uses BN batch statistics with running statistics frozen.

The weights are λ_d = 1, λ_c = 0.1, λ_cons = 0.5, λ_f = 0.1 and s = 25, so the effective density weight is 625 and the effective consistency weight is 312.5.

---

## 7. Robust training framework audit

### 7.1 Stage I: clean training (cell 19 `train_stage1`)

[V-static]

| Item | Finding |
|---|---|
| Inputs | Clean images only: 256-px crops, 8 per image per epoch, batch size 8. Augmentation: random rescale 0.7–1.3, h-flip, greyscale p = 0.1, saturation ±0.2, hue ±0.03. |
| Losses | Density + count, as in §6. Correct. |
| Optimiser | AdamW, LR 1e-4, wd 1e-4. Linear warm-up 5 epochs, then cosine to 1e-6. 100 epochs. Gradient clipping 5.0. Non-finite steps skipped. |
| Head init | Bias = mean GT density per cell. A §12b test checks that the output is alive in train and eval mode. |
| Monitoring | Per-term gradient norms (first batch), count/density gradient ratio, train/eval positive-output fraction (HealthMonitor raises an error if the output is dead). |
| Selection | Best clean validation MAE (30 stratified images). Warns if it does not beat predict-the-mean. |
| Transfer | `stage1_best.pth` is loaded by Stage II. The parent SHA-256 is recorded and checked on resume. |
| Mixed precision | **Not used** (no autocast or GradScaler), so there is no AMP interaction with attacks. |
| Early stopping | None. Fixed epoch budget plus best-checkpoint selection. |
| Whether meaningful density maps are learnt | **Not evaluated.** No outputs exist. |

### 7.2 Stage II: environmental robustness (cells 16, 19)

Per-corruption audit [V-static]. All corruptions are applied in uint8 RGB space after de-normalisation, with **probability 1** for every image of the corrupted branch, and an independent uniform family and severity per image.

| Family | Implementation | Severities (1→5) | Plausibility | Role (heldout) |
|---|---|---|---|---|
| gaussian_noise | x + N(0, σ²) | σ = 0.04–0.18 | Standard (ImageNet-C-like) | train / seen |
| shot_noise | Poisson(x·p)/p | p = 60→3 | Standard | **unseen**, but same noise family as gaussian_noise |
| impulse_noise | per-pixel salt/pepper (all channels) | 3–27 % | Standard | train / seen |
| defocus_blur | disc kernel | r = 1–6 | Standard | train / seen |
| motion_blur | horizontal line kernel, fixed angle | L = 3–15 | Simplified (one direction) | unseen |
| gaussian_blur | Gaussian | σ = 0.6–3 | Standard | **unseen**, but close to defocus_blur |
| haze ("fog") | x(1−p) + p | p = 0.2–0.9 | **Not physical**: no depth or transmission map (the notebook says so, cell 15). This is an affine brightness/contrast map. | **unseen**, but an affine combination of brightness (seen) and contrast |
| brightness | x + p | +0.1–0.65 | Simple | train / seen |
| contrast | (x − mean)·p + mean | p = 0.75–0.15 | Standard | unseen |
| jpeg | OpenCV JPEG | q = 80→10 | Standard | train / seen |
| pixelate | INTER_AREA down, NEAREST up | 0.6–0.25 | Standard | unseen |
| low_light | Poisson(x^γ·peak)/peak | γ 1.5–3.5, peak 100→15 | Reasonable approximation | unseen |
| rain | random drops convolved with a rotated line kernel, alpha-blended | density 0.2–1 % | **Synthetic, not validated** (stated in cell 15) | unseen |

- **Ground-truth validity.** All 13 are photometric or local-filtering operations that preserve geometry and size, so the head positions and D_GT remain valid. Clean and corrupted pairs are the *same* crop (`corrupt_batch_random(imgs)` inside the batch loop), so consistency is spatially aligned.
- **Independence of test corruptions.** The protocol prevents literally identical families, but **three of eight "unseen" families are near-duplicates of seen ones**: shot ↔ gaussian noise, gaussian ↔ defocus blur, haze ≈ brightness ∘ contrast. Results should be reported in tiers (§14): *near-OOD* (shot_noise, gaussian_blur, haze, contrast) and *far-OOD* (motion_blur, pixelate, low_light, rain). Real weather should come from real data (e.g. the weather-labelled subset of JHU-CROWD++).
- **Consistency implementation.** Correct as described in §6.
- **Efficiency.** Each corrupted image does a GPU→CPU→uint8→GPU round trip in the main process (`denorm`/`renorm`). This is a throughput bottleneck and adds uint8 quantisation that the clean branch does not have (negligible effect, but noted).
- **BN handling [Inference, important].** `frozen_bn_stats` sets momentum to 0, so the corrupted forward pass is normalised with the **corrupted batch's own statistics**. A global photometric shift (brightness, haze, contrast, low-light) is therefore largely removed by the first BN layers *during training*. At inference the clean running statistics are used and nothing removes the shift. A demonstration with the notebook's model (random weights, synthetic inputs, [V-exec]) gave a relative change of MobileNetV2 stage-1 features under +0.35 brightness of **0.60 with batch statistics vs 2.19 with running statistics**. The network may therefore learn invariance to a version of the shift that it never sees at test time. This needs validation (experiment E-17). Possible remedies:
  - (a) forward clean and corrupted images **in one concatenated batch** (shared statistics, as in AugMix);
  - (b) run the perturbed passes with BN in eval mode;
  - (c) use auxiliary BNs, as in AdvProp (Xie et al., 2020).
- **Checkpoint selection.** S2_SELECT = mean(clean val MAE, seen-corruption val MAE). It uses one fixed random (type, severity) draw per validation image on 30 images, so selection is noisy.

### 7.3 Stage III: adversarial robustness (cells 17, 19)

| Item | Finding [V-static unless noted] |
|---|---|
| FGSM implemented | Yes (`fgsm_attack`). Used in evaluation only. |
| PGD implemented | Yes (`pgd_attack`). Random uniform start, sign steps, projection onto the L∞ ball and [0,1], multiple restarts (best per sample). A §12b test checks ‖δ‖∞ ≤ ε and the pixel range. |
| Budgets | Training: ε = 4/255, α = 1/255, 7 steps, 1 start. Selection: 7 steps × 1 restart. Evaluation "quick" (the **default**): ε = 4/255, 5 steps × 1 restart. "Paper": ε ∈ {1, 2, 4, 8}/255, 20 × 3 (comment suggests 50 × 5). |
| Normalisation | Correct. ε and α are divided by the per-channel std, and the bounds are (0−μ)/σ and (1−μ)/σ. |
| Objective | Training alternates count_abs and density_mse per batch ([Self-reported] R4-fix 3: count-PGD MAE rose from about 4,000 to 8,000 when trained only on density_mse). Evaluation uses count_abs, which is the right threat model for counting. |
| Gradient propagation | `torch.autograd.grad` on the input. The model is in eval mode during the attack, so the attack uses BN running statistics. |
| Mixed precision | Not used, so there is no AMP masking. |
| Dynamic generation | Yes, per batch, against the current weights. |
| Evaluation independence | Evaluation uses the test set, separate from validation selection. However, **the evaluation ε (quick preset) equals the training ε**, with weaker steps. |
| Gradient-masking diagnostics | Counts of zero input-gradient images and all-zero adversarial outputs (`eval_adversarial`). With a ReLU output, an all-dead map has zero gradient. These counts must be reported. |
| Missing checks | No gradient-free or transfer attack, no APGD/AutoAttack-style adaptive attack, no ε-sweep beyond 8/255, no attack on the density objective at evaluation time. Gradient masking cannot be excluded without these (Athalye et al., 2018; Croce & Hein, 2020). |
| BN mismatch | The attack is crafted against **eval-mode** BN, but the training loss on x_a passes through **train-mode** BN (perturbed batch statistics). The adversarial example is therefore not adversarial for the function being trained [Inference]. |
| Env. robustness in III | **Absent.** No corrupted images, so environmental robustness may be forgotten. The selection rule (lowest validation count-PGD MAE subject to clean validation MAE ≤ 1.1 × Stage II clean) ignores corruption performance. |
| Fallback | If no epoch is feasible, the best-clean epoch is used and flagged `clean_fallback`. This is good practice; report it if it occurs. |

### 7.4 Training-stage comparison

| Aspect | Proposed | Implemented | Justified? |
|---|---|---|---|
| Distinct stages | 3 | 3 (separate functions, folders, `DONE.json`) | Yes |
| Epochs | — | 100 / 100 / 50 | Plausible; untested |
| Weight transfer | implied | best checkpoint, SHA-256 verified | Yes |
| Optimiser state | — | Reset each stage (new AdamW) | Reasonable for a new objective |
| LR | — | 1e-4 (warm-up + cosine) / 5e-5 cosine / 5e-5 cosine | [Self-reported] LR_S3 raised from 2e-5. No evidence available. |
| Loss scheduling | additive per stage | per stage, with ½/½ clean/adv mix in III and no env/feature terms in III | **Partially**. Dropping env in III is unjustified by any available evidence. |
| Early stopping | — | None; best-validation selection + HealthMonitor abort | Acceptable |
| Checkpoint selection | — | I: clean val; II: clean + corrupt; III: constrained PGD | Good design; validation set is small (30) |

---

## 8. Dataset and evaluation integrity audit

| Item | Finding | Evidence | Risk |
|---|---|---|---|
| Dataset | ShanghaiTech Part A, expected 300 train / 182 test. Taken from env var, local folder, Drive zip or Kaggle mirror `tthien/shanghaitech` (a third-party mirror). | cell 9 | **Low–Med**: mirror identity not verified against the official release. `DATA_HASH` uses file names + sizes only, not content. |
| Annotations | `.mat` `image_info` or `annPoints`. Empty files raise an error. Points clipped into the image. | cell 9 `load_points` | Low |
| Split | 30 validation images drawn from train, stratified by count quintile (seeded, saved, hashed). 270 train. Test untouched for selection. | cell 9 | Validation of 30 images is small → noisy selection. No leakage found. |
| Density maps | Points binned to the /8 grid → Gaussian σ = 3 cells (**24 px fixed**) → renormalised so ΣD = N exactly. Crops on multiples of 8; only heads inside the crop are counted. Rescale augmentation scales points. | cell 10 | Count preserved [checked by §7b and §12b asserts]. A fixed 24-px σ is coarse for dense SHA-A (geometry-adaptive kernels are standard). This affects L_density, not count. |
| `CFG["GT_SIGMA"]` | **Bug B-02**: hashed into the Stage I tag, but the dataset uses the module-level `GT_SIGMA` default. Changing CFG changes the folder, not the data. | cells 10, 13 | Med (misleading sweeps) |
| Duplicates | Not checked (no image hashing) | — | Unknown |
| Evaluation protocol | Batch size 1, full resolution, per-image error e = ΣD − N | cell 14 `evaluate`; cell 29 `evaluate_full` | Correct |
| MAE | mean\|e\| over images | cells 14, 29 | Correct |
| RMSE | √mean(e²), **labelled RMSE** | cells 14, 29 | Correct. Literature "MSE" for SHA is this quantity: say so in the paper. |
| MSE | Not computed (correctly avoided) | — | — |
| Relative error | NAE = mean\|e\|/N (N > 0) | cell 29 | Correct |
| GAME(0–3) | Region-wise L1 on the /8 grid | cell 29 | Correct |
| Robustness metrics | Mean MAE per family (over severities), seen/unseen mean. **No relative degradation** (e.g. (MAE_c − MAE_clean)/MAE_clean) or mCE-style normalisation. | cell 29 | Add it |
| Image vs batch averaging | Image level throughout | — | Correct |
| Seeds | `SEEDS = [42]` by default. Statistical cells need ≥ 2–3 seeds. | cells 13, 36 | High for claims |
| Reference baselines | Predict-the-mean and all-zero test MAE are printed with every table | cells 11, 29, 38 | Good practice |
| Eval cache | **Bug B-01**: the cache key = checkpoint SHA + {data, max_images, types, eps, steps, restarts} but **not the corruption/attack code hash**. Editing `apply_corruption` or `pgd_attack` silently reuses stale results. | cell 29 `_phase_path` | **Med–High** |
| Test-set reuse | Results of every stage are evaluated on test. R4-fix decisions were [Self-reported] based on validation and attack MAE (cell 1 does not say which split the 4,000 → 8,000 count-PGD figure came from). | cells 1, 29 | Risk of adaptive overfitting across revisions; keep test untouched until the final run. |

**Practices that could inflate results:** none found that leak test data into training or selection. The potential inflations are:

- weak default attacks (quick preset) → optimistic adversarial MAE;
- "unseen" corruptions that are near-duplicates of seen ones → optimistic OOD claims;
- single seed → unquantified variance;
- stale eval cache (B-01).

---

## 9. Experimental results verification

The notebook contains **no stored outputs**: all 42 cells have `execution_count = null` and `outputs = []`. The only numbers in the notebook are [Self-reported] in Markdown: "validation MAE of about 220" (R4, cell 1) and "count-PGD MAE rose from ~4,000 to ~8,000" (R4, cell 1). Both refer to the *previous* R4 code, not R4-fix, and cannot be traced to any output or file. They are not tabulated below as results.

### Clean-image performance

| Model or configuration | Dataset | MAE | RMSE | Parameters | Evidence |
|---|---|---|---|---|---|
| RMSC-Net R4-fix (mnv2), Stage I/II/III | SHA-A test | Not evaluated | Not evaluated | 2,287,239 (measured) | Params [V-exec]; no outputs |
| RMSC-Net scratch (`full_scratch`) | SHA-A test | Not evaluated | Not evaluated | 1,152,743 (measured) | Params [V-exec] |

### Environmental robustness

| Corruption | Severity | Clean MAE | Corrupted MAE | Relative degradation | Evidence |
|---|---|---|---|---|---|
| All 13 families (5 seen, 8 unseen) | 1–5 | Not evaluated | Not evaluated | Not evaluated | No outputs |

### Adversarial robustness

| Attack | Perturbation budget | Clean MAE | Adversarial MAE | Relative degradation | Evidence |
|---|---|---|---|---|---|
| FGSM (count) | 4/255 (quick), 1–8/255 (paper) | Not evaluated | Not evaluated | Not evaluated | No outputs |
| PGD (count), 5×1 / 20×3 | as above | Not evaluated | Not evaluated | Not evaluated | No outputs |

### Ablation study

| Configuration | MSRM | DAA | Reliability gate | Adaptive fusion | Robust training | MAE | RMSE |
|---|---|---|---|---|---|---|---|
| full | ✓ | ✓ | SE (channel) | ✓ | I–III | Not evaluated | Not evaluated |
| no_msrm | ✗ | ✓ | SE | ✓ | configurable | Not evaluated | Not evaluated |
| no_daa | ✓ | ✗ | ✗ | ✓ | configurable | Not evaluated | Not evaluated |
| uniform_fusion | ✓ | ✓ | SE | ✗ | configurable | Not evaluated | Not evaluated |
| baseline | ✗ | ✗ | ✗ | ✗ | configurable | Not evaluated | Not evaluated |
| full_scratch | ✓ | ✓ | SE | ✓ | configurable | Not evaluated | Not evaluated |
| (gate only removed / DAA residual / loss ablations) | — | — | — | — | — | **Variant not defined** | — |

`RUN_RETRAINED_ABLATION = False` by default (cell 34). `RUN_LOSS_SWEEP = False` (cell 23).

### Computational efficiency (the only measured results)

See §5.2. These are measured here, on CPU, for MACs, parameters and CPU latency. GPU latency and memory were not measured.

---

## 10. Critical implementation issues (ranked)

| ID | Severity | Cell / object | Issue | Scientific implication | Corrective action |
|---|---|---|---|---|---|
| **C-01** | Critical | whole notebook | No executed outputs; no results for any stage, corruption, attack or ablation | No claim can be made | Run the essential experiments (§14); commit the executed notebook plus `results_all_stages.csv` |
| **C-02** | High | cell 6 `ReliabilityGate`, `DAA` | Gate is a channel-only SE block; no DAA residual; no degradation signal | "Degradation-aware" and "reliability gate" are unsupported; diagram ≠ code | Implement the spatial gate + residual as a variant; ablate; or rename to "CBAM-SE attention" |
| **C-03** | High | cell 19 `train_stage3` | Stage III trains on clean + adversarial only; selection ignores corruptions | Possible loss of Stage II robustness; the "full loss" of the diagram is never optimised | Add corrupted images and L_cons(D_n) (+ L_f) to Stage III; select on a combined criterion |
| **C-04** | High | cell 14 `frozen_bn_stats`; cells 17, 19 | Perturbed passes normalised by perturbed-batch statistics; attack crafted under eval-mode BN, trained under train-mode BN | Train/test mismatch; weaker effective adversarial training; global photometric shifts partly "normalised away" | Experiment E-17: joint batch vs eval-BN vs auxiliary BN |
| **C-05** | High | cell 29 presets | Default evaluation = 5-step, 1-restart PGD at the training ε | Optimistic adversarial MAE; gradient masking undetectable | Report only the "paper" preset with ≥ 50 × 5, ε-sweep, plus a transfer/black-box or APGD-style check |
| **C-06** | Medium | cells 15–16 | 3 of 8 "unseen" families are near-duplicates of seen families; fog and rain are non-physical | OOD robustness over-stated | Tiered reporting; real-weather evaluation |
| **C-07** | Medium | cell 41 | Paper notes quote 1,152,743 params and 2.08 GMAC (scratch) while the trained model is 2,287,239 / 2.51 GMAC | Wrong numbers in the manuscript | Regenerate notes from §5 of the executed notebook |
| **C-08** | Medium | cell 6 `MSRM` | Per-branch PW + projected residual (+330 K params vs diagram); side branch on F3 only | Efficiency and novelty narrative mismatch | Ablate MSRM-lite / identity residual; update diagram |
| B-01 | Medium | cell 29 `_phase_path` | Eval cache ignores code hashes | Stale results after code edits | Add `code_hash(["corruptions","attacks","model"])` to `spec` |
| B-02 | Medium | cells 10, 13 | `CFG["GT_SIGMA"]` unused by the dataset | Misleading σ experiments | Pass `sigma=CFG["GT_SIGMA"]` in `make_train_loader` and the val/test datasets |
| B-03 | Low | cell 5 `register_code` | Hash = source of `In[-1]`; outside IPython it falls back to the name only, so code changes go undetected | Provenance fails silently in non-Jupyter runs | Hash `inspect.getsource` of the defined objects, or the cell text explicitly |
| B-04 | Low | cell 9 `data_manifest` | Hash uses name + size, not content | Mirror differences undetected | Hash file bytes (once) |
| B-05 | Low | cell 16 | CPU round trip per image per batch | Slow Stage II | Torch-native GPU corruptions for training families |
| B-06 | Low | cell 10 / 13 | 256-px crops: F3 16×16, F4 8×8; d = 5 branch dominated by padding | Train/test context mismatch | Compare 256 vs 384/512 crops in the MSRM ablation |
| B-07 | Low | cell 7 `measure_latency` | `max_memory_allocated` never reset, so the peak is cumulative across configurations | Wrong per-resolution memory | Call `torch.cuda.reset_peak_memory_stats()` before each run |
| B-08 | Low | cell 6 default `RMSCNet()` | Default is the scratch encoder, but the trained model is mnv2; tests mix both | Confusing; easy to report the wrong model | Make `encoder` explicit everywhere |
| B-09 | Info | cell 40 | Uses `xai_model` from cell 32 | Fails if run out of order | Build the model locally in cell 40 |

**Out-of-order execution hazards [V-static].** Cell 38 needs `results`/`show` (cell 29). Cell 36 needs `per_image` (cell 29). Cell 40 needs `xai_model` (cell 32). After the §13 sweep, the user must re-run from §8, as instructed in cell 22. No duplicate or overridden class definitions were found. There is no unreachable code apart from SMOKE branches and optional sections.

---

## 11. Scientifically justified implementation improvements (retain)

| Improvement | Where | Why it is justified | Classification |
|---|---|---|---|
| ImageNet MobileNetV2 encoder | cell 6 | Standard for small datasets (SHA-A has 300 images); used by lightweight counters, e.g. MobileCount (Wang et al., 2020) | Retain and update diagram; ablate vs scratch |
| Standard-conv stem | cell 6 | A DW conv on RGB cannot mix channels | Retain and update diagram |
| /8 output without up-sampling | cell 6 | GT at the same grid gives exact count conservation and fewer MACs | Retain and update diagram |
| Density-head init at the mean density | cell 6 | Prevents a dead ReLU; starts at the predict-the-mean model | Retain |
| Frozen BN running statistics in perturbed passes | cell 14 | Prevents corrupting running statistics | Retain, subject to E-17 (C-04) |
| Held-out corruption protocol | cell 16 | Required for honest OOD claims | Retain; re-tier |
| Pixel-space ε with per-channel scaling, random start, restarts | cell 17 | Correct threat model | Retain |
| Mixed count/density attack objectives in training | cells 13, 19 | Matches the evaluation threat model | Retain subject to validation |
| Constrained Stage III selection | cell 19 | Avoids picking a degenerate robust model | Retain; extend with a corruption term |
| Stratified validation, provenance hashes, parent SHA, predict-the-mean baselines, Holm-corrected paired statistics, retrained-ablation runner | cells 9, 13, 19, 36 | Reproducibility and statistical rigour | Retain |

The reasons for these changes come from the notebook's own R4-fix and audit tables (cells 0–1). The earlier notebook versions and logs (R3 PDF, `audit/RMSC_Net_R3_Prioritized_Corrections.md`) were **not provided**. The stated reasons are therefore recorded as [Self-reported] and **cannot be independently established**.

---

## 12. Research novelty assessment

| Candidate contribution | In design | In R4-fix | Differs from prior work? | Formulation defensible? | Isolated experimentally? | Novelty supported now? | Needed |
|---|---|---|---|---|---|---|---|
| Multi-scale robustness module (parallel dilated DW) | ✓ | ✓ (modified) | Weakly: parallel dilated convs = ASPP (Chen et al., 2018); dilation for crowds = CSRNet (Li et al., 2018); multi-column scale = MCNN (Zhang et al., 2016). DW dilated branches are an efficiency variant. | Yes, with corrected RFs | No | **No** | Retrained ablation vs ASPP-lite and no-MSRM at matched params |
| Lightweight dilated DW convs | ✓ | ✓ | Incremental (DW separable: Xception/MobileNet lineage) | Yes | No | No | Params/FLOPs/latency vs lightweight counters |
| Degradation-aware recalibration (DAA) | ✓ | CBAM + SE | **Not as implemented**: CBAM (Woo et al., 2018) + SE (Hu et al., 2020) | Name not defensible | No | **No** | Spatial gate + degradation supervision, CBAM/SE baselines, attention-shift analysis (cell 32) |
| Reliability-guided modulation | ✓ (spatial) | ✗ (channel SE) | Could be novel *if* R is spatial, supervised or evaluated as a degradation estimator | Diagram formula inconsistent (§2.3) | No | **No** | E-05/E-06/E-07, gate-vs-corruption correlation |
| Adaptive multi-scale fusion | ✓ | ✓ (per-sample softmax) | Common (scale-weighted fusion is widespread) | Yes | No | No | Ablation vs uniform (variant exists) |
| Joint density + feature consistency | ✓ | Partial (never joint; feature only in II) | Consistency regularisation exists (AugMix JSD; TRADES for adversarial). Application to density maps is application-specific. | Yes | No | No | Loss ablations E-11/E-12 |
| Progressive env → adv curriculum | ✓ | ✓ (III drops env) | Application-specific. Adversarial attacks on counters exist (Wu et al., 2021; Liu et al., 2022). | Yes | Stage-wise evaluation exists in code, not run | No | E-08/E-09/E-10 + joint vs staged |
| Unified integration | ✓ | ✓ | Combination of known parts | — | — | **Application/empirical novelty at most** | Full matrix + baselines |

**Verdict.** The defensible contribution is **empirical and methodological**: a rigorously evaluated lightweight counter with a held-out corruption protocol, strong counting-specific attacks, and stage-wise robustness accounting. That could be valuable. **Architectural novelty is not currently established**: MSRM ≈ depthwise ASPP, DAA ≈ CBAM + SE. It would require the restored spatial reliability gate *and* evidence that it responds specifically to degradation.

**Comparators that must be cited and, ideally, run:** SE, CBAM, ASPP/DeepLab, MCNN, CSRNet, MobileNetV2-based counters (MobileCount), consistency regularisation (AugMix, TRADES), adversarial training (Madry et al.), attack-evaluation guidance (Athalye et al.; Croce & Hein), adversarial attacks on crowd counting (Wu et al., 2021; Liu et al., 2022), and real adverse-weather crowd data (JHU-CROWD++).

---

## 13. Research objective traceability matrix

| Research objective | Proposed mechanism | Implemented mechanism | Supporting experiment (in notebook) | Evidence status | Research gap |
|---|---|---|---|---|---|
| Accurate crowd counting | Encoder + MSRM + DAA + fusion + decoder | MobileNetV2 + side-branch MSRM/DAA + softmax fusion + /8 decoder | §16 clean evaluation (not run) | **Implemented but not validated** | No MAE/RMSE on SHA-A test |
| Robustness to crowd scale | MSRM d = 1, 2, 3, 5; multi-level fusion | MSRM on F3 only; 4-level fusion | Ablations defined, not run | **Implemented but not validated** | No per-density-bin analysis; no MSRM ablation |
| Robustness to environmental degradation | Stage II corruptions + DAA + L_cons/L_feat | Stage II (5 families) + consistency + feature loss; DAA without a degradation signal | §16 seen/unseen corruption (not run) | **Implemented but not validated** | Overlapping "unseen" families; no real weather; Stage III drops env |
| Robustness to adversarial perturbations | Stage III FGSM/PGD + L_cons(D_a) | PGD-7 training, count/density objectives; FGSM/PGD eval | §16 attack (not run) | **Implemented but not validated** | Weak default eval; no adaptive/black-box attack |
| Lightweight architecture | DS convs, DW dilated branches | 2.29 M params, 2.51 GMAC @ 512² | §5 (measured here) | **Partially demonstrated** (params and MACs only) | No GPU latency/memory; no comparison table at a fixed input size |
| Reliable density estimation | Reliability gate | SE channel gate | §18 attention shift (not run) | **Insufficient evidence** | Gate is not spatial; no reliability metric (GAME, calibration) |
| Generalisation | (implicit) | None beyond SHA-A | — | **Not implemented** | No cross-dataset evaluation (SHA-B, UCF-QNRF, JHU-CROWD++) |
| Computational efficiency | Lightweight design | MACs/latency protocol | §5 (CPU measured here; GPU not run) | **Partially demonstrated** | T4 latency (fp32/fp16), peak memory (fix B-07) |

---

## 14. Missing experiments and ablation plan

Cost estimates use the notebook's own estimates as stated, [Self-reported]: Stage I "roughly 4× R3's 12 minutes" (with 4 crops; R4-fix uses 8, so about 1.5 h); Stages II and III about 35–40 min each on a T4; evaluation about 1 min clean, about 15 min corruptions, about 6 s × steps × restarts per ε for attacks. GPU-h = T4 hours per seed. The default is 3 seeds per configuration.

| Experiment ID | Research hypothesis | Configuration | Controlled variables | Evaluation metrics | Priority | Estimated cost |
|---|---|---|---|---|---|---|
| E-00 | DEN_LOSS_SCALE s is not arbitrary | §13 sweep s ∈ {1, 10, 25, 50, 100, 200}, Stage I, 40 epochs | all else CFG | val MAE, grad ratio | **Essential** | ~1.5–3 h (notebook) |
| E-01 | Full model beats predict-the-mean and the baseline | `full` vs `baseline`, Stage I | encoder, data, seeds | test MAE/RMSE/NAE/GAME | **Essential** | 2 × 3 × ~1.5 h |
| E-02 | MSRM contributes | `no_msrm` vs `full`, Stages I–III | same | clean + seen/unseen + PGD | **Essential** | 3 × ~2.8 h |
| E-03 | DAA contributes | `no_daa` vs `full` | same | same | **Essential** | 3 × ~2.8 h |
| E-04 | DAA ≠ generic attention | DAA vs CBAM-only vs SE-only (parameter-matched) | same | same + attention shift | **Essential** | 3 × 3 × ~2.8 h |
| E-05 | The reliability gate matters | DAA without gate vs SE gate vs **spatial gate** (new variant) | same | same | **Essential** | 3 × 3 × ~2.8 h |
| E-06 | Residual helps / bypass hurts | DAA with/without residual; F+R⊙F_s vs R⊙(F+F_s) | same | same + feature-norm stats | Recommended | 3 × 3 × ~2.8 h |
| E-07 | The gate detects degradation | Correlation of mean R with corruption severity per family; AUROC clean vs corrupted from R; with and without auxiliary gate supervision | trained models | AUROC, Spearman ρ | **Essential** (if the name is kept) | < 1 h eval |
| E-08 | Stage II helps env robustness | Stage I vs II checkpoints (already evaluated by §16) | same run | seen/near-/far-OOD MAE, relative degradation | **Essential** | in pipeline |
| E-09 | Stage III helps adversarial robustness without destroying env robustness | Stage II vs III | same | PGD MAE, clean MAE, env MAE | **Essential** | in pipeline |
| E-10 | Joint III (clean + env + adv) beats current III | new Stage III variant | same | all | **Essential** | 3 × ~1 h |
| E-11 | Density consistency helps | λ_cons = 0 vs 0.5 (II and III) | same | env and adv MAE | Recommended | 3 × 2 × ~1.3 h |
| E-12 | Feature consistency helps | λ_f = 0 vs 0.1 | same | env MAE | Recommended | 3 × ~0.7 h |
| E-13 | Adaptive fusion helps | `uniform_fusion` vs `full` | same | clean + robust | Recommended | 3 × ~2.8 h |
| E-14 | Dilation choice | (1, 2, 3, 5) vs (1, 2, 4, 8) vs (1, 1, 1, 1) vs cascade | same | clean, per-density-bin MAE | Optional | 3 × 3 × ~1.5 h (Stage I) |
| E-15 | Per-family and severity curves | all 13 families × 5 severities, tiered seen / near-OOD / far-OOD | final models | MAE, relative degradation, mCE-style ratio vs baseline | **Essential** | ~15 min per checkpoint |
| E-16 | Adversarial robustness is real (not masking) | FGSM, PGD-50 × 5, ε ∈ {1, 2, 4, 8}/255, count and density objectives, transfer from the `baseline` model, APGD-style step schedule; report dead/zero-grad counts | final models | adversarial MAE, gap to clean | **Essential** | ~6 s × 250 × 4 ε ≈ 1.7 h per checkpoint |
| E-17 | BN treatment matters (C-04) | batch-stat perturbed pass (current) vs concatenated clean + perturbed batch vs eval-mode BN vs auxiliary BN | same | env, adv, clean MAE | **Essential** | 4 × 3 × ~1.3 h |
| E-18 | Real adverse weather | evaluate on the JHU-CROWD++ weather-labelled test images | final models | MAE per weather class | **Essential** (Q2+) | dataset download + eval |
| E-19 | Cross-dataset generalisation | train SHA-A → test SHA-B, UCF-QNRF/JHU | final | MAE/RMSE | Recommended | eval only |
| E-20 | Pretraining contribution | `full_scratch` vs `full` | same | all | Recommended | 3 × ~2.8 h |
| E-21 | Efficiency | params, MACs at 1024×768, T4 fp32/fp16 latency, peak memory (B-07 fixed) | — | ms, MB | **Essential** | < 0.5 h |
| E-22 | GT kernel | σ ∈ {1, 1.5, 3} cells (after fixing B-02) | Stage I | MAE, GAME | Optional | 3 × 3 × ~1.5 h |
| E-23 | Crop size vs MSRM | 256 vs 384/512 crops, with/without MSRM | Stage I | MAE | Optional | 4 × 3 × ~1.5 h |
| E-24 | Comparison with published methods | same protocol for at least one lightweight and one VGG-based method (or cite with the protocol stated) | — | MAE/RMSE/params/FLOPs | **Essential** | depends |

No numerical improvements are predicted for any experiment.

---

## 15. Recommended final architecture (Option C, hybrid)

### 15.1 Options compared

| Criterion | A: restore diagrams, fix notebook | B: keep notebook, redraw diagrams | **C: hybrid** |
|---|---|---|---|
| Scientific validity | Re-introduces diagram errors (stem, RF, residual semantics) unless corrected | Valid but drops claimed mechanisms (spatial gate, joint consistency) | Corrects both |
| Research objectives | Preserved in name | Weakened (degradation-awareness, joint robustness) | Preserved, made testable |
| Novelty | Same as C, minus engineering | Lowest (CBAM + SE + ASPP-like) | Highest available, if E-05/E-07 succeed |
| Implementation correctness | Discards tested engineering (pretrained encoder, head init) | High | High (retains R4-fix) |
| Computational feasibility | Similar | Best | +≈30–70 K params for the spatial gate (estimate) |
| Experimental evidence | None | None | None yet; the plan in §14 is designed to supply it |
| Publication readiness | Low | Medium (honest but incremental) | Medium–High after §14 |

**Recommendation: Option C.**

- **Keep** the R4-fix network, data, protocol and evaluation engineering.
- **Revise all four diagrams** to match it (§17).
- **Add as switchable variants**, not silent replacements: the spatial reliability gate with explicit residual semantics, joint Stage III, and a principled BN treatment.
- Keep whichever variants the retrained ablations support. Rename anything the experiments do not support.

### 15.2 Reconciled specification

Status labels: **[impl]** already implemented in R4-fix; **[prop]** proposed modification (a variant flag).

| Stage | Specification | Output (512² input) | Status |
|---|---|---|---|
| Encoder | ImageNet MobileNetV2 features[0:17]. 1×1 + BN + ReLU projections to 64/128/256/256 | F1 64×128², F2 128×64², F3 256×32², F4 256×16² | [impl] |
| MSRM (on F3) | B_i = PW(DW_{d_i}(F3)), d ∈ {1, 2, 3, 5}; F3m = ReLU(BN(W[B₁;…;B₄])) + P·F3 | 256×32² | [impl] (variant **[prop]**: MSRM-lite, no per-branch PW, identity residual P = I) |
| DAA (on F3m) | F_c = σ(MLP(GAP F) + MLP(GMP F)) ⊙ F; F_s = σ(Conv7×7[mean_c; max_c](F_c)) ⊙ F_c | 256×32² | [impl] |
| Reliability gate | Current: R = σ(FC(ReLU(FC(GAP F_s)))) ∈ [0,1]^{C×1×1}, F_out = R⊙F_s | 256×32² | [impl] |
| | Proposed: R = σ(PW(ReLU(BN(DW3×3(F_s))))) ∈ [0,1]^{C×H×W}; F_out = F + γ·(R⊙F_s) with γ = 0 at init (gated residual, "recalibration" semantics) **or** F_out = R⊙(F + F_s) ("suppression" semantics). Optional auxiliary loss L_rel = BCE(⟨R⟩, y), y = 1 clean / 0 corrupted, available for free in Stages II–III. | 256×32² | **[prop]** |
| Fusion | F̂_i = Resize_{H/8}(W_i F_i) (F1 resized first); α = softmax(W_α·GAP[F̂₁;…;F̂₄]) ∈ Δ³ per sample; F_fus = Σ α_i F̂_i using [F1, F2, F_out, F4] | 256×64² | [impl] |
| Decoder | 3 × DSConv (256→128→64→32) → Conv1×1 (bias init = mean cell density) → ReLU | 1×64² (H/8) | [impl] |
| Count | Ĉ = Σ_{x,y} D(x,y); D_GT on the same /8 grid with ΣD_GT = N | scalar | [impl] |

### 15.3 Training strategy

- **Stage I** [impl]: L_I as in §6.
- **Stage II** [impl, + BN variant **[prop]**]: L_II as in §6. Corrupted pass per E-17 outcome. The default candidate is to concatenate clean and corrupted images in one batch.
- **Stage III** **[prop]**:

$$\mathcal L_{III}^{*}=\tfrac13\big[\mathcal L_{\text{sup}}(D_c)+\mathcal L_{\text{sup}}(D_n)+\mathcal L_{\text{sup}}(D_a)\big]+\lambda_{cons}s^2\big[\langle(\mathrm{sg}D_c-D_n)^2\rangle+\langle(\mathrm{sg}D_c-D_a)^2\rangle\big]+\lambda_f\big[(1-\cos(F_c,F_n))+(1-\cos(F_c,F_a))\big]\ (+\lambda_r\mathcal L_{rel})$$

  The equal ⅓ weights are a starting point, not a result. Stage III selection should minimise validation count-PGD MAE subject to clean MAE ≤ (1+τ)·ref **and** seen-corruption MAE ≤ (1+τ)·Stage II reference.

  Whether L_sup(D_n) should be included (GT supervision on corrupted images) is itself a choice to ablate. The current Stage II supervises only the clean branch.

---

## 16. Corrected mathematical formulations

**Existing implementation (exact):** see the stage-wise equations in §6. Module equations [impl]:

$$\textbf{MSRM: }F3m=\mathrm{ReLU}\Big(\mathrm{BN}\big(W_f\,[\,\phi_1(F3);\phi_2(F3);\phi_3(F3);\phi_5(F3)\,]\big)\Big)+W_rF3,\quad \phi_d=\mathrm{ReLU}\circ\mathrm{BN}\circ\mathrm{PW}\circ\mathrm{ReLU}\circ\mathrm{BN}\circ\mathrm{DW}^{3\times3}_{d}$$

The per-branch receptive field is 2d + 1 ∈ {3, 5, 7, 11} cells at stride 16.

$$\textbf{DAA: }A_c=\sigma\big(M(\mathrm{GAP}F)+M(\mathrm{GMP}F)\big),\ F_c=A_c\odot F;\quad A_s=\sigma\big(k_{7\times7}*[\overline{F_c}^{\,C};\max\nolimits_C F_c]\big),\ F_s=A_s\odot F_c$$

$$R=\sigma\big(W_2\,\mathrm{ReLU}(W_1\mathrm{GAP}(F_s)+b_1)+b_2\big)\in[0,1]^{C\times1\times1},\qquad F_{out}=R\odot F_s\quad(\text{no residual})$$

$$\textbf{Fusion: }\hat F_i=\mathcal R_{H/8}(W_iF_i),\quad \boldsymbol\alpha=\mathrm{softmax}\big(W_\alpha\,\mathrm{GAP}[\hat F_1;\dots;\hat F_4]+b_\alpha\big),\quad F_{fus}=\textstyle\sum_i\alpha_i\hat F_i$$

$$\textbf{Decoder/count: }D=\mathrm{ReLU}(\mathrm{Dec}(F_{fus}))\in\mathbb R_{\ge0}^{H/8\times W/8},\qquad \hat C=\textstyle\sum_{x,y}D(x,y)$$

**Proposed (future) formulations** are those in §15.2–15.3, marked [prop]. They must not be presented in the manuscript as the evaluated model unless they are implemented and evaluated.

---

## 17. Required modifications to the architectural diagrams

**Figure 1 (architecture)**

- Replace the "Robust Feature Stem" and DS-Conv encoder with "ImageNet MobileNetV2 (features 0–16) + 1×1 projections". Strides /4, /8, /16, /32. Channels 64/128/256/**256**.
- Draw MSRM → DAA as a **side branch on F3 only**. F4 is computed from raw F3.
- Fusion inputs are [F1, F2, DAA(MSRM(F3)), F4], resampled to H/8. Weights are a per-image softmax over 4 scalars.
- Decoder: remove "Bilinear Upsample ×2". Show 3 × DSConv (256→128→64→32) → 1×1 → ReLU. Output 1 × H/8 × W/8.

**Figure 2 (MSRM)**

- RF labels: 3×3, 5×5, 7×7, 11×11 (per branch, in F3 cells; ×16 px).
- Fix or justify the inverted head-size annotations.
- Show branch = DW + BN + ReLU + PW + BN + ReLU.
- Residual = 1×1 projection (or change the code to identity after E-ablation).

**Figure 3 (DAA)**

- Draw the three blocks **sequentially**. Channel attention uses GAP **and** GMP. No BN in spatial attention.
- Reliability gate: either (current) "SE gate, R ∈ [0,1]^{C×1×1}, no residual", or (after adoption) the spatial gate with the chosen residual semantics.
- Remove "Corruption Detector" and the R ≈ 1.0 / 0.3 insets unless E-07 supports them.

**Figure 4 (training)**

- Stage II: L_density + L_count on clean + λ_cons·s²·MSE(sg D_c, D_n) + λ_f(1 − cos) on MSRM features. Corruptions = {Gaussian noise, impulse noise, defocus blur, brightness, JPEG}. Fog/haze, rain and low-light are marked **held out for evaluation**.
- Stage III: as implemented (clean + adversarial, ½/½, consistency on D_a) or as revised.
- Rename the count loss. Consistency is MSE with stop-gradient. Give the PGD parameters.
- Remove D_a from Stage II.

---

## 18. Cell-wise notebook correction plan

These are proposals; the audited notebook was not modified. Apply them in a new revision (e.g. R5) after this audit is accepted.

| Cell (§) | Change | Priority |
|---|---|---|
| 0–1 (md) | Add a "results status" line pointing to the executed outputs and CSV; remove claims not yet evidenced | Medium |
| 5 (§3) | `register_code`: hash `inspect.getsource` of the defined classes and functions (B-03) | Low |
| 6 (§4) | Add variants: `gate="se"\|"spatial"\|"none"`, `daa_residual="none"\|"gated"\|"suppress"`, `msrm_lite=True`, `msrm_identity_res=True`, `cbam_only`, `se_only`. Make `encoder` explicit in every `RMSCNet(...)` call (B-08). | **High** |
| 7 (§5) | `torch.cuda.reset_peak_memory_stats()` per configuration (B-07); add MACs at 1024×768; print the per-module breakdown (as in §5.2) | Medium |
| 9 (§6) | Content hash of files (B-04); optional duplicate-image check | Low |
| 10 (§7) | Pass `sigma=CFG["GT_SIGMA"]` (B-02) | Medium |
| 13 (§8) | New keys: `S3_INCLUDE_CORRUPT`, `BN_PERTURB_MODE ∈ {"batch","joint","eval","aux"}`, `LAM_REL`; `SEEDS=[42,43,44]` | **High** |
| 14 (§9) | `RMSCNetLoss.terms`: accept lists of perturbed predictions and features (joint D_n, D_a); optional `L_rel` | **High** |
| 16 (§10) | Add `TIERS = {"seen", "near_ood", "far_ood"}`; optional GPU-native training corruptions (B-05) | Medium |
| 19 (§12) | Stage II/III: implement `BN_PERTURB_MODE`; Stage III: add corrupted branch + feature terms + corruption constraint in selection (C-03, C-04) | **High** |
| 21 (§12b) | Tests: spatial gate shape (B,C,H,W); residual variants; joint-loss term presence; eval-cache key changes when code changes | Medium |
| 29 (§16) | Include code hashes in `_phase_path` (B-01); default `EVAL_PRESET="paper"` for reported numbers, 50 × 5 steps; add density-objective and transfer attacks; add relative-degradation columns and tiered means | **High** |
| 32 (§18) | Add gate-vs-severity Spearman and clean/corrupt AUROC (E-07); compare against CBAM/SE variants | **High** (for the DAA claim) |
| 34 (§19) | Extend `ABLATION_TO_RUN` with the new variants; enable `ABLATION_STAGES=(1,2,3)` for the final matrix | **High** |
| 40 (§24) | Build its own model rather than reuse `xai_model` (B-09) | Low |
| 41 (md) | Regenerate the paper notes from measured values: 2,287,239 params; 2.51 GMAC @ 512²; 7.53 GMAC @ 768×1024 (C-07) | Medium |

---

## 19. Publication readiness assessment

| Criterion | Status |
|---|---|
| Results exist | **No** |
| Multi-seed statistics | Infrastructure yes; data no |
| Retrained ablations | Infrastructure yes (partial variant set); data no |
| Strong adversarial evaluation | Infrastructure yes ("paper" preset); default is weak |
| Real-world degradation | No |
| Cross-dataset | No |
| Architectural novelty | Not established (CBAM + SE + ASPP-like components) |
| Diagrams match code | No (§17) |
| Reproducibility engineering | Strong |

**Current suitability:** none (no results). **Conditional suitability:**

- **IEEE conference:** E-00–E-03, E-08/E-09, E-15, E-16 (paper preset), E-21, with 3 seeds, competitive clean MAE on SHA-A and a corrected diagram.
- **Q2 journal:** in addition E-04, E-05, E-10, E-11/E-12, E-17, E-18, E-19 and published-method comparisons (E-24).
- **Q1 journal:** in addition evidence that the reliability gate is degradation-specific (E-07 positive against CBAM/SE baselines), consistent gains across ≥ 2 datasets, and adaptive-attack evidence free of gradient masking.

---

## 20. Final scientific verdict

1. **Does R4 implement the originally proposed RMSC-Net?** *Partially.* The overall pipeline exists (multi-level encoder → dilated multi-scale module → attention → adaptive fusion → density decoder → three-stage robust training). The encoder, stem, decoder, reliability gate, DAA residual, level placement of MSRM/DAA, and Stage III objective all differ from the diagrams.
2. **Retained:** four-level features; parallel dilated depthwise branches d = 1/2/3/5 with 1×1 fusion and a residual; channel + spatial attention (CBAM-style); a sigmoid gate; adaptive weighted fusion; count by integration; density + count losses; density consistency (corrupted in II, adversarial in III); feature cosine consistency (II); three-stage curriculum; FGSM/PGD.
3. **Modified or omitted:**
   - Modified: encoder (MobileNetV2, 256-ch F4); stem; decoder (no upsampling, /8); MSRM (per-branch PW, projected residual, F3 only); reliability gate (spatial → channel SE); consistency (L1 joint → L2 per stage, stop-gradient); corruption training set (fog, rain, low-light held out).
   - Omitted: DAA residual; environmental data in Stage III; adversarial feature term.
4. **Genuine improvements:** pretrained standard-conv encoder; /8 output with exact count conservation; head initialisation; frozen BN running statistics; held-out corruption protocol; pixel-space attacks with restarts and masking diagnostics; constrained Stage III selection; provenance and statistics infrastructure.
5. **Deviations that compromise the objectives:** channel-only gate without degradation signal or residual (degradation-awareness); Stage III without corruptions (joint robustness); BN batch-statistics handling of perturbed passes (validity of both robustness stages, pending E-17); weak default attack evaluation.
6. **Is MSRM correct?** *Computationally yes*: shapes, padding and residual are verified. *Mathematically, the diagram is wrong*: the RFs are 3/5/7/11, not 3/7/13/23, and the head-size annotations are inverted. It is not especially light (604 K params, 26 % of the model), and its contribution is unmeasured.
7. **Does DAA provide degradation-aware modulation?** **No evidence.** As implemented it is CBAM followed by SE, with no degradation input or supervision. The §18 analysis that could test this has not been run and has no baseline comparison.
8. **Is the reliability gate justified?** **Not currently.** The implemented gate duplicates channel attention. The designed gate is spatial, but its residual formula cannot suppress features. A spatial gate with corrected semantics and E-05/E-07 evidence would be needed.
9. **Environmental framework:** *correctly implemented* as a held-out, per-image randomised, consistency-regularised stage. *Not validated.* The "unseen" set overlaps the seen set, fog and rain are non-physical, and Stage III may undo it.
10. **Adversarial framework:** *correctly implemented* (pixel-space L∞ PGD with random start, projection, restarts, mixed objectives, masking diagnostics). *Not validated.* The default evaluation is weak, and there is a BN mismatch between attack generation and training.
11. **Are existing results sufficient for novelty?** **No.** There are no results.
12. **Notebook, diagrams, or both?** **Both.** Revise all four diagrams to the implemented network now (§17). Correct the notebook (B-01, B-02, B-07, C-07) and add the variants needed to test the restored mechanisms (§18).
13. **Mandatory experiments before manuscript preparation:** E-00, E-01, E-02, E-03, E-04, E-05, E-07, E-08, E-09, E-10, E-15, E-16, E-17, E-21, E-24, each with ≥ 3 seeds; E-18 for any "weather" claim.
14. **Venue suitability on current evidence:** *none.* After the mandatory set with competitive results, an IEEE conference is realistic; a Q2 journal needs the extended set (§19); a Q1 claim depends on positive degradation-specificity evidence that does not yet exist.

### Prioritised action plan

**Critical corrections**

1. Run §16 for Stages I–III with "paper" attack settings on 3 seeds, and commit the executed notebook and CSVs.
2. Fix the eval-cache key (B-01) **before** any evaluation run.
3. Add a corrupted branch to Stage III (C-03), behind a flag, so both versions can be compared.
4. Run E-17 to decide the BN treatment (C-04).

**Scientific validation requirements**

- The loss-scale sweep (E-00).
- Retrained ablations of MSRM, DAA, gate and fusion vs CBAM/SE (E-02–E-05, E-13).
- Gate degradation-specificity (E-07).
- Tiered corruption reporting (E-15).
- Strong and transfer attacks (E-16).
- Real-weather evaluation (E-18).
- Cross-dataset evaluation (E-19).

**Architectural documentation updates**

- Redraw figures 1–4 (§17).
- Correct the MSRM RF labels and scale annotations.
- Remove "corruption detector" wording unless E-07 supports it.
- Rename "Robust" stem/fusion unless supported.
- Regenerate the paper notes and the repository comparison table from measured numbers (C-07).

**Computational optimisations**

- GPU-native corruptions (B-05).
- Optional MSRM-lite (−330 K params, to ablate).
- T4 fp32/fp16 latency and peak memory with the B-07 fix.
- Report FLOPs at 1024×768 alongside the comparison table.

**Publication preparation**

- Frame the contribution primarily as empirical and methodological unless E-05/E-07 are positive.
- Cite SE/CBAM/ASPP/CSRNet/MCNN/MobileCount/AugMix/TRADES/PGD/AutoAttack and crowd-counting attack papers.
- Report MAE and RMSE (noting the literature's "MSE" label), predict-the-mean references, seeds, attack settings, seen/unseen status and checkpoint hashes for every number.

---

## Appendix A: Mermaid diagrams

### A.1 Original proposed architecture (as drawn; ambiguities marked "?")

```mermaid
flowchart LR
  I["Input 3×H×W"] --> S["Robust Stem<br/>DW3×3+BN+ReLU → PW1×1+BN+ReLU<br/>C×H/2×W/2"]
  S --> E1["F1 DS-Conv 64ch s1"] --> E2["F2 DS-Conv 128ch s2"] --> E3["F3 DS-Conv 256ch s2"] --> E4["F4 DS-Conv 512ch s2"]
  E1 & E2 & E3 & E4 -->|"? which level(s)"| M["MSRM<br/>DW d=1,2,3,5 ∥ → concat → 1×1+BN+ReLU → +F"]
  M --> D["DAA<br/>CA → SA → Reliability gate R∈[0,1]^{C×H×W}<br/>F_out = F_s⊙R + F"]
  D -->|"F1..F4 ?"| FU["Robust Fusion<br/>1×1+Resize, Σ α_i F̂_i (α unspecified)"]
  E2 & E3 & E4 -.->|"skip ?"| FU
  FU --> DEC["Decoder<br/>Bilinear ×2 → DW3×3+BN+ReLU → PW1×1 → 1×1"] --> O["D(x,y), C=ΣD"]
```

### A.2 Actual implemented architecture (R4-fix, trained model)

```mermaid
flowchart LR
  I["Input 3×H×W<br/>(ImageNet-normalised)"] --> B0["MobileNetV2 f[0:4]<br/>24ch /4"]
  B0 --> P1["proj 1×1+BN+ReLU<br/>F1 64ch /4"]
  B0 --> B1["f[4:7] 32ch /8"] --> P2["proj → F2 128ch /8"]
  B1 --> B2["f[7:14] 96ch /16"] --> P3["proj → F3 256ch /16"]
  B2 --> B3["f[14:17] 160ch /32<br/>(from RAW F3)"] --> P4["proj → F4 256ch /32"]
  P3 --> MS["MSRM: 4×(DW_d+BN+ReLU+PW+BN+ReLU), d=1,2,3,5<br/>concat → 1×1+BN+ReLU, + 1×1 proj residual"]
  MS --> DA["DAA: CBAM CA(avg+max) → SA 7×7 → SE gate R∈[0,1]^{C×1×1}<br/>F_out = R⊙F_s (no residual)"]
  P1 & P2 & DA & P4 --> FU["Fusion @ H/8: 1×1 align + bilinear<br/>α = softmax(Linear(GAP concat)) per image"]
  FU --> DEC["Decoder: 3×DSConv 256→128→64→32 → 1×1 → ReLU<br/>(no up-sampling)"] --> O["D: 1×H/8×W/8, Ĉ = ΣD"]
```

### A.3 Recommended reconciled architecture (Option C)

```mermaid
flowchart LR
  I["Input"] --> ENC["MobileNetV2 + 1×1 projections [impl]<br/>F1 /4, F2 /8, F3 /16, F4 /32"]
  ENC -->|F3| MS["MSRM [impl]<br/>variant: MSRM-lite + identity residual [prop]"]
  MS --> CA["Channel attn (avg+max) [impl]"] --> SA["Spatial attn 7×7 [impl]"]
  SA --> RG["Reliability gate [prop]<br/>R = σ(PW(ReLU(BN(DW3×3 F_s)))) ∈[0,1]^{C×H×W}<br/>+ optional L_rel (clean vs corrupted)"]
  RG --> RES["Residual [prop]<br/>F + γ·R⊙F_s (γ₀=0)  or  R⊙(F+F_s)"]
  ENC -->|F1,F2,F4| FU["Adaptive fusion @ /8 [impl]"]
  RES --> FU --> DEC["Decoder /8 + ReLU [impl]"] --> O["D, Ĉ=ΣD"]
```

### A.4 Training framework: original vs implemented

```mermaid
flowchart TB
  subgraph ORIGINAL["Original (figure 4)"]
    O1["Stage I: clean<br/>L_density + L_count"] --> O2["Stage II: + corrupted (noise, blur, fog, rain, low-light, JPEG)<br/>+ L_consistency (‖Dc−Dn‖₁+‖Dc−Da‖₁ ?) + L_feature"]
    O2 --> O3["Stage III: + FGSM/PGD<br/>full loss (joint)"]
  end
  subgraph IMPL["Implemented (R4-fix)"]
    R1["Stage I (100 ep): clean 256² crops ×8/img<br/>625·MSE + 0.1·|ΣD−N|<br/>select: clean val MAE"] --> R2["Stage II (100 ep): clean + corrupted (5 seen families, random type & severity per image)<br/>+ 312.5·MSE(sg Dc, Dn) + 0.1·(1−cos F3m)<br/>perturbed pass: BN batch stats, running stats frozen<br/>select: ½(clean + corrupt val MAE)"]
    R2 --> R3["Stage III (50 ep): clean + PGD-7 (ε=4/255; count/density objective alternating)<br/>½ L_sup(Dc) + ½[L_sup(Da) + 312.5·MSE(sg Dc, Da)]<br/>NO corrupted images, NO feature term<br/>select: min val count-PGD MAE s.t. clean ≤ 1.1×Stage II"]
    R3 --> EV["Evaluation: clean, 5 seen + 8 'unseen' corruptions × 5 severities, FGSM/PGD (quick 5×1 default)"]
  end
```

---

## Appendix B: References (bibliographic details verified during this audit unless marked)

1. J. Hu, L. Shen, S. Albanie, G. Sun, E. Wu, "Squeeze-and-Excitation Networks," *IEEE TPAMI*, 42(8):2011–2023, 2020. doi:10.1109/TPAMI.2019.2913372.
2. S. Woo, J. Park, J.-Y. Lee, I. S. Kweon, "CBAM: Convolutional Block Attention Module," *ECCV 2018*, LNCS 11211, pp. 3–19. doi:10.1007/978-3-030-01234-2_1.
3. L.-C. Chen, G. Papandreou, I. Kokkinos, K. Murphy, A. L. Yuille, "DeepLab: Semantic Image Segmentation with Deep Convolutional Nets, Atrous Convolution, and Fully Connected CRFs," *IEEE TPAMI*, 40(4):834–848, 2018. doi:10.1109/TPAMI.2017.2699184 *(DOI not re-verified in this session: check before citing)*.
4. Y. Zhang, D. Zhou, S. Chen, S. Gao, Y. Ma, "Single-Image Crowd Counting via Multi-Column Convolutional Neural Network," *CVPR 2016*, pp. 589–597. doi:10.1109/CVPR.2016.70.
5. Y. Li, X. Zhang, D. Chen, "CSRNet: Dilated Convolutional Neural Networks for Understanding the Highly Congested Scenes," *CVPR 2018*, pp. 1091–1100. doi:10.1109/CVPR.2018.00120.
6. M. Sandler, A. Howard, M. Zhu, A. Zhmoginov, L.-C. Chen, "MobileNetV2: Inverted Residuals and Linear Bottlenecks," *CVPR 2018*, pp. 4510–4520 (IEEE Xplore 8578572) *(DOI 10.1109/CVPR.2018.00474 not displayed in search: verify)*.
7. P. Wang, P. Chen, Y. Yuan, D. Liu, Z. Huang, X. Hou, G. Cottrell, "Understanding Convolution for Semantic Segmentation," *WACV 2018*, pp. 1451–1460. doi:10.1109/WACV.2018.00163.
8. P. Wang, C. Gao, Y. Wang, H. Li, Y. Gao, "MobileCount: An Efficient Encoder-Decoder Framework for Real-Time Crowd Counting," *Neurocomputing*, 407:292–299, 2020. doi:10.1016/j.neucom.2020.05.056.
9. Z. Ma, X. Wei, X. Hong, Y. Gong, "Bayesian Loss for Crowd Count Estimation With Point Supervision," *ICCV 2019*, pp. 6142–6151. doi:10.1109/ICCV.2019.00624.
10. V. A. Sindagi, R. Yasarla, V. M. Patel, "JHU-CROWD++: Large-Scale Crowd Counting Dataset and a Benchmark Method," *IEEE TPAMI*, 44(5):2594–2609, 2022. doi:10.1109/TPAMI.2020.3035969.
11. Q. Wu, Z. Zou, P. Zhou, X. Ye, B. Wang, A. Li, "Towards Adversarial Patch Analysis and Certified Defense against Crowd Counting," *ACM MM 2021*. doi:10.1145/3474085.3475378.
12. S. Liu et al., "Harnessing Perceptual Adversarial Patches for Crowd Counting," *ACM CCS 2022* (arXiv:2109.07986) *(DOI not verified: verify before citing)*.
13. C. Xie, M. Tan, B. Gong, J. Wang, A. Yuille, Q. V. Le, "Adversarial Examples Improve Image Recognition," *CVPR 2020*. doi:10.1109/CVPR42600.2020.00090.
14. D. Hendrycks, T. Dietterich, "Benchmarking Neural Network Robustness to Common Corruptions and Perturbations," *ICLR 2019* (no DOI).
15. D. Hendrycks, N. Mu, E. D. Cubuk, B. Zoph, J. Gilmer, B. Lakshminarayanan, "AugMix: A Simple Data Processing Method to Improve Robustness and Uncertainty," *ICLR 2020* (no DOI).
16. H. Zhang, Y. Yu, J. Jiao, E. Xing, L. El Ghaoui, M. Jordan, "Theoretically Principled Trade-off between Robustness and Accuracy (TRADES)," *ICML 2019*, PMLR 97:7472–7482.
17. A. Madry, A. Makelov, L. Schmidt, D. Tsipras, A. Vladu, "Towards Deep Learning Models Resistant to Adversarial Attacks," *ICLR 2018* (no DOI).
18. I. Goodfellow, J. Shlens, C. Szegedy, "Explaining and Harnessing Adversarial Examples," *ICLR 2015* (no DOI).
19. A. Athalye, N. Carlini, D. Wagner, "Obfuscated Gradients Give a False Sense of Security," *ICML 2018*, PMLR 80:274–283.
20. F. Croce, M. Hein, "Reliable Evaluation of Adversarial Robustness with an Ensemble of Diverse Parameter-free Attacks," *ICML 2020*, PMLR 119:2206–2216.

Items 14–20 are cited from established bibliographic knowledge. Their proceedings details were not re-checked online in this session; confirm the page ranges before final submission.

---

## Appendix C: Reproducing the measurements in §5

The measurements executed cell 6 of the notebook verbatim in an isolated environment and then:

1. counted parameters per sub-module;
2. registered forward hooks on every `Conv2d`/`Linear` for MACs (the same formula as cell 7);
3. ran single forward passes at 512², 256², 768×1024 and 259×351;
4. checked MSRM receptive fields by back-propagating from a single output pixel through unit-weight dilated kernels;
5. checked DAA output equals `gate(sa(ca(x)))` and measured norm attenuation;
6. checked fusion weight normalisation;
7. compared BN batch-statistics vs running-statistics feature change under a +0.35 brightness shift (random weights, synthetic inputs; illustrative only);
8. checked each loss term against its closed form.

ShanghaiTech data, ImageNet weights and a GPU were not available. Nothing involving them was run.
