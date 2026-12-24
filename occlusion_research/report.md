---
title: "Occlusion-Aware Crowd Counting: Research Proposal and Literature Review"
subtitle: "Extending DiffCrowdFormer to partially and fully occluded people"
date: "24 December 2026"
lang: en-GB
---

*How to read the evidence. Published findings carry a reference number. Hypotheses are labelled H1–H4. Everything I propose is called a proposal, and unmeasured results are marked TBD.*

**Contents**

[1. Executive summary](#executive-summary)

[2. How the search was done, and its limits](#how-the-search-was-done-and-its-limits)

[3. Comparative literature survey](#comparative-literature-survey)

[4. The 15 most relevant papers](#the-15-most-relevant-papers)

[5. Research gaps](#research-gaps)

[6. Dataset assessment](#dataset-assessment)

[7. Candidate methodologies](#candidate-methodologies)

[8. Novelty validation](#novelty-validation)

[9. Weighted selection](#weighted-selection)

[10. Proposed method](#proposed-method)

[11. Loss function](#loss-function)

[12. Controlled occlusion experiment](#controlled-occlusion-experiment)

[13. Benchmarking](#benchmarking)

[14. Ablation study](#ablation-study)

[15. Computing plan](#computing-plan)

[16. Ten-week plan](#ten-week-plan)

[17. Publication strategy](#publication-strategy)

[18. Limitations of this proposal](#limitations-of-this-proposal)

[19. Final answer](#final-answer)

[20. Files supplied](#files-supplied)

[References](#references)

# 1. Executive summary

**Recommendation.** Use **JHU-CROWD++** as the primary dataset, and build the paper around one idea: **train on occluders placed without looking at the annotations, and score the people a model recovers separately from the people it invents.** Add calibrated count intervals so that the uncertainty is visible. Keep the working name OccluCrowdFormer, but narrow its claim.

This changes the direction suggested in the brief. Three of its five proposed contributions are already substantially published:

| Suggested contribution | What the search found | Verdict |
|---|---|---|
| Visible and occluded density split | The same structure (density × category map) exists in fine-grained crowd counting \[12\]; the occlusion labels as categories appear unused | Supporting part, not the headline |
| Spatial contextual reasoning | HyGnn, Gramformer, DSGC-Net and D3CrowdNet \[11\], \[31\], \[46\], \[50\] | Not a contribution on its own |
| Uncertainty-aware fusion | DUBNet, CTN, SUA and CU model uncertainty \[9\], \[10\], \[14\], \[28\]; none found gives count intervals with a coverage guarantee | Re-aim at calibrated intervals |
| Occlusion consistency on paired images | MRC-Crowd does it for crowds by masking \[30\]; CountOCC does it for generic objects with occluded/clean pairs and severity bins \[41\] | **Not novel as stated** |
| Severity-wise evaluation | CountOCC reports five severity bins \[41\]; CrowdCC has three occlusion severities \[51\] | Not novel; the recovery-hallucination pair may be |

**The opening.** CountOCC centres each training occluder on a randomly chosen *ground-truth object box* \[41\]. The occluder therefore becomes evidence that something is behind it. CrowdCC takes the opposite position and *removes* covered heads from the ground truth \[51\]. I found no crowd-counting paper that places occluders independently of the annotations, or that measures people invented behind an occluder hiding nobody.

**Pilot evidence (synthetic toy data, five seeds, not crowd images).** Placement alone decided the outcome. With anchored occluders the model predicted 3.4 people on average behind occluders that hid nobody; with label-independent placement it predicted 0.4. MAE on occluded images was 3.72 with no occluder training, 3.83 anchored and 1.79 label-independent. Whether this carries over to real crowds is the hypothesis to test.

**Timing.** Today is 24 December 2026 and the deadline is 14 March 2027, which leaves 11 weeks. The plan uses 10 and ends with a *submitted* manuscript. Acceptance by the deadline is unlikely at any Q1 or Q2 journal.

**Two corrections to your existing results**

1. The value 172.6 reported as "MSE" for DiffCrowdFormer must be an **RMSE**. A true MSE cannot be smaller than MAE², which is 128.4² ≈ 16,487. Crowd papers often make this labelling slip, but a reviewer will raise it.
2. MAE 128.4 on UCF_CC_50 is lower than almost everything I found: EHNet 136.2 \[48\], APGCC 154.8 \[34\], CrowdDiff 160.8 \[29\]. Only VMambaCC claims less, 64.34, which is itself an outlier \[33\]. The dataset has 50 images. Before you build on this number, confirm the standard five-fold protocol, and confirm that no diffusion-generated training image was derived from a test image.

# 2. How the search was done, and its limits

| Source | Status in this work |
|---|---|
| arXiv, CVF Open Access, OpenAlex, Crossref, Semantic Scholar | Queried directly. Semantic Scholar and Crossref rate-limited some requests |
| Curated *Awesome Crowd Counting* bibliography and GitHub | Read directly |
| IEEE Xplore, ScienceDirect, SpringerLink, ACM DL | **Not searched directly.** Records reached through DOIs, OpenAlex and general web search |
| Google Scholar, Scopus, Web of Science | **Not accessible. Not searched** |
| OpenReview | Not searched directly |

- **Citation tracking.** I screened 405 works citing JHU-CROWD++ through OpenAlex, by title and abstract, for use of its occlusion labels. None advertised it. A paper could use the labels and not say so in its abstract.
- **Depth of reading.** The workbook marks each of the 57 papers as full text opened, tables read, abstract only, or value taken from another source. "Full text opened" means I searched and read the relevant passages, not every page.
- **Before submission,** repeat the novelty searches in Scopus and Google Scholar through your university account. This matters most for papers from the second half of 2026.

A 2026 "Comprehensive Survey on Occlusion-Robust Crowd Density Estimation" appears on ResearchGate, but I could not open it. Read it before you write the related-work section.


```{=openxml}
<w:p><w:pPr><w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr></w:pPr></w:p>
```

# 3. Comparative literature survey

Errors are MAE/RMSE as printed in the papers. The workbook adds authors, DOIs, code links, limitations and how each value was checked. A dash means not reported or not verified.

| Paper | Venue | Method | SHA | QNRF | JHU++ | Occlusion mechanism | Gap for this work |
|:--|:--|:---|:--|:--|:--|:----|:----|
| Zhang et al. \[1\] | CVPR 2016 | Multi-column CNN, density map | 110.2/173.2 | 277/426 | 188.9/483.4 | None explicit | Baseline without occlusion reasoning |
| Li et al. \[2\] | CVPR 2018 | VGG-16 with dilated convolutions | 68.2/115.0 | – | 85.9/309.2 | None explicit; larger receptive field | No visibility information |
| Cao et al. \[3\] | ECCV 2018 | Scale aggregation encoder-decoder | 67.0/104.5 | – | 91.1/320.4 | None explicit | Baseline |
| Liu et al. \[4\] | CVPR 2019 | Multi-scale context weighting | 62.3/100.0 | 107/183 | 100.1/314.0 | Implicit, through context | Context gain on hidden heads never isolated |
| Ma et al. \[5\] | ICCV 2019 | Bayesian point-supervised loss | 62.8/101.8 | 88.7/154.8 | 75.0/299.9 | Notes that density targets are imperfect under occlusion | Good base loss for the total map |
| Wang et al. \[6\] | NeurIPS 2020 | Optimal-transport distribution matching | 59.7/95.7 | 85.6/148.3 | – | None explicit | Base loss; no hidden-count evaluation |
| Sindagi et al. \[7\] | IEEE TPAMI 2020 (early access) | CG-DRCN: class-conditioned residual refinement; dataset | 60.2/94.0 | – | 71.0/278.6 | Provides a per-head occlusion label; the method does not use it | The labels are available and, as far as this search found, unused |
| Wang et al. \[8\] | IEEE TPAMI 2020 | Dataset and benchmark, points and head boxes | – | – | – | None | Generalisation test |
| Oh et al. \[9\] | AAAI 2020 | Bootstrap heads, aleatoric and epistemic uncertainty | 64.6/106.8 | 105.6/180.5 | – | None explicit; uncertainty only | Uncertainty under occlusion untested |
| Ranjan et al. \[10\] | ACCV 2020 | Gaussian density with predicted variance | 61.5/103.4 | – | – | None explicit; variance used to choose samples | No finite-sample count interval |
| Luo et al. \[11\] | AAAI 2020 | Hybrid graph network over scales and tasks | 60.2/94.5 | 100.8/185.3 | – | Implicit relations between multi-scale features | Graph reasoning alone is not new |
| Wan et al. \[12\] | IEEE TIP 2021 | Density map times semantic segmentation map, per category | – | – | – | None: categories are behaviours, not visibility | Closest structure to a visible/occluded density split |
| Song et al. \[13\] | ICCV 2021 | Point proposals with one-to-one matching | 52.74/85.06 | 85.32/154.5 | – | None explicit | Gives points, so recall per occlusion label is measurable |
| Meng et al. \[14\] | ICCV 2021 | Uncertainty-aware mean teacher (40% labels) † | 68.5/121.9 | 130.3/226.3 | 80.7/290.8 | None explicit | Not reported to the user as an interval |
| Abousamra et al. \[15\] | AAAI 2021 | Persistent-homology constraint on dot maps | 61.2/104.6 | 89/159 | 60.9/267.4 | Separates touching heads | Does not address missing heads |
| Almalki et al. \[16\] | ICCV Workshops 2021 | CSONet: occluder-object maps merged with visible-person density | – | – | – | Detects umbrellas and picket signs, merges those maps with the density map | Closest crowd-specific external-occlusion method |
| Tian et al. \[17\] | arXiv 2021 | Twins transformer, pyramid aggregation | 52.3/84.9 | 82.8/142.3 | – | None explicit | Backbone strength, not occlusion |
| Liang et al. \[18\] | Science China Inf. Sci. 2022 | ViT with count-only supervision † | 66.1/105.1 | 97.2/168.5 | 74.9/295.6 | None explicit | Cannot attribute error to occlusion |
| Lian et al. \[19\] | IEEE TPAMI 2022 | Head localisation with a depth prior (RGB-D) | – | – | – | Depth prior for head size and position | Depth as an occluder-ordering cue |
| Zhang et al. \[20\] | IJCV 2022 | Multi-view fusion networks | – | – | – | Second camera sees what the first cannot | Supplies real evidence, unlike single-view inference |
| Lin et al. \[21\] | CVPR 2022 | Learnable region attention, instance loss | 56.8/90.3 | 77.3/131.5 | 53.4/209.9 | None explicit; excludes unreliable instances from the loss | Effect on occluded heads not reported |
| Liang et al. \[22\] | ECCV 2022 | DETR-style point localisation | 56.9/95.2 | 85.8/141.3 | 59.5/240.6 | None explicit | Point baseline |
| Dai et al. \[23\] | ICASSP 2023 | CNN and transformer heads supervise each other | 59.2/97.8 | 83.4/144.9 | – | Treats missing labels caused by occlusion as annotation noise | Shows ground truth itself is incomplete under occlusion |
| Han et al. \[24\] | ICCV 2023 | Scale-selective inheritance, HRNet-W48 | 54.5/86.9 | 74.3/128.3 | 54.3/238.3 | None explicit | Strong scale baseline |
| Liu et al. \[25\] | ICCV 2023 | Point-query quadtree | 49.34/78.77 | 79.53/144.32 | 58.5/238.0 | None explicit | Point baseline |
| Liang et al. \[26\] | CVPR 2023 | Unsupervised, CLIP ranking † | 146.1/236.3 | 283.3/488.7 | 213.7/576.1 | None | Exclude from the main table |
| Jiang et al. \[27\] | ACM MM 2023 | Text-guided zero-shot counting | – | – | – | None | Exclude from the main table |
| Li et al. \[28\] | ICCV 2023 | Surrogate uncertainty calibration (10% labels) † | 70.76/116.62 | 104.04/164.25 | 74.87/281.69 | None explicit | No coverage claim for counts |
| Ranasinghe et al. \[29\] | CVPR 2024 | Diffusion generates density maps, several samples fused | 47.4/75.0 | 68.9/125.6 | 47.3/198.9 | None explicit; several hypotheses | Diffusion counting is already established |
| Qian et al. \[30\] | IEEE TCSVT 2024 | Mean teacher; student sees masked patches (40% labels) † | 62.1/95.5 | 81.1/131.5 | 60.0/227.3 | Student must match the full-view teacher inside masked patches | Occlusion consistency by masking exists in crowd counting |
| Lin et al. \[31\] | AAAI 2024 | Graph-modulated transformer attention | 54.7/87.1 | 76.7/129.5 | 53.1/228.1 | None explicit | Graph attention already published |
| Ma et al. \[33\] | arXiv 2024 | Visual state-space encoder | 51.87/81.3 | 88.42/144.73 | 54.41/201.93 | Claimed through global context | Mamba backbone alone is not new |
| Chen et al. \[34\] | ECCV 2024 | Auxiliary point guidance | 48.8/76.7 | 80.1/136.6 | 54.3/225.9 | None explicit | Point baseline |
| Peng et al. \[35\] | CVPR 2024 | Single-domain generalisation, memory bank | – | – | – | None explicit | Protocol for cross-dataset tests |
| Mo et al. \[37\] | ECCV 2024 | Multi-view transformer to a 3D density volume | – | – | – | Several cameras | Alternative route to real evidence |
| Guo et al. \[38\] | CVPR 2024 | Regressor-segmenter mutual prompts | 52.5/88.9 | 72.2/133.1 | 50.2/219.0 | None explicit | Strong baseline |
| Ma et al. \[32\] | ICME 2025 | Blockwise count classification with CLIP | 52.5/85.9 | 80.3/139.3 | – | None explicit | Strong open baseline with weights |
| Wang et al. \[36\] | ICASSP 2025 | Diffusion-generated training images conditioned on dots | 52.3/82.3 | 77.2/130.9 | – | None explicit | Must be cited in the DiffCrowdFormer line |
| Chen et al. \[39\] | IEEE TIM 2025 | ConvNeXt-T with simple fusion | 48.3/80.5 | – | – | None explicit | Shows a 29M ConvNeXt-T is competitive |
| Xu et al. \[40\] | arXiv 2025 | Low- to high-density generalisation | – | – | – | Shift-and-overlay simulates density and head overlap; count is doubled | Closest crowd-specific synthetic overlap |
| Arib et al. \[41\] | arXiv 2025, revised 2026 | CountGD with feature reconstruction and clean/occluded attention alignment | – | – | – | Predicted occlusion mask, teacher-student alignment, five severity bins | Closest work overall; occluder placement leaks the answer |
| Pothiraj et al. \[42\] | ICCV 2025 | Benchmark: count behind a box in regular patterns | – | – | – | Black box over patterned objects | Shows inference works only when context determines the answer |
| Liu et al. \[43\] | arXiv 2025 | Multi-level fusion transformer | 48.3/72.1 | 77.6/133.9 | – | None explicit | Baseline candidate |
| Yang et al. \[44\] | CVPR 2025 | Inpainting augmentation with VSSM (40% labels) † | 60.8/99.0 | 81.4/140.6 | 60.0/240.3 | None explicit; background inpainting | Diffusion inpainting augmentation exists |
| Long et al. \[45\] | NeurIPS 2025 | Drone agent actively finds viewpoints | – | – | – | Moves the camera to remove occlusion | Argues passive images cannot resolve full occlusion |
| Wu et al. \[46\] | PRCV 2025 | Two semantic graphs with GCN | 48.9/77.8 | 79.3/133.9 | – | Implicit | Graph novelty risk is high |
| Pan et al. \[47\] | ECAI 2025 | Window partition, contrastive density levels | 50.8/84.2 | 76.4/125.3 | 53.0/207.9 | None explicit | Evidence for the ConvNeXt-T choice |
| Yan et al. \[48\] | ICIC 2025 (poster) | CNN-transformer hybrid | 50.29/81.01 | 78.25/132.63 | – | None explicit | Strong UCF_CC_50 reference |
| Lin et al. \[49\] | CVPR 2025 | Point-to-region loss | 51.02/79.68 | 83.26/138.11 | 58.83/253.1 | None explicit | Baseline with code |
| Lei et al. \[50\] | IEEE TCE 2025 | D3CrowdNet: pseudo-depth and density graph, weak labels † | – | – | – | Depth cue; a search excerpt also mentions simulated occluders | Check the full text before submission |
| Achmadiah et al. \[53\] | AVSS 2025 | Re-parameterised large kernels | 54.9/87.6 | 90.7/179.3 | – | None explicit | Efficiency baseline |
| Hasan et al. \[51\] | arXiv 2026 (listed for WACV 2027) | 23 corruptions, 26 models, four test splits | – | – | – | Poles, railings, banners at three severities; covered heads are REMOVED from the ground truth | Complementary: nobody scores the removed heads |
| Huang et al. \[52\] | ECCV 2026 | SAM masks with exclusivity (40% labels) † | 56.2/93.5 | 84.0/143.6 | 61.9/256.1 | Separates touching people by masks | Mask priors for occluder synthesis |
| Liu et al. \[54\] | Multimedia Systems 2026 | Multi-scale VSSM with masked image reconstruction | 61.2/– | 91.5/– | – | Masked reconstruction at each scale; reports up to 37.1% lower MAE in occluded SHB scenes | Closest crowd method with an occlusion claim; must be a baseline |
| Xu et al. \[55\] | ACM MM 2026 | Depth-guided detection and de-duplication in video | – | – | – | Depth orders occluding objects | Temporal route |
| AlYabis et al. \[56\] | arXiv 2026 | Zero-shot counting benchmark on Hajj video | – | – | – | None; reports sharp failure on the densest frames | Motivates a safety application |
| Wang \[57\] | arXiv 2026 | Frozen DINOv3 with density-routed experts | 55.4/95.0 | 77.7/141.7 | – | None explicit | Frozen features suit limited GPUs |


*† Trained with 40% or fewer of the labels, count-only labels, or no labels. Not comparable with fully supervised rows.*

**What the table shows**

- Between 2020 and 2026, ShanghaiTech A error fell from about 60 to about 48. Occlusion is mentioned in most introductions, yet very few papers measure it.
- The papers that do address occlusion fall into four groups: masking or overlay augmentation, occluder detection, more cameras, and generic amodal counting.
- Backbone alone moves the result a lot. In one framework, ConvNeXt-T scored 50.8 against 52.2 for Swin-T and 59.2 for ResNet-50 \[47\]. An occlusion claim therefore needs the *same* backbone in every ablation row.


```{=openxml}
<w:p><w:pPr><w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr></w:pPr></w:p>
```

# 4. The 15 most relevant papers

**1. CountOCC, 2025, preprint \[41\].** *Problem:* open-world counters encode the occluder, not the hidden object. *Method:* extends CountGD. A Feature Reconstruction Module rebuilds features at masked positions of each pyramid level from visible context and prompts; a teacher sees the clean image, a student the occluded one, and their gradient-based attention maps are aligned. *Result:* on FSC-147-OCC validation, MAE over all severities fell from 14.67 (CountGD trained with the same occlusion) to 11.61; in the 60–80% bin, from 27.56 to 18.77. *Limits:* training occluders are centred on ground-truth boxes; it needs a predicted occlusion mask at inference; the 80–100% bins hold only 26 and 31 images; dense crowds are not tested. The authors say it cannot uniquely determine fully hidden instances. *Extension:* change the placement and measure hallucination.

**2. MRC-Crowd, IEEE TCSVT 2024 \[30\].** *Problem:* semi-supervised counters rely on local texture. *Method:* a mean teacher sees the full image and the student sees a version with masked patches (size 32, ratio 0.3), plus density classification: $L = L_s + \lambda_u L_u$. *Result with 40% labels:* 62.1/95.5 on ShanghaiTech A and 60.0/227.3 on JHU-CROWD++. At 50% masking, MAE rose only 11.6%, while the error of a model trained on labelled data alone doubled. *Limits:* the target is the teacher's prediction, not the count; masks are not realistic occluders; empty-region behaviour is not reported. *Extension:* this is your most important crowd baseline.

**3. CSONet, ICCV Workshops 2021 \[16\] (abstract only).** *Method:* modified VGG-16 with pyramid pooling and dilation; detects umbrellas and picket signs and merges their maps with the visible-person density. *Data:* two purpose-built sets. *Reported gain:* 30–100% over earlier methods on scattered-occlusion images. *Limits:* two occluder types. *Extension:* an umbrella really does imply a person, whereas a pole does not. Your study should separate these two kinds of occluder.

**4. CrowdCC, 2026, listed for WACV 2027 \[51\].** *Method:* 23 corruptions at three severities on four test sets with 26 models. *Occlusion:* poles, railings and banners. Covered heads are removed from the ground truth and the score becomes $\text{MAE}_{\text{kept}} = \text{MAE}/(1-f_{\text{drop}})$. *Finding:* clean accuracy does not reliably predict robustness. *Limits:* it cannot say whether a model recovers hidden people, because they no longer count. *Extension:* reuse its public occluder generator with the original labels, and report both views.

**5. JHU-CROWD++, IEEE TPAMI \[7\].** *Method:* CG-DRCN refines a coarse density map with uncertainty-gated residuals. *Result:* 71.0/278.6 on its own test set. *Labels:* location, approximate size, occlusion and blur for each head. *Limits:* the method ignores the occlusion labels, and results are split by density and weather but not by occlusion. *Extension:* section 6.

**6. MMNet, Multimedia Systems 2026 \[54\] (search excerpt only).** *Method:* visual state-space encoder with masked image reconstruction at each scale. *Reported:* MAE 61.2 on ShanghaiTech A, and up to 37.1% lower MAE in heavily occluded ShanghaiTech B scenes. *Action:* get the full text. How it defined "heavily occluded" affects your novelty statement.

**7. L2HCount, 2025, preprint \[40\].** *Method:* shifts a low-density image and overlays it on itself, doubling the count, to imitate dense, overlapping heads. *Result:* 97.6/166.9 from ShanghaiTech B to A. *Limits:* the blend is transparent, so nobody is actually hidden. *Extension:* opaque, depth-ordered pasting.

**8. CAPTURe, ICCV 2025 \[42\].** *Method:* 924 real and 1,250 synthetic images in which a box hides part of a regular pattern. *Finding:* vision-language models do poorly; people make almost no error. *Relevance:* hidden counts can be inferred *when the context determines them*. Crowds are irregular, so part of the error cannot be removed.

**9. Fine-Grained Crowd Counting, IEEE TIP 2021 \[12\].** *Method:* two coupled branches predict an overall density map and a segmentation map, giving one density per category. *Relevance:* a visible/partial/full density split has this structure. Cite it, and do not claim the decomposition as an architecture contribution.

**10. CHS-Net, ICASSP 2023 \[23\].** *Method:* a convolution head and a transformer head supervise each other where labels look wrong. *Result:* 59.2/97.8 on ShanghaiTech A. *Relevance:* it attributes missing annotations partly to heavy occlusion. Ground truth is itself incomplete, so some apparent over-counting may be correct.

**11. CTN, ACCV 2020 \[10\].** *Method:* predicts a Gaussian mean and variance for density, trained by negative log-likelihood. *Result:* 61.5/103.4 on ShanghaiTech A. *Limits:* variance is used to choose samples for labelling; no coverage guarantee for counts.

**12. DUBNet, AAAI 2020 \[9\].** *Method:* bootstrap heads separate aleatoric from epistemic uncertainty. *Result:* 64.6/106.8 on ShanghaiTech A. *Limits:* not analysed by occlusion. *Extension:* a baseline for interval quality.

**13. Embodied Crowd Counting, NeurIPS 2025 \[45\].** *Method:* a simulated drone moves to better viewpoints. *Relevance:* it separates *overlap* from *invisibility*, and argues that passive cameras cannot fully solve the second. This is the strongest published argument for giving an interval, not only a number.

**14. CountFormer, ECCV 2024 \[37\].** *Method:* lifts several camera views into a 3D density volume with an L2 loss. *Relevance:* a second view supplies real evidence about hidden people. Single-image methods can only infer them.

**15. Gramformer, AAAI 2024 \[31\].** *Method:* a graph modulates transformer attention. *Result:* 54.7/87.1 on ShanghaiTech A and 53.1/228.1 on JHU-CROWD++. *Relevance:* it closes off "graph reasoning" as a headline contribution.

*Reproducibility:* code links exist for 1, 2, 4, 8, 10, 11, 13, 14 and 15 (see the workbook). I did not run any of them.

# 5. Research gaps

| Research gap | Existing approaches | Why they fall short | Opportunity | Novelty potential |
|---|---|---|---|---|
| **G1.** Occluder placement during training leaks the answer | Object-centred occluders \[41\]; random patch masks with a teacher target \[30\] | The network learns "occluder means people", or learns to copy a teacher | Place occluders independently of the labels, with the true count as target | High, needs validation |
| **G2.** Hallucination behind occluders is not measured in crowds | MAE per severity \[41\]; covered heads removed \[51\] | Over- and under-counting cancel in MAE | Report recovery and hallucination separately | High |
| **G3.** Naturally occluded heads are never scored separately | JHU-CROWD++ supplies labels \[7\] | No per-label results found | Recovery per occlusion label for published models | Medium to high; depends on label quality |
| **G4.** No calibrated count interval under occlusion | DUBNet, CTN, CU \[9\], \[10\], \[28\] | Variance without a coverage guarantee | Conformal intervals per occlusion group | Medium to high |
| **G5.** Natural and synthetic occlusion are not linked | CountOCC tests transfer to street scenes \[41\] | Not shown for dense crowds | Test whether the synthetic ranking of models predicts the JHU-CROWD++ ranking | Medium |
| **G6.** Attached occluders (umbrella, hat) and scene occluders (pole, tree) are pooled | CSONet studies attached ones \[16\] | They carry opposite evidence about people | Report by occluder type | Medium |

**Status of the 16 challenges in the brief**

| Status | Challenges |
|---|---|
| Largely solved on benchmarks | Scale variation (8); loss of spatial detail (10) |
| Partly addressed | Partial head visibility (1); inter-person occlusion (3); very dense regions (5); overlapping bodies (6); perspective (7); clutter (9); density-map errors (11); cross-scene generalisation (16) |
| Limited experimental validation | External objects (4); underestimation of occluded people (12); background over-counting (13); uncertainty (14) |
| Largely unexplored in single images | Complete head occlusion (2); occlusion-specific annotation quality (15) |

**Evidence against easy optimism.** CountOCC states that several hidden configurations can fit the same visible context \[41\]. Embodied Crowd Counting argues that passive views cannot resolve invisibility \[45\]. DCA-MoE reports mixed cross-dataset results for its own expert modules \[57\]. Expect a limited gain on fully hidden heads.

# 6. Dataset assessment

| Dataset | Images | People | Max / mean count | Explicit occlusion labels | Size | Score /10 |
|---|---|---|---|---|---|---|
| JHU-CROWD++ \[7\] | 4,372 | 1,515,005 | 25,791 / 346 | **Yes, 3 levels per head** | about 2.9 GB (mirror) | 9 |
| UCF-QNRF \[59\] | 1,535 | 1,251,642 | 12,865 / 815 | No | 4.33 GB | 8 |
| ShanghaiTech A | 482 | 241,677 | 3,139 / 501 | No | 67 MB | 7 |
| NWPU-Crowd \[8\] | 5,109 | 2,133,375 | 20,033 / 418 | No | not verified | 7 |
| CrowdHuman \[61\] | 24,370 | 470K (train+val) | – / 22.6 | Derived from visible and full boxes | 14.2 GB (mirror) | 7 |
| ShanghaiTech B | 716 | 88,488 | 578 / 123 | No | not verified | 6 |
| MultiviewX \[66\] | not verified | – | – | Controllable, synthetic | not verified | 6 |
| UCF_CC_50 \[58\] | 50 | 63,974 | 4,543 / 1,279 | No | 44 MB | 5 |
| WILDTRACK \[67\] | not verified | – | – | Inferable across views | not verified | 5 |
| GCC \[60\] | 15,212 | 7,625,843 | 3,995 / 501 | **No: occluded heads are deleted** | not verified | 4 |
| CityPersons \[63\] | 5,000 | 35,016 | – / 7 | Occlusion ratio per person | not verified | 4 |
| WiderPerson, FDST, DroneCrowd, WorldExpo'10 \[62\], \[64\], \[65\], \[68\] | see workbook | | | Class label or none | | 4 |
| PETS2009 \[69\] | not verified | – | – | No | not verified | 2 |

The workbook covers resolution, minimum counts, splits, annotation format, depth, temporal data, licence and links. Fields I could not confirm are marked "Not verified".

## 6.1 Is JHU-CROWD++ suitable as the primary dataset?

**Yes, with a week-one check.** What the paper states \[7\]:

- Every annotated head has an occlusion label with three levels: un-occluded, partially occluded, fully occluded.
- Annotation used Amazon Mechanical Turk, with manual verification and re-annotation of rejected images.
- The random split is 2,722 training, 500 validation and 1,600 test images.
- Head sizes are "only approximate", because annotators boxed groups of similar heads.

What it **does not** state:

- a definition of "fully occluded", or the visibility threshold between levels;
- how many heads carry each label;
- agreement between annotators.

This leads to three rules.

1. A "fully occluded" head was still *located* by an annotator, so something in the image suggested it. Treat the class as "heavily occluded but inferable", never as ground truth for everyone who was hidden.
2. The labels are ordinal and probably noisy. Use them as soft categories and for evaluation, not as percentages.
3. Run `jhu_label_audit.py` first. **Go/no-go:** if the full class holds under 2% of heads, or appears in fewer than 50 validation images, merge partial and full. Re-label 200 random heads yourself and compute Cohen's kappa. If it is below 0.4, use the labels for exploratory analysis only. These thresholds are my suggestions.

## 6.2 Final dataset choice

| Role | Dataset | Why |
|---|---|---|
| Primary | **JHU-CROWD++** | The only dense-crowd set found with per-head occlusion labels; varied weather and scenes; has an official validation split, which calibration needs |
| Secondary: occlusion conditions | **CrowdHuman** | Visible and full boxes give a *measured* visible ratio; its paper uses cut-offs at 30% and 70% occlusion. Use it for occluder shapes and to check severity, not as a dense benchmark |
| Extremely dense benchmark | **UCF-QNRF**, with ShanghaiTech A | UCF_CC_50 has only 50 images, so keep it for continuity with DiffCrowdFormer, in five folds |
| Cross-dataset generalisation | **NWPU-Crowd** validation split | Large, with empty negative scenes that expose hallucination |
| Controlled occlusion | **Your own paired set** built from JHU-CROWD++, ShanghaiTech A and UCF-QNRF test images | Exact count preservation |

**Do not use GCC as hidden-person ground truth.** Its generation pipeline ends with "remove the positions of occluded heads" \[60\]. It is still usable for pre-training.

# 7. Candidate methodologies

| | Method | Core idea |
|---|---|---|
| **M1** | Evidence-partitioned density | One total density multiplied by predicted class shares, supervised by JHU-CROWD++ labels where they exist |
| **M2** | Label-independent occluder pairs | Occluder position drawn without the annotations; true count kept; recovery and hallucination reported separately |
| **M3** | Occlusion-conditional count intervals | Negative binomial spread, then conformal calibration within each predicted-occlusion group |
| **M4** | Latent diffusion recovery | Conditional diffusion rebuilds features at occluded cells |
| **M5** | Visibility-weighted context | Graph or attention in which visible heads inform hidden ones |

M1 corresponds to the brief's approach 2, M4 to approach 4, M5 to approaches 1 and 3, and M3 to approach 5. M2 is new relative to the brief.

**Emerging alternatives**

| Technique | Assessment |
|---|---|
| Mamba | VMambaCC, MMNet and others exist \[33\], \[54\]. A backbone swap is not a contribution |
| Masked image modelling | Taken by MRC-Crowd and MMNet \[30\], \[54\] |
| Frozen foundation features | DCA-MoE with DINOv3 \[57\]. A useful low-GPU fallback |
| Monocular depth | Useful for ordering occluders in synthesis \[73\]. Not needed at inference |
| Optimal transport | Use DM-Count as the base loss \[6\] |
| Knowledge distillation | Your RMSC-Net notebook already has it; useful for a light version |
| Mixture of experts, contrastive learning | Published in crowd counting \[57\], \[47\]; no occlusion-specific argument |
| Temporal consistency | Real evidence about hidden people, but needs video. Future work |

# 8. Novelty validation

| Technique | Closest work | Existing mechanism | Proposed difference | Risk | Feasibility |
|---|---|---|---|---|---|
| **M1** | Fine-grained counting \[12\] | Density × behaviour category | Categories are visibility levels, supervised only where labels exist | Medium | High |
| **M2** | CountOCC \[41\]; MRC-Crowd \[30\]; CrowdCC \[51\] | Object-centred occluders; teacher target; covered heads removed | Independent placement, true-count target, hallucination test, dense crowds | **Low to medium** | High |
| **M3** | CTN, DUBNet, CU \[10\], \[9\], \[28\] | Predicted or bootstrap variance | Finite-sample coverage per occlusion group | Medium | High |
| **M4** | CrowdDiff, DiffAug, TMTB, CountOCC \[29\], \[36\], \[44\], \[41\] | Diffusion maps, data and inpainting; feature rebuilding | Uncertainty-guided latents | High | Low |
| **M5** | HyGnn, Gramformer, DSGC-Net \[11\], \[31\], \[46\] | Feature graphs | Edges weighted by visibility | High | Medium |

| Question | M1 | M2 | M3 | M4 | M5 |
|---|---|---|---|---|---|
| Exact method already published? | Not found | Not found | Not found | Not found | Not found |
| Similar method in crowd counting? | Yes | Partly | Yes, uncalibrated | Yes | Yes |
| Used in other vision fields? | Yes | Paired occlusion, yes | Conformal prediction, widely | Yes | Yes |
| Can be formulated mathematically? | Yes | Yes, section 10 | Yes | Yes | Yes |
| Can be ablated independently? | Yes | Yes | Yes | Hard | Yes |
| Addresses a *demonstrated* limitation? | Partly | Yes, in the toy pilot | Yes | Partly | Weakly |
| Extra annotation needed? | JHU labels | **None** | None | None | None |
| Q1/Q2 suitability | Not alone | Yes, with M3 | Not alone | Uncertain | No |

"Not found" means not found in the sources listed in section 2. Until the Scopus and Google Scholar checks are done, call M2 a **potential research contribution requiring further validation**.

# 9. Weighted selection

| Method | Novelty 25% | Accuracy 20% | Severe occl. 15% | Compute 10% | Data 10% | Feasible 10% | General. 5% | Publ. 5% | **Score** |
|---|---|---|---|---|---|---|---|---|---|
| **M2** | 8 | 7 | 8 | 8 | 9 | 9 | 7 | 8 | **7.95** |
| M3 | 7 | 2 | 6 | 10 | 9 | 9 | 7 | 7 | 6.55 |
| M1 | 6 | 5 | 6 | 9 | 7 | 8 | 4 | 6 | 6.30 |
| M4 | 4 | 6 | 6 | 3 | 8 | 4 | 5 | 6 | 5.15 |
| M5 | 3 | 5 | 5 | 7 | 8 | 7 | 5 | 4 | 5.15 |

The scores are my judgements; the workbook has them as editable inputs. The main reasons:

- **M2** needs no labels, adds nothing at inference, and targets a flaw documented in the closest paper.
- **M3** is nearly free to compute but does not lower MAE.
- **M1** depends on label quality that nobody has published.
- **M4** is crowded, slow, and the most likely to hallucinate.
- **M5** has the weakest novelty.

**Primary choice: M2, with M3 as its reporting layer.** They form one argument: *when evidence is missing, train for the honest expected count, then state how uncertain it is.* M1 is an optional head that links synthetic to natural occlusion.

**Fallback: an evaluation paper with no new network.** Apply the paired protocol, per-label recovery and conformal intervals to four or five public checkpoints. It needs only inference, suits an 8 GB GPU, and stays publishable if M2 gives no accuracy gain.

# 10. Proposed method

**Title.** *Counting Without Inventing: Label-Independent Occluder Training and Calibrated Intervals for Occlusion-Robust Crowd Counting*

**Model name.** OccluCrowdFormer. It has an attention module, but the name is not the contribution.

**Problem.** Given one image, estimate the number of people present, including those partly or wholly hidden, and an interval that contains the true annotated count with a chosen probability.

**Motivation.** For crowd safety, under-counting behind barriers and phantom counting are both harmful, and MAE cannot tell them apart.

| | Research question | Hypothesis |
|---|---|---|
| RQ1 | Does occluder placement during training change what a crowd counter learns? | H1: anchored placement gives higher hallucination than label-independent placement at equal clean MAE |
| RQ2 | Does label-independent pairing lower error under occlusion without hurting clean accuracy? | H2: occluded MAE falls, and clean MAE changes by less than 2% |
| RQ3 | Does recovery on synthetic occlusion predict recovery on naturally occluded heads? | H3: model rankings correlate positively (Kendall's tau) |
| RQ4 | Do group-wise conformal intervals hold their coverage under severe occlusion? | H4: 90% intervals cover 87–93% in every group, while uncalibrated ones do not |

**Contributions to claim, if the experiments support them**

1. An analysis showing that label-dependent occluder placement biases a counter upward, and a label-independent training scheme that removes this bias.
2. A count-preserving paired benchmark that separates recovery from hallucination.
3. The first reported per-occlusion-label evaluation on JHU-CROWD++ (*verify "first" before you write it*).
4. Count intervals calibrated by occlusion level.

## 10.1 Architecture

![Proposed architecture. Shapes are for a 384 × 384 crop. The editable Mermaid source is in architecture.mmd.](figures/architecture.png){width=6.4in}

| Module | Input | Operation | Output | Purpose | New? |
|---|---|---|---|---|---|
| Occluder placement | 3×384×384, occluder cut-out | Paste at a uniform random position | Image, mask | Training pairs | **Yes** |
| Encoder | 3×384×384 | ConvNeXt-T, ImageNet weights | 192×48², 384×24², 768×12² | Features | No |
| Lateral layers | above | 1×1 convolutions | 128 channels each | Common width | No |
| Visibility | 128×12² | 1×1 convolution, sigmoid | 1×12² | Weight the context | Minor |
| Evidence-weighted context | 128×12², v | Attention with bias log v | 128×12² | Rely on visible regions | Minor |
| Top-down fusion | three levels | Nearest upsampling, depthwise convolutions | 128×48² | Multiscale fusion | No |
| Total density | 128×48² | Two convolutions, softplus | 1×48² | Count | No |
| Class shares | 128×48² | 1×1 convolution, softmax | 3×48² | Visible/partial/full | Labels new, structure not |
| Dispersion | pooled 128×6² | 1×1 convolution, softplus | 1×6² | Regional spread | Combination |
| Conformal layer | count, σ, group | Stored quantile | Interval | Calibration | **Yes, in this task** |

**Measured with `reference_model.py`:** 28.17M parameters; 26.9 GFLOPs at 384×384; 143.5 GFLOPs at 1024×768 (2 × MACs, the convention in your comparison table). For scale, your table lists CSRNet at 651.3 GFLOPs. The network has **not** been trained on crowd data.

**Why ConvNeXt-T and not Swin-ViT?** It was the best of three backbones in a like-for-like test \[47\], and FFNet reaches 48.3/80.5 on ShanghaiTech A with it at 29M parameters \[39\]. Include a Swin-T row to keep the link to DiffCrowdFormer.

**Key equations**

Context attention, where $v_j$ is predicted visibility:

$$A_{ij} = \text{softmax}_j\left(\frac{q_i^\top k_j}{\sqrt{d}} + \log v_j\right)$$

Class densities, which sum to the total by construction:

$$D_k(x) = D(x)\,\pi_k(x), \qquad \sum_{k=1}^{3}\pi_k(x) = 1, \qquad \hat{C} = \sum_x D(x)$$

This is safer than two independent branches, because images without occlusion labels still train $D$ correctly.

**Preprocessing.** Limit the long side to 2,048 pixels, random scale 0.75–1.25, 384×384 crop, horizontal flip, ImageNet normalisation. Pool the points to stride 8 as counts, with no Gaussian blur.

**Inference.** One forward pass on the image, or tiles that do not overlap in their counted area. Sum the density, pick the occlusion group from the predicted hidden share, look up the group quantile, and output the count and interval. No mask and no occluder is used.

## 10.2 Why placement matters

Let $N_\Omega$ be the number of people behind an occluder at position $s$, and $V$ the visible pixels. Under squared error, the best predictor is the conditional mean *of the training distribution*.

*Label-independent placement.* If $p(s \mid \text{image}, \text{labels}) = p(s)$, the position carries no information about the hidden count:

$$f_{\text{ind}}(V, s) = \mathbb{E}[N_\Omega \mid V]$$

*Anchored placement.* If $s$ is chosen with weight $w = p(s \mid \text{labels})$, which is larger where people are, then

$$f_{\text{anc}}(V, s) = \frac{\mathbb{E}[N_\Omega\,w \mid V]}{\mathbb{E}[w \mid V]} = \mathbb{E}[N_\Omega \mid V] + \frac{\text{Cov}(N_\Omega, w \mid V)}{\mathbb{E}[w \mid V]}$$

The last term is positive whenever $w$ and $N_\Omega$ are positively correlated. Anchoring on people therefore biases the counter upward.

**Limits of the argument**

- It describes the ideal predictor, not a trained network.
- It assumes real occluders fall independently of people. That is reasonable for poles, trees and vehicles, and false for umbrellas and hats. Study those as a separate stratum.
- Even the ideal predictor has recovery below 1 on people-covering sites and hallucination above 0 on empty ones, because it predicts an average. A method that reports exactly 1 and 0 should be distrusted.

## 10.3 Toy check of the mechanism

![Toy experiment on synthetic blobs, not crowd images. Bars are means over five seeds; circles are individual seeds. Test occluders are label-independent.](figures/toy_placement_result.png){width=6.4in}

| Training | Recovery | Hallucination | MAE, occluded | Bias, occluded | MAE, clean |
|---|---|---|---|---|---|
| No occluder training | 0.08 ± 0.07 | 0.24 ± 0.34 | 3.72 ± 0.44 | -1.63 ± 2.07 | 0.84 ± 0.07 |
| Anchored on people | 1.37 ± 0.02 | 3.36 ± 0.22 | 3.83 ± 0.23 | 3.29 ± 0.27 | 0.83 ± 0.05 |
| Label-independent | 0.81 ± 0.02 | 0.36 ± 0.02 | 1.79 ± 0.06 | 0.06 ± 0.03 | 0.89 ± 0.07 |

Mean ± standard deviation over five seeds.

- **With no occluder training,** the model ignores hidden people and under-counts.
- **Anchored training** over-counts: it invents about 3.4 people behind each empty occluder on average, and its MAE is no better than with no occluder training.
- **Label-independent training** cuts occluded MAE by 52% against no occluder training. Clean MAE is slightly worse than anchored.

*Caveats.* The images are 64×64 synthetic blobs with one occluder type. The test uses label-independent occluders, so it matches the proposed training. An anchored test set would favour anchored training, and the paper must show both. An earlier version of this script was discarded because its networks failed to learn even clean counting.

## 10.4 Worked example (invented numbers, for illustration)

1. An image has 100 annotated people. An occluder covers a region containing 12 of them. The ground truth stays 100.
2. The network predicts 84.1 outside the region and 9.8 inside. $\hat{C}$ = 93.9.
3. Recovery at this site is 9.8/12 = 0.82. An identical occluder over empty road gives 0.4, which is the hallucination.
4. The negative binomial spread is σ = 6.2. The image falls in the "high occlusion" group, whose calibrated quantile is 1.9.
5. Output: **94 people, 90% interval 82 to 106.** The true count, 100, is inside.

# 11. Loss function

$$L = \frac{1}{2}\left[L_{DM}(D^{c}, G) + L_{DM}(D^{o}, G)\right] + \lambda_r L_{\text{region}} + \lambda_p L_{\text{part}} + \lambda_n L_{NB}$$

Here $D^c$ and $D^o$ are the densities predicted for the clean and occluded views, and $G$ is the annotation map they share.

| Term | Equation | Ground truth | Gradient behaviour | Start |
|---|---|---|---|---|
| $L_{DM}$ | DM-Count: count + optimal transport + total variation \[6\] | Points | Transport term moves mass towards points | 1 |
| $L_{\text{region}}$ | $(\hat{N}_\Omega - N_\Omega)^2/(N_\Omega + 1)$ | Points inside the pasted mask | Active only behind occluders; penalises invented and missed people | λ = 1 |
| $L_{\text{part}}$ | $-\sum_x\sum_k G_k(x)\log\pi_k(x) / \sum G$ | JHU occlusion labels | Changes shares only, not the total | λ = 0.1 |
| $L_{NB}$ | Negative log-likelihood of regional counts, mean μ, variance μ + αμ² | Regional counts | Mean is **detached**, so it trains only the spread | λ = 0.1 |

All terms cost O(cells), except the transport term, which costs O(cells × points × iterations).

**Redundant or conflicting terms from the brief's formula**

- **$L_{\text{count}}$ is dropped.** DM-Count already contains a count term.
- **$L_{\text{consistency}}$ is dropped.** Both views share the same ground truth. A consistency term adds nothing on labelled data, and can pull the clean view towards the worse one. Keep it only for unlabelled images, where it becomes MRC-Crowd.
- **$L_{\text{uncertainty}}$ conflicts with density** if gradients reach the mean, because raising the variance excuses errors. That is why the mean is detached.
- **An L1 count term targets the median,** while the argument in 10.2 needs the mean. That is why $L_{\text{region}}$ is squared.

**Intervals.** On the calibration images of group $g$, compute $s_i = |C_i - \hat{C}_i|/\sigma_i$ and take $q_g$ as the $\lceil (n_g+1)(1-\alpha) \rceil$-th smallest value. Report $\hat{C} \pm q_g\sigma$. Coverage is guaranteed on average within a group if calibration and test images are exchangeable \[71\]. It is **not** guaranteed across datasets, so report that separately.

*Calibration data.* Split the 500 JHU-CROWD++ validation images: 250 for model selection, 250 for calibration, which is about 83 per group with three groups.

# 12. Controlled occlusion experiment

**Severity bins.** The six bins in the brief match CountOCC's 20% steps \[41\], but its top bins held only 26 to 31 images. CrowdHuman cuts at 30% and 70% \[61\], and CityPersons treats up to 35% as "reasonable" \[63\].

- *Synthetic:* 0, >0–20, >20–40, >40–60, >60–80 and >80–100%, measured as the covered share of each **head box**. Require at least 100 images per bin, otherwise merge.
- *Natural:* only the three JHU-CROWD++ levels. Do not convert them to percentages.
- *Image level:* the share of people whose head is at least 50% covered.

**Occlusion techniques**

| Technique | Procedure | Count preserved? | Realism | Main risk | Cost | Use |
|---|---|---|---|---|---|---|
| Random erasing, Cutout | Fill a random rectangle | Yes, if labels are kept | Low | Learns the fill colour | None | Baseline |
| Head-region masking | Mask at head points | Yes | Low | **Leaks labels** | None | Diagnosis only |
| Copy-paste people | Paste cut-out people | No: add the pasted heads | Medium | Edge artefacts | Low | Inter-person study |
| Human-shaped masks | CrowdHuman or SAM shapes | Yes, if treated as an object | Medium | Shape implies a person | Low | Attached stratum |
| Object cut-outs | Poles, trees, vehicles, banners | Yes | Medium to high | Few templates | Low | **Main method** |
| Depth-aware paste | Scale and order by estimated depth | Yes | High | Depth errors | One depth pass per image | Second main variant |
| Synthetic crowds | Render with all positions kept | Yes, by design | Medium | Domain gap | High | Optional |
| Diffusion inpainting | Generate an occluder in a mask | Only if the area outside the mask is unchanged | High | May add or delete people | High | Small test, checked by hand |

**Protocol**

1. Split images first, then build pairs inside each split. Keep separate occluder templates for training and testing.
2. For each test image, make one clean version and one per severity bin, with fixed seeds.
3. Draw positions independently of the labels. *Afterwards* sort sites into "covers people" and "covers nobody".
4. Add an anchored test set as a stress test, reported separately.
5. Keep the original count. Do not count people in the background twice.
6. Never give the network the mask. Report one oracle row that does get it.
7. Report natural occlusion (JHU-CROWD++ labels) in a separate table.
8. Treat people wholly hidden in the *original* photo as unknown. No dataset here counts them.

**Metrics**

| Metric | Definition | Already exists? |
|---|---|---|
| Recovery | Predicted ÷ true people behind occluders that cover people | Related to CountOCC's visible/occluded breakdown |
| Hallucination | Mean people predicted behind occluders that cover nobody | Not found in crowd counting |
| Per-label recovery | Least-squares slopes of regional prediction on visible, partial and full counts | Not found |
| Relative degradation | (occluded MAE − clean MAE)/clean MAE | **Yes:** CrowdCC and your own RMSC-Net notebook |
| Coverage and interval width | Share of true counts inside; mean width | Standard statistics |

A new "Occlusion Robustness Metric" based on the decay of MAE would **not** be novel. The recovery-hallucination pair is the safer claim.

Per-label recovery works for *any* density model, because it needs only the labels of the test set. In a simulation with known rates of 0.98, 0.80 and 0.35, the estimator returned 0.982, 0.801 and 0.355.

# 13. Benchmarking

| Model | Year | Backbone | ShanghaiTech A | UCF-QNRF | JHU-CROWD++ | Params | Code | Use |
|---|---|---|---|---|---|---|---|---|
| CSRNet \[2\] | 2018 | VGG-16 | 68.2/115.0 | – | 85.9/309.2 | 16.26M | Yes | Retrain |
| Bayesian Loss \[5\] | 2019 | VGG-19 | 62.8/101.8 | 88.7/154.8 | 75.0/299.9 | 21.50M | Yes | Retrain |
| DM-Count \[6\] | 2020 | VGG-19 | 59.7/95.7 | 85.6/148.3 | – | 21.50M | Yes | **Retrain, core** |
| P2PNet \[13\] | 2021 | VGG-16 | 52.74/85.06 | 85.32/154.5 | – | 19.22M | Yes | Point model |
| MAN \[21\] | 2022 | VGG-19 | 56.8/90.3 | 77.3/131.5 | 53.4/209.9 | 30.96M | Yes | Checkpoint |
| STEERER \[24\] | 2023 | HRNet-W48 | 54.5/86.9 | 74.3/128.3 | 54.3/238.3 | 64.42M | Yes | JHU checkpoint |
| CrowdDiff \[29\] | 2024 | Diffusion | 47.4/75.0 | 68.9/125.6 | 47.3/198.9 | – | Yes | Quote only |
| MRC-Crowd, 40% labels \[30\] | 2024 | VGG-19 | 62.1/95.5 | 81.1/131.5 | 60.0/227.3 | – | Yes | **Retrain with 100% labels** |
| CLIP-EBC \[32\] | 2025 | ViT-B/16 | 52.5/85.9 | 80.3/139.3 | – | – | Yes | Checkpoint |
| FFNet \[39\] | 2025 | ConvNeXt-T | 48.3/80.5 | – | – | 29.02M | Yes | **Same backbone, core** |
| LIMM \[47\] | 2025 | ConvNeXt-T | 50.8/84.2 | 76.4/125.3 | 53.0/207.9 | – | Yes | Quote or retrain |
| MMNet \[54\] | 2026 | VSSM | 61.2/– | 91.5/– | – | – | Not found | Quote after reading |
| DiffCrowdFormer (yours) | – | Swin-ViT | to run | to run | to run | to measure | – | **Retrain** |

Parameter counts come from FFNet's comparison table or your own `sha_comparison_table.tex`. FLOPs in papers use different input sizes, so re-measure them at 1024×768. Measure FPS on your own GPU.

**Leave out of the main table:** CrowdCLIP and CLIP-Count (unsupervised or zero-shot), and TransCrowd (count labels only, no spatial output). MCNN, SANet and CAN can be quoted for history.

**Extra baselines you must include:** (a) your backbone with random erasing; (b) the same with anchored occluders, CountOCC-style; (c) the same with an MRC-style masked teacher. Without these, reviewers cannot see what the proposal adds.

**Metrics.** MAE, RMSE, NAE, GAME 1–3, bias, under- and over-estimation rates, MAE by severity, recovery, hallucination, per-label recovery, coverage and width at 80% and 90%, parameters, GFLOPs, FPS and peak memory. Add precision, recall and F1 only for point models. Skip PSNR and SSIM: they compare smoothed maps and say little about counting.

# 14. Ablation study

| Run | Occluder pairs | Placement | Context | Class shares | NB + conformal | Question |
|---|---|---|---|---|---|---|
| E1 | – | – | – | – | – | Baseline |
| E2 | Random erasing | Independent | – | – | – | Does any masking help? |
| E3 | Object cut-outs | **Anchored** | – | – | – | Is there placement bias? |
| E4 | Object cut-outs | **Independent** | – | – | – | **Main claim** |
| E5 | as E4 | Independent | ✓ | – | – | Context module |
| E6 | as E4 | Independent | ✓ | ✓ | – | JHU labels |
| E7 | as E4 | Independent | ✓ | ✓ | ✓ | Full model |
| E8 | MRC-style teacher | Random patches | – | – | – | Closest crowd method |

All results are **TBD**. The workbook has a results sheet to fill in.

**Further experiments, in priority order**

1. E4 against E3 on independent *and* anchored test sites.
2. Natural against synthetic occlusion.
3. Cross-dataset: JHU-CROWD++ to ShanghaiTech A, UCF-QNRF and NWPU-Crowd validation.
4. Swin-T in place of ConvNeXt-T.
5. Loss weights: λ_r in {0.3, 1, 3}.
6. Density quartiles.
7. With and without DiffCrowdFormer's diffusion augmentation.
8. Occluder type: attached against scene.

**Statistics.** Five seeds for E3 and E4, three for the rest. Test paired per-image absolute errors with a bootstrap (10,000 resamples) for 95% intervals and a Wilcoxon signed-rank test. Apply Holm correction across the planned comparisons. Name E4 against E3 as the primary comparison *before* you run it. Report effect sizes, and report null results too.

# 15. Computing plan

| GPU | Feasible? | Pairs per batch | Strategy | Estimated hours per run | Limits |
|---|---|---|---|---|---|
| 6 GB | Ablations only | 1 at 256² | Freeze two stages, accumulate 8 | 5.1 | Noisy, small crops |
| 8 GB | Yes | 2 at 320² | Checkpointing, accumulate 4 | 3.7 | Slow validation |
| 12 GB | Yes | 4 at 384² | Accumulate 2 | 2.6 | – |
| **16 GB** | **Recommended** | 6 at 384² | Mixed precision | 2.1 | – |
| 24 GB | Yes | 8 at 448² | Can retrain heavy baselines | 1.3 | – |
| Colab T4 | Yes | 6 at 384² | Save a checkpoint every epoch | 2.8 | Disconnections |
| Kaggle GPU | Yes | 6 at 384² | Same | 2.8 | Weekly quota |

**These are estimates, not measurements.** They assume 150 epochs, 2,722 images, one crop per image per epoch, two views, training at three times the forward cost, 40% overhead and an assumed sustained speed per GPU. Every row uses the 384² cost, so the 6, 8 and 24 GB rows are rough. Image loading may dominate in practice. Time 100 iterations and update the workbook; plan for two to three times these values.

**Settings to start from**

| Item | Value |
|---|---|
| Libraries | PyTorch, torchvision, timm, OpenCV, SciPy, albumentations, pandas |
| Pretrained weights | torchvision ConvNeXt-T, ImageNet |
| Optimiser | AdamW, weight decay 1e-4 |
| Learning rate | 1e-4 for heads, 1e-5 for the encoder; 5 warm-up epochs, then cosine |
| Epochs | 150, early stopping with patience 30 on validation MAE |
| Memory | Mixed precision (compute $L_{NB}$ in 32-bit), gradient accumulation, checkpointing if needed |
| Efficiency | Pre-resized images; frozen first stage. Do not cache features, because occluders change the input |
| Compression | Distil into your 1.65M-parameter RMSC-Net if real-time use matters |

**Reuse from this repository.** `RMSC_Net_Colab.ipynb` already has clean/corrupted consistency training, resumable checkpoints, relative degradation, bootstrap intervals and Wilcoxon tests. A keyword search found no occlusion, Cutout or erasing among its corruptions, so occlusion extends it naturally. It is also a ready lightweight second backbone.

# 16. Ten-week plan

| Week | Dates | Work | Decision at the end |
|---|---|---|---|
| 1 | 28 Dec – 3 Jan | JHU-CROWD++ access, label audit, Scopus and Scholar novelty check, read MMNet and the 2026 survey | **Gate 1:** labels usable? M2 still novel? |
| 2 | 4 – 10 Jan | Paired-occlusion generator, metrics, occluder templates | Pairs checked by hand |
| 3 | 11 – 17 Jan | E1 baseline and DM-Count; four public checkpoints on the paired benchmark | Baseline within 5% of published values |
| 4 | 18 – 24 Jan | E2, E3 and E4, one seed each | **Gate 2:** is E4 better than E3 on hallucination? If not, switch to the evaluation paper |
| 5 | 25 – 31 Jan | Remaining seeds of E3 and E4; E8 | Primary claim settled |
| 6 | 1 – 7 Feb | E5 to E7; conformal calibration | Freeze the model |
| 7 | 8 – 14 Feb | UCF-QNRF, ShanghaiTech A, NWPU-Crowd; per-label recovery | – |
| 8 | 15 – 21 Feb | Swin-T, DiffCrowdFormer, density and occluder strata; draft methods | – |
| 9 | 22 – 28 Feb | Statistics, figures, full draft | Draft to supervisor |
| 10 | 1 – 7 Mar | Revision, code release, **submission** | Submitted |
| Buffer | 8 – 14 Mar | Postdoctoral report | Deadline 14 March |

Ask your institution now whether a *submitted* paper or preprint meets the completion requirement.

# 17. Publication strategy

**Alternative titles**

1. Counting Without Inventing: Label-Independent Occluder Training and Calibrated Intervals for Occlusion-Robust Crowd Counting
2. Where the Occluder Falls Matters: Placement Bias in Occlusion-Aware Crowd Counting
3. Recovery or Hallucination? A Count-Preserving Benchmark for Crowd Counting Under Occlusion
4. OccluCrowdFormer: Honest Crowd Counts Under Partial and Severe Occlusion
5. Calibrated Crowd Counting When People Are Hidden

**Draft abstract (results left blank on purpose)**

> Crowd counters are deployed where people hide one another and where poles, vehicles and banners block the view. Accuracy under such occlusion is usually reported as mean absolute error, which cannot distinguish a model that recovers hidden people from one that invents them. We study how a counter should behave when visual evidence is missing. We first show that a common way of building occluded training images, placing occluders on annotated objects, makes the occluder itself a cue for presence and biases the predicted count upward. We then propose a simple alternative: occluders are placed without reference to the annotations, the true count is kept, and the network is trained on clean and occluded views with a region loss whose minimiser is the expected number of hidden people given the visible scene. A negative binomial head and group-wise conformal calibration turn the prediction into an interval whose coverage is controlled separately for lightly and heavily occluded images. For evaluation, we introduce a count-preserving paired protocol that reports recovery and hallucination separately, and we use the per-head occlusion labels of JHU-CROWD++ to measure recovery on naturally occluded heads. Experiments on JHU-CROWD++, UCF-QNRF and ShanghaiTech show [RESULT: change in occluded MAE], [RESULT: change in hallucination] and [RESULT: interval coverage], with [RESULT: change] in clean accuracy and no added inference cost beyond the backbone. The findings suggest that occlusion-robust counting should be judged by what a model adds as well as by what it misses. Code and the paired benchmark will be released.

**Paper structure.** Introduction; related work; placement bias; method; paired benchmark; experiments; natural occlusion; limitations; conclusion.

- *Figures:* placement illustration, architecture, recovery against hallucination by model, severity curves, coverage by group, successes and failures.
- *Tables:* benchmark, ablation, per-label recovery, cross-dataset, efficiency.

**Journals**

| Journal | Quartile evidence | Subscription route without a mandatory APC | Open-access APC seen | Fit |
|---|---|---|---|---|
| **Neurocomputing** | SCImago 2025: Q1 | Yes: Elsevier's page says no fee under the subscription model | USD 2,660–2,930 (pages differ) | **First choice** |
| Expert Systems with Applications | SCImago 2025: Q1 | Hybrid; confirm | USD 3,630 | Good, if the safety application is strong |
| Pattern Recognition | Not confirmed here | Hybrid; confirm | USD 3,120 | Ambitious; needs strong results |
| Image and Vision Computing | Not confirmed here | Hybrid; confirm | USD 2,470 | Good |
| Computer Vision and Image Understanding | One aggregator says Q2 | Hybrid; confirm | USD 2,390 | Good for the evaluation paper |
| J. Visual Communication and Image Representation | One aggregator says Q2 | Hybrid; confirm | USD 2,660 | Safe option |
| IEEE TCSVT | Not checked | Not checked | Not checked | Ambitious |

Quartiles and charges came from search results, not from Scopus itself. Confirm both on the journal and Scopus pages in the week you submit.

**Likely reviewer concerns**

| Concern | Response |
|---|---|
| "CountOCC already does this" | Show E3 against E4; dense crowds; no mask at inference; hallucination metric |
| "This is only augmentation" | The analysis in 10.2, the bias test, and calibrated intervals |
| "Pasted occluders are unrealistic" | Natural-occlusion results; depth-aware variant; unseen templates |
| "Hidden people cannot be known" | Agreed: hence the expected count and an interval |
| "The JHU labels are noisy" | Audit, kappa, merged-class results |
| "Gains come from the backbone" | The same backbone in every ablation row |
| "Clean accuracy is not state of the art" | State it openly; the claim concerns behaviour under occlusion |

# 18. Limitations of this proposal

- The central claim rests on a derivation and a toy experiment. It may shrink on real crowds, where context is richer and pasted occluders look artificial.
- Independent placement on sparse images mostly covers background. Severe bins may need several occluders per image.
- Expected-count training pulls towards the average. It can under-count where hidden density is unusually high, which is the dangerous case. The upper end of the interval matters more than the point estimate there.
- Conformal coverage can fail under a new camera or city without recalibration.
- Better density under occlusion is not the same as counting occluded people correctly. Only recovery at known sites tests the second.
- Surveillance work involves identifiable people. Check your institution's ethics requirements.

# 19. Final answer

> **Which dataset and novel methodology should I select, why is it scientifically justified, how does it differ from existing research, and how can I demonstrate its effectiveness with my resources?**

**Dataset.** JHU-CROWD++, because it is the only dense-crowd dataset found with an occlusion label on every annotated head, and I found no paper that uses those labels. Audit them first. Support it with a count-preserving paired set, UCF-QNRF and ShanghaiTech A, NWPU-Crowd for transfer, and CrowdHuman for measured visibility.

**Method.** Label-independent occluder training with recovery-hallucination evaluation, reported with occlusion-conditional conformal intervals.

**Justification.** For people who cannot be seen, the best single number is the expected count given what is visible. Independent placement trains for exactly that, and anchored placement does not. The toy experiment agrees.

**Difference.** CountOCC anchors occluders on objects and does not test dense crowds. MRC-Crowd copies a teacher under masking. CrowdCC deletes covered people from the ground truth. CSONet handles two occluder types. I found none that reports phantom people behind occluders in crowds, or intervals with controlled coverage.

**Demonstration.** One comparison carries the paper: E4 against E3, same backbone, five seeds, on a single 16 GB GPU. If hallucination falls while clean MAE holds, the claim stands. If it does not, you will know by 24 January, and the evaluation paper is still available.

**Start with** the JHU-CROWD++ label audit and the Scopus novelty check. Either could change the plan, and together they take a few days.

# 20. Files supplied

| File | Contents |
|---|---|
| `literature_and_dataset_review.xlsx` | 57 papers, 16 datasets, scoring matrix, GPU estimator, results sheet |
| `references.bib` | 73 BibTeX entries |
| `architecture.mmd` | Editable Mermaid diagram |
| `reference_model.py` | Network, losses, metrics and conformal intervals, with self-checks |
| `toy_placement_experiment.py` | The toy experiment |
| `jhu_label_audit.py` | Week-one label check |

# References

\[1\] Y. Zhang, D. Zhou, S. Chen, S. Gao, and Y. Ma, "Single-Image Crowd Counting via Multi-Column Convolutional Neural Network," *CVPR 2016*, doi: [10.1109/CVPR.2016.70](https://doi.org/10.1109/CVPR.2016.70).

\[2\] Y. Li, X. Zhang, and D. Chen, "CSRNet: Dilated Convolutional Neural Networks for Understanding the Highly Congested Scenes," *CVPR 2018*, pp. 1091-1100, doi: [10.1109/CVPR.2018.00120](https://doi.org/10.1109/CVPR.2018.00120).

\[3\] X. Cao, Z. Wang, Y. Zhao, and F. Su, "Scale Aggregation Network for Accurate and Efficient Crowd Counting," *ECCV 2018*, pp. 757-773, doi: [10.1007/978-3-030-01228-1_45](https://doi.org/10.1007/978-3-030-01228-1_45).

\[4\] W. Liu, M. Salzmann, and P. Fua, "Context-Aware Crowd Counting," *CVPR 2019*, doi: [10.1109/CVPR.2019.00524](https://doi.org/10.1109/CVPR.2019.00524).

\[5\] Z. Ma, X. Wei, X. Hong, and Y. Gong, "Bayesian Loss for Crowd Count Estimation with Point Supervision," *ICCV 2019*, doi: [10.1109/ICCV.2019.00624](https://doi.org/10.1109/ICCV.2019.00624).

\[6\] B. Wang, H. Liu, D. Samaras, and M. Hoai, "Distribution Matching for Crowd Counting," *NeurIPS 2020*. [arXiv:2009.13077](https://arxiv.org/abs/2009.13077).

\[7\] V. A. Sindagi, R. Yasarla, and V. M. Patel, "JHU-CROWD++: Large-Scale Crowd Counting Dataset and A Benchmark Method," *IEEE TPAMI 2020 (early access)*, doi: [10.1109/TPAMI.2020.3035969](https://doi.org/10.1109/TPAMI.2020.3035969).

\[8\] Q. Wang, J. Gao, W. Lin, and X. Li, "NWPU-Crowd: A Large-Scale Benchmark for Crowd Counting and Localization," *IEEE TPAMI 2020*, doi: [10.1109/TPAMI.2020.3013269](https://doi.org/10.1109/TPAMI.2020.3013269).

\[9\] M. Oh, P. A. Olsen, and K. N. Ramamurthy, "Crowd Counting with Decomposed Uncertainty," *AAAI 2020*, vol. 34, no. 07, pp. 11799-11806, doi: [10.1609/aaai.v34i07.6852](https://doi.org/10.1609/aaai.v34i07.6852).

\[10\] V. Ranjan, B. Wang, M. Shah, and M. Hoai, "Uncertainty Estimation and Sample Selection for Crowd Counting," *ACCV 2020*, pp. 375-391, doi: [10.1007/978-3-030-69541-5_23](https://doi.org/10.1007/978-3-030-69541-5_23).

\[11\] A. Luo et al., "Hybrid Graph Neural Networks for Crowd Counting," *AAAI 2020*, vol. 34, no. 07, pp. 11693-11700, doi: [10.1609/aaai.v34i07.6839](https://doi.org/10.1609/aaai.v34i07.6839).

\[12\] J. Wan, N. S. Kumar, and A. B. Chan, "Fine-Grained Crowd Counting," *IEEE TIP 2021*, doi: [10.1109/TIP.2021.3049938](https://doi.org/10.1109/TIP.2021.3049938).

\[13\] Q. Song et al., "Rethinking Counting and Localization in Crowds: A Purely Point-Based Framework," *ICCV 2021*, doi: [10.1109/ICCV48922.2021.00335](https://doi.org/10.1109/ICCV48922.2021.00335).

\[14\] Y. Meng et al., "Spatial Uncertainty-Aware Semi-Supervised Crowd Counting," *ICCV 2021*, doi: [10.1109/ICCV48922.2021.01526](https://doi.org/10.1109/ICCV48922.2021.01526).

\[15\] S. Abousamra, M. Hoai, D. Samaras, and C. Chen, "Localization in the Crowd with Topological Constraints," *AAAI 2021*, vol. 35, no. 2, pp. 872-881, doi: [10.1609/aaai.v35i2.16170](https://doi.org/10.1609/aaai.v35i2.16170).

\[16\] K. J. Almalki, B. Choi, Y. Chen, and S. Song, "Characterizing Scattered Occlusions for Effective Dense-Mode Crowd Counting," *ICCV Workshops 2021*, doi: [10.1109/ICCVW54120.2021.00428](https://doi.org/10.1109/ICCVW54120.2021.00428).

\[17\] Y. Tian, X. Chu, and H. Wang, "CCTrans: Simplifying and Improving Crowd Counting with Transformer," *arXiv 2021*. [arXiv:2109.14483](https://arxiv.org/abs/2109.14483).

\[18\] D. Liang, X. Chen, W. Xu, Y. Zhou, and X. Bai, "TransCrowd: weakly-supervised crowd counting with transformers," *Science China Inf. Sci. 2022*, doi: [10.1007/s11432-021-3445-y](https://doi.org/10.1007/s11432-021-3445-y).

\[19\] D. Lian, X. Chen, J. Li, W. Luo, and S. Gao, "Locating and Counting Heads in Crowds With a Depth Prior," *IEEE TPAMI 2022*, vol. 44, no. 12, pp. 9056-9072, doi: [10.1109/TPAMI.2021.3124956](https://doi.org/10.1109/TPAMI.2021.3124956).

\[20\] Q. Zhang and A. B. Chan, "Wide-Area Crowd Counting: Multi-View Fusion Networks for Counting in Large Scenes," *IJCV 2022*, doi: [10.1007/s11263-022-01626-4](https://doi.org/10.1007/s11263-022-01626-4).

\[21\] H. Lin, Z. Ma, R. Ji, Y. Wang, and X. Hong, "Boosting Crowd Counting via Multifaceted Attention," *CVPR 2022*, doi: [10.1109/CVPR52688.2022.01901](https://doi.org/10.1109/CVPR52688.2022.01901).

\[22\] D. Liang, W. Xu, and X. Bai, "An End-to-End Transformer Model for Crowd Localization," *ECCV 2022*, pp. 38-54, doi: [10.1007/978-3-031-19769-7_3](https://doi.org/10.1007/978-3-031-19769-7_3).

\[23\] M. Dai, Z. Huang, J. Gao, H. Shan, and J. Zhang, "Cross-head Supervision for Crowd Counting with Noisy Annotations," *ICASSP 2023*, doi: [10.1109/ICASSP49357.2023.10095636](https://doi.org/10.1109/ICASSP49357.2023.10095636).

\[24\] T. Han, L. Bai, L. Liu, and W. Ouyang, "STEERER: Resolving Scale Variations for Counting and Localization via Selective Inheritance Learning," *ICCV 2023*, doi: [10.1109/ICCV51070.2023.01997](https://doi.org/10.1109/ICCV51070.2023.01997).

\[25\] C. Liu, H. Lu, Z. Cao, and T. Liu, "Point-Query Quadtree for Crowd Counting, Localization, and More," *ICCV 2023*, doi: [10.1109/ICCV51070.2023.00161](https://doi.org/10.1109/ICCV51070.2023.00161).

\[26\] D. Liang et al., "CrowdCLIP: Unsupervised Crowd Counting via Vision-Language Model," *CVPR 2023*, doi: [10.1109/CVPR52729.2023.00283](https://doi.org/10.1109/CVPR52729.2023.00283).

\[27\] R. Jiang, L. Liu, and C. Chen, "CLIP-Count: Towards Text-Guided Zero-Shot Object Counting," *ACM MM 2023*, doi: [10.1145/3581783.3611789](https://doi.org/10.1145/3581783.3611789).

\[28\] C. Li, X. Hu, S. Abousamra, and C. Chen, "Calibrating Uncertainty for Semi-Supervised Crowd Counting," *ICCV 2023*, pp. 16685-16695, doi: [10.1109/ICCV51070.2023.01534](https://doi.org/10.1109/ICCV51070.2023.01534).

\[29\] Y. Ranasinghe, N. G. Nair, W. G. C. Bandara, and V. M. Patel, "CrowdDiff: Multi-hypothesis Crowd Density Estimation using Diffusion Models," *CVPR 2024*, doi: [10.1109/CVPR52733.2024.01217](https://doi.org/10.1109/CVPR52733.2024.01217).

\[30\] Y. Qian, X. Hong, Z. Guo, O. Arandjelović, and C. R. Donovan, "Semi-Supervised Crowd Counting with Contextual Modeling: Facilitating Holistic Understanding of Crowd Scenes," *IEEE TCSVT 2024*, vol. 34, no. 9, pp. 8230-8241, doi: [10.1109/TCSVT.2024.3392500](https://doi.org/10.1109/TCSVT.2024.3392500).

\[31\] H. Lin, Z. Ma, X. Hong, Q. Shangguan, and D. Meng, "Gramformer: Learning Crowd Counting via Graph-Modulated Transformer," *AAAI 2024*, vol. 38, no. 4, pp. 3395-3403, doi: [10.1609/aaai.v38i4.28126](https://doi.org/10.1609/aaai.v38i4.28126).

\[32\] Y. Ma, V. Sanchez, and T. Guha, "CLIP-EBC: CLIP Can Count Accurately through Enhanced Blockwise Classification," *ICME 2025*, pp. 1-6, doi: [10.1109/ICME59968.2025.11209839](https://doi.org/10.1109/ICME59968.2025.11209839).

\[33\] H. Ma, L. Zhang, and S. Shi, "VMambaCC: A Visual State Space Model for Crowd Counting," *arXiv 2024*. [arXiv:2405.03978](https://arxiv.org/abs/2405.03978).

\[34\] I. Chen, W. Chen, Y. Liu, M. Yang, and S. Kuo, "Improving Point-based Crowd Counting and Localization Based on Auxiliary Point Guidance," *ECCV 2024*, pp. 428-444, doi: [10.1007/978-3-031-72691-0_24](https://doi.org/10.1007/978-3-031-72691-0_24).

\[35\] Z. Peng and S.-H. Gary Chan, "Single Domain Generalization for Crowd Counting," *CVPR 2024*, doi: [10.1109/CVPR52733.2024.02647](https://doi.org/10.1109/CVPR52733.2024.02647).

\[36\] Z. Wang, Y. Li, J. Wan, and N. Vasconcelos, "Diffusion-based Data Augmentation for Object Counting Problems," *ICASSP 2025*, doi: [10.1109/ICASSP49660.2025.10888449](https://doi.org/10.1109/ICASSP49660.2025.10888449).

\[37\] H. Mo et al., "CountFormer: Multi-View Crowd Counting Transformer," *ECCV 2024*, pp. 20-40, doi: [10.1007/978-3-031-72943-0_2](https://doi.org/10.1007/978-3-031-72943-0_2).

\[38\] M. Guo, L. Yuan, Z. Yan, B. Chen, Y. Wang, and Q. Ye, "Regressor-Segmenter Mutual Prompt Learning for Crowd Counting," *CVPR 2024*, doi: [10.1109/CVPR52733.2024.02681](https://doi.org/10.1109/CVPR52733.2024.02681).

\[39\] L. Chen et al., "The Effectiveness of a Simplified Model Structure for Crowd Counting," *IEEE TIM 2025*, doi: [10.1109/TIM.2025.3554288](https://doi.org/10.1109/TIM.2025.3554288).

\[40\] G. Xu, J. Yin, R. Zhang, Y. Dang, F. Zhou, and B. Yu, "L2HCount: Generalizing Crowd Counting from Low to High Crowd Density via Density Simulation," *arXiv 2025*. [arXiv:2503.12935](https://arxiv.org/abs/2503.12935).

\[41\] S. H. Arib, R. Akter, A. M. Chowdhury, M. J. A. Sourov, and M. M. Hasan, "Beyond Visible Evidence: Open-World Amodal Counting Under Spatial Occlusion," *arXiv 2025, revised 2026*. [arXiv:2511.12702](https://arxiv.org/abs/2511.12702).

\[42\] A. Pothiraj, E. Stengel-Eskin, J. Cho, and M. Bansal, "CAPTURe: Evaluating Spatial Reasoning in Vision Language Models via Occluded Object Counting," *ICCV 2025*, doi: [10.1109/ICCV51701.2025.00750](https://doi.org/10.1109/ICCV51701.2025.00750).

\[43\] P. Liu, H. Li, S. Lei, N. Liu, B. Feng, and X. Wu, "RCCFormer: A Robust Crowd Counting Network Based on Transformer," *arXiv 2025*. [arXiv:2504.04935](https://arxiv.org/abs/2504.04935).

\[44\] M. Yang, Z. Li, J. Zhang, L. Qi, and Y. Shi, "Taste More, Taste Better: Diverse Data and Strong Model Boost Semi-Supervised Crowd Counting," *CVPR 2025*, doi: [10.1109/CVPR52734.2025.02276](https://doi.org/10.1109/CVPR52734.2025.02276).

\[45\] R. Long et al., "Embodied Crowd Counting," *NeurIPS 2025*. [arXiv:2503.08367](https://arxiv.org/abs/2503.08367).

\[46\] Y. Wu et al., "DSGC-Net: A Dual-Stream Graph Convolutional Network for Crowd Counting via Feature Correlation Mining," *PRCV 2025*, pp. 400-413, doi: [10.1007/978-981-95-5758-5_29](https://doi.org/10.1007/978-981-95-5758-5_29).

\[47\] T. Pan and X. Jia, "Local Information Matters: A Rethink of Crowd Counting," *ECAI 2025*. [arXiv:2508.16970](https://arxiv.org/abs/2508.16970).

\[48\] Y. Yan and Y. Wu, "EHNet: An Efficient Hybrid Network for Crowd Counting and Localization," *ICIC 2025 (poster)*, pp. 592-603, doi: [10.65286/icic.v21i1.87333](https://doi.org/10.65286/icic.v21i1.87333).

\[49\] W. Lin, C. Zhao, and A. B. Chan, "Point-to-Region Loss for Semi-Supervised Point-Based Crowd Counting," *CVPR 2025*, doi: [10.1109/CVPR52734.2025.02734](https://doi.org/10.1109/CVPR52734.2025.02734).

\[50\] Y. Lei and X. Wang, "Weakly Supervised Crowd Counting via Depth and Density Perception With Dispersed Attention in Smart Surveillance of HMI," *IEEE TCE 2025*, vol. 71, no. 2, pp. 5378-5389, doi: [10.1109/TCE.2025.3548296](https://doi.org/10.1109/TCE.2025.3548296).

\[51\] S. M. Hasan and L. Peng, "CrowdCC: Jointly Benchmarking Corruption Robustness and Deployment Quantization in Crowd Counting," *arXiv 2026 (listed for WACV 2027)*. [arXiv:2610.36340](https://arxiv.org/abs/2610.36340).

\[52\] J. Huang, H. Chen, W. Lin, J. Wan, and A. B. Chan, "Exclusivity-Guided Mask Learning for Semi-Supervised Crowd Instance Segmentation and Counting," *ECCV 2026*. [arXiv:2603.16241](https://arxiv.org/abs/2603.16241).

\[53\] M. N. Achmadiah, C. Sun, W. Kuo, and J. Hsieh, "RepSFNet: A Single Fusion Network with Structural Reparameterization for Crowd Counting," *AVSS 2025*, doi: [10.1109/AVSS65446.2025.11149882](https://doi.org/10.1109/AVSS65446.2025.11149882).

\[54\] M. Liu, S. Wang, J. Song, X. Zhang, and S. Fan, "MMNet: multi-scale VSSM and masked image reconstruction network for robust crowd counting," *Multimedia Systems 2026*, vol. 32, no. 9, doi: [10.1007/s00530-026-02663-6](https://doi.org/10.1007/s00530-026-02663-6).

\[55\] Y. Xu et al., "Depth-Guided Video Object Counting in Crowded Scenes," *ACM MM 2026*, doi: [10.1145/3767308.3835482](https://doi.org/10.1145/3767308.3835482).

\[56\] R. AlYabis, F. AlTuwaim, A. AlOtaibi, and M. Eltahir, "HAJJv2-CrowdCount: Zero-Shot Benchmark for Dense Crowd Counting," *arXiv 2026*. [arXiv:2607.07322](https://arxiv.org/abs/2607.07322).

\[57\] H. Wang, "DCA-MoE: Spatially Adaptive Cross-Layer Fusion and Density-Routed Experts for Crowd Counting," *arXiv 2026*. [arXiv:2608.15213](https://arxiv.org/abs/2608.15213).

\[58\] H. Idrees, I. Saleemi, C. Seibert, and M. Shah, "Multi-source Multi-scale Counting in Extremely Dense Crowd Images," *CVPR 2013*, pp. 2547-2554, doi: [10.1109/CVPR.2013.329](https://doi.org/10.1109/CVPR.2013.329).

\[59\] H. Idrees et al., "Composition Loss for Counting, Density Map Estimation and Localization in Dense Crowds," *ECCV 2018*, pp. 544-559, doi: [10.1007/978-3-030-01216-8_33](https://doi.org/10.1007/978-3-030-01216-8_33).

\[60\] Q. Wang, J. Gao, W. Lin, and Y. Yuan, "Learning from Synthetic Data for Crowd Counting in the Wild," *CVPR 2019*, doi: [10.1109/CVPR.2019.00839](https://doi.org/10.1109/CVPR.2019.00839).

\[61\] S. Shao et al., "CrowdHuman: A Benchmark for Detecting Human in a Crowd," *arXiv 2018*. [arXiv:1805.00123](https://arxiv.org/abs/1805.00123).

\[62\] S. Zhang, Y. Xie, J. Wan, H. Xia, S. Z. Li, and G. Guo, "WiderPerson: A Diverse Dataset for Dense Pedestrian Detection in the Wild," *IEEE TMM 2020*, doi: [10.1109/TMM.2019.2929005](https://doi.org/10.1109/TMM.2019.2929005).

\[63\] S. Zhang, R. Benenson, and B. Schiele, "CityPersons: A Diverse Dataset for Pedestrian Detection," *CVPR 2017*, doi: [10.1109/CVPR.2017.474](https://doi.org/10.1109/CVPR.2017.474).

\[64\] Y. Fang, B. Zhan, W. Cai, S. Gao, and B. Hu, "Locality-constrained Spatial Transformer Network for Video Crowd Counting," *ICME 2019*, doi: [10.1109/ICME.2019.00145](https://doi.org/10.1109/ICME.2019.00145).

\[65\] L. Wen et al., "Detection, Tracking, and Counting Meets Drones in Crowds: A Benchmark," *CVPR 2021*, doi: [10.1109/CVPR46437.2021.00772](https://doi.org/10.1109/CVPR46437.2021.00772).

\[66\] Y. Hou, L. Zheng, and S. Gould, "Multiview Detection with Feature Perspective Transformation," *ECCV 2020*, pp. 1-18, doi: [10.1007/978-3-030-58571-6_1](https://doi.org/10.1007/978-3-030-58571-6_1).

\[67\] T. Chavdarova et al., "WILDTRACK: A Multi-camera HD Dataset for Dense Unscripted Pedestrian Detection," *CVPR 2018*, pp. 5030-5039, doi: [10.1109/CVPR.2018.00528](https://doi.org/10.1109/CVPR.2018.00528).

\[68\] C. Zhang, H. Li, X. Wang, and X. Yang, "Cross-scene crowd counting via deep convolutional neural networks," *CVPR 2015*, pp. 833-841, doi: [10.1109/CVPR.2015.7298684](https://doi.org/10.1109/CVPR.2015.7298684).

\[69\] J. Ferryman and A. Shahrokni, "PETS2009: Dataset and challenge," *PETS Workshop 2009*, pp. 1-6, doi: [10.1109/PETS-WINTER.2009.5399556](https://doi.org/10.1109/PETS-WINTER.2009.5399556).

\[70\] L. Hoyer, D. Dai, H. Wang, and L. V. Gool, "MIC: Masked Image Consistency for Context-Enhanced Domain Adaptation," *CVPR 2023*, doi: [10.1109/CVPR52729.2023.01128](https://doi.org/10.1109/CVPR52729.2023.01128).

\[71\] A. N. Angelopoulos and S. Bates, "A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification," *arXiv 2021*. [arXiv:2107.07511](https://arxiv.org/abs/2107.07511).

\[72\] A. Kendall and Y. Gal, "What Uncertainties Do We Need in Bayesian Deep Learning for Computer Vision?," *NeurIPS 2017*. [arXiv:1703.04977](https://arxiv.org/abs/1703.04977).

\[73\] L. Yang et al., "Depth Anything V2," *NeurIPS 2024*. [arXiv:2406.09414](https://arxiv.org/abs/2406.09414).
