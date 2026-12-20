# Which quarter-second changed the most?

[Experiment](https://ephemeral6.github.io/OpenSciLang/gw170817.html?lang=en) · [中文实验](https://ephemeral6.github.io/OpenSciLang/zh/gw170817.html) · [English agent task](../../prompts/gw170817-en.txt) · [中文独立任务](../../prompts/gw170817-zh.txt)

**Teaching goal.** Test whether a claim about a short recording survives a change of spectral window. This exercise assumes some familiarity with the discrete Fourier transform. In pairs, let one reader pick the statistic and a control before looking at the plot. Ask the other to break the inference by changing one analysis choice. Keep a copy of both answers. The source-only tasks allow other interpretations, so review the evidence by hand.

**教学目标。** 检验基于短信号的判断能否经受窗函数的改变。适合学过离散傅里叶变换的学生。两人一组，一人看图前写下统计量和对照，另一人试着只改一项分析选择来推翻判断。保留首答，独立核对原文、模型、对照和推断范围。开放题允许不同选题。

## Replay

Download [replay.py](replay.py) and [slices.json](slices.json) together. With Python 3.11+ and NumPy, run the first command in this directory. The script makes no network requests. To check the extraction, put the four **4 kHz HDF5** files from [v1](https://gwosc.org/eventapi/html/O1_O2-Preliminary/GW170817/v1/) and [v2](https://gwosc.org/eventapi/html/O1_O2-Preliminary/GW170817/v2/) for H1 and L1 in a folder named `data` with their original names. The second and third commands also require h5py. Allow about 370 MB for the four originals.

把前两个文件下载到同一目录，使用 Python 3.11+ 与 NumPy 运行第一行，无需联网。核验原始文件时，从上面的两个发布页分别下载 H1、L1 的 4 kHz HDF5，保留文件名放入 `data` 文件夹，另需 h5py。第二行逐项核对四个文件的 SHA-256、28,672 个应变值和质量掩码。第三行导出到一个新文件。

```sh
python replay.py
python replay.py --source data
python replay.py --source data --export fresh.json
```

The [browser](../../web/experiments/gw170817-model.js) evaluates the relevant Fourier sums directly. Python independently uses NumPy’s real FFT. Both compute the center mean square divided by the **largest** of the six shifted values. Values in each output row follow the offsets −16, −8, −4, 0, 4, 8, 16 seconds.

| Site and preprocessing | Flat | sin² | sin⁴ |
| --- | ---: | ---: | ---: |
| Livingston L1 | 0.745274 | 103,152 | 252,765 |
| L1 with endpoint line removed | 30.1472 | 139,988 | 252,641 |
| Hanford H1 | 0.057509 | 0.669417 | 0.572347 |
| H1 with endpoint line removed | 0.830464 | 0.682886 | 0.572362 |

## Model

1. Follow [GWOSC’s event notes](https://gwosc.org/events/GW170817/). Use the nearest sample to GPS 1187008881.389. The 4,096 Hz files start at GPS 1187006834 and 1187007040. Equal indices are 843,776 samples apart in time. For each shift, start at index 1,081 within its GPS second and take 1,024 samples. The nearest sample is at local index 512. The two detectors are compared separately. We make no inter-site arrival-time fit.
2. Form the difference in dimensionless strain between v1 and v2. Optionally subtract the straight line joining the first and last values of that difference. Subtract the resulting segment mean. Multiply sample n by 1, sin²(πn/N) or sin⁴(πn/N), with n from 0 through N−1 and N = 1,024.
3. For the unnormalized forward DFT X of this weighted sequence and the weights w, compute `2 sum(|X[k]|², k=20…39) / (N sum(w²))`. Bins are 4 Hz apart. This is band mean square in strain squared over 80 ≤ f < 160 Hz. Computing the two powers separately and subtracting would lose the cross term. GWOSC warns of excess low-frequency noise below 20 Hz in the cleaned release. A finite cut can leak such power into the band of interest.
4. The flat L1 statistic ranks the −4 s control above the center. A discontinuity at the periodic join can contribute power to many bins. Changing the taper or removing the endpoint line reverses the comparison. Both operations also change the interior weights or values. These controls demonstrate sensitivity, without identifying a unique cause.

This extends [@UknownPerson’s station comparison, #406](https://github.com/Ephemeral6/OpenSciLang/pull/406). The sin⁴ column without line removal reproduces that observation from GWOSC. The other windows, endpoint intervention and literal gate test are follow-ups. The chosen statistic and controls are project analyses. They do not reproduce the detection pipeline.

## What can the samples rule out?

[Abbott et al. (2017), Section II and Figure 2](https://arxiv.org/pdf/1710.05832#page=3) describe separate procedures for searching and parameter estimation. If v2 L1 were literally the result of multiplying v1 by the documented search gate, all samples in its inner ±0.1 s would equal zero. Check **unfiltered release values** at indices 103 through 921 of the central segment. All 819 are nonzero. This rules out that proposed equivalence. The figure’s wavelet model cannot be recovered by simply taking the version difference. Other noise components were removed at both detectors.

Each slice lies inside one second of the [quality mask](https://gwosc.org/techdetails/). L1 at the center passes CBC_CAT2 but fails BURST_CAT2 in both releases. We retain it to study an instrumental artifact. The shifts are local comparisons, may contain signal and are insufficient for statistical significance. The diagnostic cannot establish signal preservation or refute the merger.

**结论边界。** L1 在矩形窗下最强的是提前四秒的对照。改用 sin⁴ 窗或减去端点连线，中心窗都会反超。门芯 819 个非零样本反驳了清理版等于原版直接乘搜索门函数的猜想。两个台站都做了其他降噪，不能把版本差解释成论文中的小波模型。L1 中心窗未通过 BURST_CAT2，仅供诊断。这里没有复现探测流程，也不能评估信号保真度或发现显著性。

## Credits

The [GW170817 data release](https://doi.org/10.7935/K5B8566F) is from the LIGO Scientific Collaboration and Virgo Collaboration via the [Gravitational Wave Open Science Center](https://gwosc.org/acknowledgement/), operated for LIGO, Virgo and KAGRA. See R. Abbott et al., [SoftwareX 13, 100658 (2021)](https://doi.org/10.1016/j.softx.2021.100658). We selected short intervals, aligned their start times and converted the strain values and quality masks to JSON. The excerpts in `slices.json` retain [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The OpenSciLang software uses [Apache-2.0](../../LICENSE).

We acknowledge the US National Science Foundation and LIGO Laboratory at Caltech and MIT, STFC, the Max Planck Society, Niedersachsen and the Australian Research Council. Support for Virgo includes EGO, CNRS, INFN, Nikhef and their international partners. KAGRA receives support from MEXT and JSPS in Japan, NRF and MSIT in Korea, and Academia Sinica and NSTC in Taiwan. The experiment and interpretation are the authors’ own.
