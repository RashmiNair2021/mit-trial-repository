---
title: "Where the Occluder Goes Matters: Label-Independent Occlusion Training for Crowd Counting"
subtitle: "Rashmi Nair, [co-authors], [department, institution], [corresponding author email]"
lang: en-GB
---

**Abstract.** Crowd counters miss people who are hidden behind poles, trees, vehicles or other obstacles. A common remedy is to paste occluders onto training images and keep the original count as the target. We show that *where* the occluders are pasted decides what the network learns. If each occluder is centred on an annotated person, it always hides someone, so the network learns that an occluder is itself evidence of people. If the position is drawn without looking at the labels, the best prediction under a Poisson count loss is the expected number of hidden people given the visible scene. We compare the two rules, and training without occluders, using the same network, loss, schedule and test images on ShanghaiTech Part B. Averaged over test images with 10–70% of their area covered by occluder shapes not seen in training, label-independent placement gives a mean absolute error (MAE) of 24.25, against 47.46 for person-centred placement and 54.45 without occluders. Behind single occluders that hide nobody, it predicts 0.22 people on average, against 1.13. On unmodified images it scores 15.48, against 25.23 and 16.28. These are results from one training seed, a short schedule and artificial test occluders. They support the mechanism, but they do not establish a gain on natural occlusion.

**Keywords:** crowd counting; occlusion; data augmentation; density estimation; hallucination

# 1. Introduction

Crowd counting estimates how many people appear in an image, usually by predicting a density map whose sum is the count \[1\], \[2\]. In real scenes many people are partly or fully hidden, by each other or by objects such as poles, trees, vehicles and umbrellas. A counter trained only on ordinary images has little reason to assign anyone to the area behind an obstacle, so its count falls as more of the scene is covered.

Pasting artificial occluders onto training images, while keeping the original count as the target, is a natural remedy. Recent work on amodal counting does this by centring each occluder on a randomly chosen annotated object \[3\]. This paper asks a question that is easy to overlook: does it matter how the position is chosen?

We argue that it does. When occluders are centred on people, every occluder seen in training hides at least one person. The network can lower its loss by learning "occluder means people", and it will then report people behind obstacles that hide nobody. This error is easy to miss, because an invented person in one place can cancel a missed person in another when only the total count is scored.

Our contributions are:

1. **An analysis of placement.** Under a Poisson count loss, label-independent placement makes the expected hidden count, given what is visible, the optimal prediction. Person-centred placement shifts that optimum upwards (Section 3, Figure 1).
2. **A controlled comparison** of label-independent, person-centred and no occlusion training, with everything else held fixed (Section 5).
3. **Separate scores for recovered and invented people**, with a calibration ratio that tests the analysis directly (Section 4).

We do not claim state-of-the-art counting accuracy, and we do not claim that fully hidden people can be located. The aim is an unbiased estimate of how many there are.

# 2. Related work

**Crowd counting.** Density-based counters have progressed from multi-column and dilated convolutional networks \[1\], \[2\] to losses that work directly on point labels \[4\], \[5\], and to transformer and point-based models \[6\], \[7\], \[8\]. Most mention occlusion as a difficulty, but few measure it.

**Occlusion in crowds.** CSONet detects umbrellas and picket signs and merges their maps with the density of visible people \[9\]. MRC-Crowd hides image patches from a student network, which must match a teacher that sees the full image \[10\]. Its target is the teacher's prediction rather than the true count. MMNet reconstructs masked images during training and reports lower error in occluded scenes \[11\]. L2HCount overlays shifted copies of an image to imitate dense crowds \[12\]. CrowdCC tests counters under poles, railings and banners, but removes the covered heads from the ground truth \[13\], so it cannot show whether a model recovers hidden people.

**Counting what cannot be seen.** CountOCC trains an open-world object counter with occluders centred on annotated objects and reports error at several levels of occlusion \[3\]. CAPTURe shows that hidden objects can be counted when a regular pattern determines the answer \[14\]. Crowds are less regular, and work on embodied counting argues that a single passive view cannot resolve every hidden person \[15\].

**Occlusion as augmentation.** Random erasing covers a randomly placed rectangle to make recognition models more robust \[16\], and masked image consistency uses hidden patches for domain adaptation \[17\]. Random placement is therefore not new in itself. What we examine is its effect on a *counting* target, where the position of the occluder can reveal the answer. In our literature search we did not find a crowd-counting study that compares placement rules, or that reports how many people a model invents behind occluders that hide nobody.

# 3. Occluder placement and what the network learns

## 3.1 Setting

Let $V$ be the visible part of an image, $m$ the occluder, and $N$ the number of people hidden behind it. We paste $m$ onto the image but keep the full count as the target, including the hidden people. We write $\mu$ and $\sigma^2$ for the mean and variance of $N$ over all scenes that share the same visible part $V$. At test time the network is not told where the occluder is.

We train with a Poisson loss. For a predicted count $p$ and a true count $g$ in an image region,

$$L(p, g) = p - g \log p .$$

For a given input, the prediction that minimises the expected loss is the conditional mean of $g$. An absolute-error loss would instead favour the median, which is zero in most small regions of a sparse scene.

## 3.2 Label-independent placement

If the position of $m$ is drawn without reference to the people, the occluder carries no information about them. The optimal prediction behind it is then

$$p_{\text{ind}} = \mu ,$$

which is the average number of people hidden there across scenes that look the same. It cannot be correct for every image. However, averaged over many occluders placed in the same way, the predicted and true numbers of hidden people should be equal. This is a testable prediction.

## 3.3 Person-centred placement

Now let the occluder be centred on a person chosen at random. Regions holding more people are chosen more often, and regions holding nobody are never chosen. If the chance of covering a region is proportional to the number of people in it, a good approximation when the crowd is large, the optimal prediction becomes the size-biased mean

$$p_{\text{anc}} = \frac{\mu^2 + \sigma^2}{\mu} = \mu + \frac{\sigma^2}{\mu} .$$

This is never below $\mu$. If $N$ follows a Poisson distribution it equals $\mu + 1$, so a network trained this way would report about one extra person per occluder, even where nobody is hidden.

![The two placement rules on one training image, with the same random seed. Yellow dots are the annotated heads, which stay in the target in all cases. At a similar covered area, person-centred occluders hide far more people.](figures/paper_placement.png){width=6.5in}

# 4. Experimental design

## 4.1 Data

We use ShanghaiTech Part B \[1\], which contains street scenes with 400 training and 316 test images. Our public copy holds 88,272 annotated heads in total. We hold out 40 training images for validation, using the same split for every model, and train on the other 360.

## 4.2 Network and training

All models share one network. A ConvNeXt-Tiny encoder pretrained on ImageNet \[18\] gives features at strides 8, 16 and 32. These are reduced to 128 channels and combined from coarse to fine as in a feature pyramid \[19\]. One self-attention layer at stride 32 lets distant regions inform each other, with weights that depend on a learned visibility score. The output is a non-negative density map at stride 8. The network has 28.2 million parameters.

The loss of Section 3.1 is summed over blocks of 8, 16, 32, 64 and 128 pixels. We moved to it after a version trained with the Bayesian loss \[4\] collapsed to predicting almost nobody in preliminary validation runs on this sparse dataset.

**Table 1. Training settings, identical for all three models.**

| Setting | Value |
|---|---|
| Input | 256 × 256 crops, two per image per epoch, random rescaling from 0.75 to 1.25, flips and colour changes |
| Optimiser | AdamW \[20\], weight decay 0.0001, batch of 4 |
| Learning rate | 0.0001 for the encoder and 0.0005 for the rest, with warm-up and cosine decay |
| Length | 10 epochs (1,800 steps) on a CPU |
| Weights tested | Moving average (decay 0.99), taken from the epoch with the lowest validation error on *unmodified* images |

The learning rate was chosen from three values on validation images, using the model *without* occluders. This choice therefore did not favour the proposed method.

## 4.3 The three models

- **Independent (proposed).** Occluder centres are drawn uniformly over the crop.
- **Anchored.** Occluder centres are drawn from the annotated heads. Once the heads have been covered, any remaining area is filled freely. This follows the placement idea of \[3\], but it is not a re-implementation of that method.
- **None.** The network sees only unmodified crops.

The first two models see each crop twice, once unmodified and once occluded, and the two losses are averaged. Between 5% and 70% of the occluded crop is covered. Training occluders are panels, poles and irregular polygons with random colours and textures.

## 4.4 Test conditions

Every model is tested on the same images. Test occluders have shapes that never appear in training: trees, vehicles and umbrellas. Their positions never depend on the labels.

- **Severity test.** Occluders cover 10% to 70% of each test image, in steps of 10%.
- **Single-occluder test.** One occluder is placed in each image, three times per image. This gives 948 cases: 509 hide at least one person and 439 hide nobody.

## 4.5 Measures

We report mean absolute error (MAE) and root mean squared error (RMSE) of the image count, together with three measures from the single-occluder test:

- **Recovery:** predicted people divided by true people, over occluders that hide someone. Values near 1 are good, but even an ideal estimator falls somewhat below 1 here, because this group is selected after the fact for having people in it.
- **Hallucination:** mean number of people predicted behind an occluder that hides nobody. Lower is better, but the value should not be exactly zero. A model that never predicts hidden people scores zero, and even an ideal estimator must allow for the chance that someone is there.
- **Calibration ratio:** predicted people divided by true people, over all 948 occluders. This tests the prediction of Section 3.2.

Brackets show 95% bootstrap intervals from 5,000 resamples of the test images. They reflect the choice of test images, not the variation between training runs.

# 5. Results

## 5.1 Main comparison

**Table 2. Results on the 316 test images. Best error values in bold.**

| Measure | Independent (proposed) | Anchored | None |
|---|---|---|---|
| MAE, unmodified images | **15.48** [13.35, 17.91] | 25.23 [21.89, 29.04] | 16.28 [13.83, 19.04] |
| RMSE, unmodified images | **25.65** | 40.84 | 28.41 |
| MAE, mean over 10–70% covered | **24.25** [21.18, 27.70] | 47.46 [41.45, 54.17] | 54.45 [49.38, 59.91] |
| Recovery | 0.83 [0.78, 0.90] | 1.29 [1.18, 1.41] | 0.02 [0.02, 0.02] |
| Hallucination, people per occluder | 0.22 [0.18, 0.26] | 1.13 [1.00, 1.28] | 0.03 [0.03, 0.03] |
| Calibration ratio (ideal 1) | 0.88 [0.81, 0.94] | 1.51 [1.37, 1.66] | 0.03 [0.02, 0.03] |

On occluded images, independent placement has about half the error of anchored placement. The paired difference is 23.21 [19.93, 26.85]. Without occlusion training, the model assigns almost nobody to covered areas, so its error grows steadily with severity (Figure 2a).

On unmodified images, independent placement is 9.75 [8.14, 11.42] better than anchored placement. Its advantage over training without occluders is only 0.79 [0.23, 1.40]. A difference this small could change with another training seed, so we do not treat it as an established improvement.

![Results by severity. (a) Error in the total count, with 95% bootstrap bands. (b) Predicted over true count in the cells that are *not* covered, where 1 is ideal.](figures/paper_severity.png){width=6.4in}

**Table 3. MAE / RMSE by share of the image covered.**

| Covered | Independent (proposed) | Anchored | None |
|---|---|---|---|
| 0% | **15.48** / 25.65 | 25.23 / 40.84 | 16.28 / 28.41 |
| 10% | **16.85** / 28.29 | 28.11 / 48.66 | 25.15 / 40.00 |
| 20% | **17.75** / 32.15 | 32.99 / 57.28 | 32.88 / 51.77 |
| 30% | **20.81** / 41.37 | 37.89 / 67.04 | 45.27 / 68.94 |
| 40% | **23.12** / 38.70 | 46.16 / 75.50 | 54.12 / 73.18 |
| 50% | **25.91** / 45.10 | 53.01 / 83.47 | 63.00 / 84.92 |
| 60% | **28.03** / 46.71 | 61.35 / 92.30 | 73.75 / 94.36 |
| 70% | **37.28** / 59.19 | 72.75 / 104.50 | 86.94 / 111.70 |

## 5.2 Do the results match the analysis?

**Independent placement.** Section 3.2 predicts that predicted and true hidden people balance over all occluders. The calibration ratio is 0.88 rather than 1. However, this model also undercounts on unmodified images, where it predicts 0.89 of the true total. It is therefore about as well calibrated behind occluders as it is in plain view. The remaining gap looks like general undercounting, not an occlusion effect.

**Anchored placement.** Section 3.3 predicts roughly one extra person per occluder. Behind occluders that hide nobody, this model reports 1.13 people. The agreement should be read with care, because the analysis considers one occluder per image and training used several.

**Table 4. Mean predicted count behind single occluders, grouped by the true hidden count.**

| True count | Cases | Mean true count | Independent (proposed) | Anchored | None |
|---|---|---|---|---|---|
| 0 | 439 | 0.00 | 0.22 | 1.13 | 0.03 |
| 1 | 174 | 1.00 | 1.34 | 3.27 | 0.06 |
| 2–3 | 163 | 2.44 | 2.63 | 4.69 | 0.09 |
| 4–7 | 102 | 5.22 | 4.81 | 7.05 | 0.12 |
| 8 or more | 70 | 17.17 | 11.02 | 13.14 | 0.21 |

Figure 3 shows a typical case of each kind. Table 4 shows that the proposed model adapts to the scene instead of adding a fixed number. It also shows the limit of the approach. Where 8 or more people are hidden, it recovers fewer than two thirds of them. An expected value will always miss unusually dense groups, and some of the shortfall may come from the short training.

![Predicted density for two test cases. Red outlines mark the occluded cells and are drawn for the reader only; the networks never receive them. Each case is the one with the median image count in its group: occluders hiding 4 to 7 people (top) and occluders hiding nobody (bottom).](figures/paper_examples.png){width=6.6in}

## 5.3 An unexpected effect on visible people

Anchored training also harmed counting in areas that were *not* covered. Its predicted share of the people in uncovered cells fell from 0.80 on unmodified images to 0.32 at 70% coverage (Figure 2b). The other two models stayed between 0.88 and 0.93. This explains how the anchored model can over-predict behind single occluders and still undercount the image as a whole.

A possible reason is that person-centred occluders remove most people from view. The network may then learn that few people remain visible in a heavily covered image. We noticed this pattern after seeing the results and have not tested the explanation.

## 5.4 Crowded scenes

People also hide one another, and this natural occlusion is already present in the unmodified images. We do not have labels for it, so we use crowding as a rough stand-in.

**Table 5. MAE on unmodified images, by quarter of the test set.**

| People in image | Images | Independent (proposed) | Anchored | None |
|---|---|---|---|---|
| 9–54 | 79 | 4.71 | 5.57 | **4.17** |
| 55–93 | 82 | 8.73 | 11.30 | **8.36** |
| 94–167 | 77 | 15.25 | 23.85 | **14.46** |
| 170–539 | 78 | **33.72** | 61.13 | 38.66 |

In the most crowded quarter, independent placement reduces error by 4.93 [3.12, 6.78] compared with no occluders. In the least crowded quarter it is worse by 0.54 [0.32, 0.77], and the two middle quarters show no clear difference. This is consistent with better handling of mutual occlusion, but it does not prove it, because crowded images also differ in scale and viewpoint. This analysis was also chosen after the main results were known.

# 6. Limitations

- **One seed.** Each model was trained once. The intervals do not cover variation between training runs, so small differences may not repeat.
- **Short training.** Ten CPU epochs leave all three models undercounting. The best error on unmodified images, 15.48, is well behind published results such as 7.4 for DM-Count \[5\]. The anchored model, whose occluded crops hide the most people, may gain more from longer training than the others.
- **Artificial occluders.** The test occluders have new shapes, but they are drawn by a program and placed independently of the labels, as in the proposed training. This favours our method. Real obstacles are related to where people stand, and for some, such as umbrellas, the object really does indicate a person.
- **Natural occlusion is not measured directly.** That requires occlusion labels such as those in JHU-CROWD++ \[21\]. Fully hidden people are also missing from most annotations.
- **One dataset of moderate density.** Results may differ in extremely dense scenes.
- **Amount of hiding is not matched.** At equal coverage, anchored occluders hide more people (Figure 1). Our comparison therefore includes this side effect of anchoring along with the information leak. Matching the number of hidden people would separate the two.

# 7. Conclusion

Pasting occluders onto training images can teach a crowd counter to allow for hidden people, but the placement rule matters. Centring occluders on people taught our network that an occluder means a person. Placing them without looking at the labels gave about half the error on occluded images and about one fifth as many invented people, with no loss of accuracy on unmodified images overall. The change adds no parameters and no cost at test time.

The next steps are repeated seeds, full-length training, denser datasets and a test on naturally occluded people. Until then, we suggest that any study training with artificial occluders should state how they are placed, and should report recovered and invented people separately.

# Declarations

**Code and data availability.** Code, per-image predictions and the script that produces the results in Tables 2 to 5 are available at [repository link]. ShanghaiTech is a public dataset and must be obtained from its providers.

**Use of generative AI.** Claude (Anthropic) was used to write and run the experiment code, to analyse the results and to draft this manuscript. The authors [reviewed and edited the content and take full responsibility for it: confirm before submission].

**Ethics.** The study uses only an existing public dataset. The model outputs density maps and counts, and it does not identify individuals. Counting systems can nonetheless be used for surveillance, so their use should follow local law and be open to scrutiny.

**Funding and competing interests.** [To be completed by the authors.]

# References

\[1\] Y. Zhang, D. Zhou, S. Chen, S. Gao, and Y. Ma, "Single-Image Crowd Counting via Multi-Column Convolutional Neural Network," *CVPR 2016*, doi: [10.1109/CVPR.2016.70](https://doi.org/10.1109/CVPR.2016.70).

\[2\] Y. Li, X. Zhang, and D. Chen, "CSRNet: Dilated Convolutional Neural Networks for Understanding the Highly Congested Scenes," *CVPR 2018*, pp. 1091-1100, doi: [10.1109/CVPR.2018.00120](https://doi.org/10.1109/CVPR.2018.00120).

\[3\] S. H. Arib, R. Akter, A. M. Chowdhury, M. J. A. Sourov, and M. M. Hasan, "Beyond Visible Evidence: Open-World Amodal Counting Under Spatial Occlusion," *arXiv 2025, revised 2026*. [arXiv:2511.12702](https://arxiv.org/abs/2511.12702).

\[4\] Z. Ma, X. Wei, X. Hong, and Y. Gong, "Bayesian Loss for Crowd Count Estimation with Point Supervision," *ICCV 2019*, doi: [10.1109/ICCV.2019.00624](https://doi.org/10.1109/ICCV.2019.00624).

\[5\] B. Wang, H. Liu, D. Samaras, and M. Hoai, "Distribution Matching for Crowd Counting," *NeurIPS 2020*. [arXiv:2009.13077](https://arxiv.org/abs/2009.13077).

\[6\] Y. Tian, X. Chu, and H. Wang, "CCTrans: Simplifying and Improving Crowd Counting with Transformer," *arXiv 2021*. [arXiv:2109.14483](https://arxiv.org/abs/2109.14483).

\[7\] H. Lin, Z. Ma, R. Ji, Y. Wang, and X. Hong, "Boosting Crowd Counting via Multifaceted Attention," *CVPR 2022*, doi: [10.1109/CVPR52688.2022.01901](https://doi.org/10.1109/CVPR52688.2022.01901).

\[8\] C. Liu, H. Lu, Z. Cao, and T. Liu, "Point-Query Quadtree for Crowd Counting, Localization, and More," *ICCV 2023*, doi: [10.1109/ICCV51070.2023.00161](https://doi.org/10.1109/ICCV51070.2023.00161).

\[9\] K. J. Almalki, B. Choi, Y. Chen, and S. Song, "Characterizing Scattered Occlusions for Effective Dense-Mode Crowd Counting," *ICCV Workshops 2021*, doi: [10.1109/ICCVW54120.2021.00428](https://doi.org/10.1109/ICCVW54120.2021.00428).

\[10\] Y. Qian, X. Hong, Z. Guo, O. Arandjelović, and C. R. Donovan, "Semi-Supervised Crowd Counting with Contextual Modeling: Facilitating Holistic Understanding of Crowd Scenes," *IEEE TCSVT 2024*, vol. 34, no. 9, pp. 8230-8241, doi: [10.1109/TCSVT.2024.3392500](https://doi.org/10.1109/TCSVT.2024.3392500).

\[11\] M. Liu, S. Wang, J. Song, X. Zhang, and S. Fan, "MMNet: multi-scale VSSM and masked image reconstruction network for robust crowd counting," *Multimedia Systems 2026*, vol. 32, no. 9, doi: [10.1007/s00530-026-02663-6](https://doi.org/10.1007/s00530-026-02663-6).

\[12\] G. Xu, J. Yin, R. Zhang, Y. Dang, F. Zhou, and B. Yu, "L2HCount: Generalizing Crowd Counting from Low to High Crowd Density via Density Simulation," *arXiv 2025*. [arXiv:2503.12935](https://arxiv.org/abs/2503.12935).

\[13\] S. M. Hasan and L. Peng, "CrowdCC: Jointly Benchmarking Corruption Robustness and Deployment Quantization in Crowd Counting," *arXiv 2026 (listed for WACV 2027)*. [arXiv:2610.36340](https://arxiv.org/abs/2610.36340).

\[14\] A. Pothiraj, E. Stengel-Eskin, J. Cho, and M. Bansal, "CAPTURe: Evaluating Spatial Reasoning in Vision Language Models via Occluded Object Counting," *ICCV 2025*, doi: [10.1109/ICCV51701.2025.00750](https://doi.org/10.1109/ICCV51701.2025.00750).

\[15\] R. Long et al., "Embodied Crowd Counting," *NeurIPS 2025*. [arXiv:2503.08367](https://arxiv.org/abs/2503.08367).

\[16\] Z. Zhong, L. Zheng, G. Kang, S. Li, and Y. Yang, "Random Erasing Data Augmentation," *AAAI 2020*. [arXiv:1708.04896](https://arxiv.org/abs/1708.04896).

\[17\] L. Hoyer, D. Dai, H. Wang, and L. V. Gool, "MIC: Masked Image Consistency for Context-Enhanced Domain Adaptation," *CVPR 2023*, doi: [10.1109/CVPR52729.2023.01128](https://doi.org/10.1109/CVPR52729.2023.01128).

\[18\] Z. Liu, H. Mao, C. Wu, C. Feichtenhofer, T. Darrell, and S. Xie, "A ConvNet for the 2020s," *CVPR 2022*. [arXiv:2201.03545](https://arxiv.org/abs/2201.03545).

\[19\] T. Lin, P. Dollár, R. Girshick, K. He, B. Hariharan, and S. Belongie, "Feature Pyramid Networks for Object Detection," *CVPR 2017*. [arXiv:1612.03144](https://arxiv.org/abs/1612.03144).

\[20\] I. Loshchilov and F. Hutter, "Decoupled Weight Decay Regularization," *ICLR 2019*. [arXiv:1711.05101](https://arxiv.org/abs/1711.05101).

\[21\] V. A. Sindagi, R. Yasarla, and V. M. Patel, "JHU-CROWD++: Large-Scale Crowd Counting Dataset and A Benchmark Method," *IEEE TPAMI 2020 (early access)*, doi: [10.1109/TPAMI.2020.3035969](https://doi.org/10.1109/TPAMI.2020.3035969).
