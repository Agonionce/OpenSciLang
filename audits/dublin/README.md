# Dublin Bay · Can one year fall while the fitted line rises?

[Try the experiment](https://ephemeral6.github.io/OpenSciLang/dublin.html?lang=en) · [中文实验](https://ephemeral6.github.io/OpenSciLang/zh/dublin.html) · [中文说明](#都柏林湾)

[@UknownPerson’s proposal #511](https://github.com/Ephemeral6/OpenSciLang/pull/511) prompted this independent check of Dublin station 432. The contributor disclosed AI assistance. Try the question before reading the derivation.

## Reproduce the calculation · 离线复算

Run [check.py](check.py) in this directory with Python 3.11+ and the standard library. The default uses four annual rows. `--source` also checks the local files linked below, including both CSV digests and the four PSMSL rows and flags. No downloads occur.

在本目录用 Python 3.11 或更新版本运行，无需第三方库。脚本默认只读内置的四年摘录。另可将下表链接的三个原始文件按原文件名存入 `data` 目录，用最后一条命令核对两份 CSV 的校验值及 PSMSL 的四行数据和标志。全程离线。

```sh
python check.py
python check.py --shift 199
python check.py --shift 244.75
python check.py --source data
```

| Source or calculation · 来源或计算 | 1976 | 1977 | 1978 | 1979 | 1978 − 1977 (mm) | Slope · 斜率 (mm/yr) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [PSMSL 432](https://psmsl.org/data/obtaining/rlr.annual.data/432.rlrdata) · MTL (mm RLR) | 6901 | 6952 | 6913 | 6923 | −39 | +2.7 |
| Mixed scales · 逆算混拼 (mm) | 2086 | 2137 | 2336 | 2346 | +199 | +97.9 |
| [Port Authority · 港务局](https://zenodo.org/records/6338475/files/port_authority_annual_dublin_mtl_mhw_mlw_1938_to_2001.csv?download=1) · MTL (mm LAT) | 2324.5 | 2375.5 | 2336.5 | 2345 | −39 | +2.25 |
| [Reconstruction · 重建](https://zenodo.org/records/6338475/files/a_newly_reconciled_Dublin_msl_1938_to_2016.csv?download=1) · MSL (m ODM) | −0.222969952 | −0.18056204 | −0.223571939 | −0.221295818 | −43.009899 | −3.7987497 |

## What changes the sign?

The [station history](https://psmsl.org/data/obtaining/stations/432.php) records a switch from Port Datum to lowest astronomical tide (LAT) on 1 January 1978. The [datum diagram](https://psmsl.org/data/obtaining/rlr.diagrams/432.php) gives the amounts to **add** for Revised Local Reference (RLR). Subtract 4815 mm before the switch and 4577 mm after it to simulate the two scales. The resulting +199 mm is an artifact of mixing them. The paper’s Poolbeg elevations imply a 236 mm gap and a station note says 230 mm. Those adjustments give −37 and −31 mm. Only the diagram’s 238 mm reproduces the published −39 mm. Correcting the RLR series a second time gives −277 mm.

For a **synthetic sensitivity test**, subtract *s* mm from the last two mixed values. The step is 199 − *s* mm. With equal weights and an intercept, the four-year slope uses weights (−3, −1, 1, 3)/10 per year. They sum to zero, so a common shift cancels. The last two weights sum to 0.4, giving a slope of 97.9 − 0.4*s* mm/yr. A negative step and positive slope require **199 < s < 244.75**. The step vanishes at the lower bound and the slope vanishes at the upper bound. This interval measures sensitivity to a hypothetical adjustment.

All four [flags](https://psmsl.org/data/obtaining/notes.php) are `N` and `010`. Station 432 reports mean tide level (MTL) without conversion to mean sea level (MSL) in this period. The archive already uses LAT. Average mean high and low water to recover MTL. Its 1977 and 1978 values differ by −39 mm, though the four RLR minus LAT offsets are 4576.5, 4576.5, 4576.5 and 4578 mm. The two sources may share observations.

For Ordnance Datum Malin (ODM, OSGM15), subtract 2599 mm from every LAT value. Multiply the separate reconstructed MSL series by 1000 to convert metres to millimetres. A constant offset cannot explain its additional 4.009899 mm drop. The source decimals describe file precision. These four years have no atmospheric correction and cannot establish a long-term trend or land velocity.

## 都柏林湾

本实验据 [@UknownPerson 的投稿 #511](https://github.com/Ephemeral6/OpenSciLang/pull/511) 独立复算。投稿者已披露使用 AI 辅助。都柏林港 1978 年起改用最低天文潮面 LAT。按[基准图](https://psmsl.org/data/obtaining/rlr.diagrams/432.php)从统一的 RLR 年值减回前段 4815、后段 4577 毫米，模拟两种标尺。直接混拼的 +199 毫米只是假象。论文所列标高之差为 236 毫米，[站注](https://psmsl.org/data/obtaining/stations/432.php)另记 230 毫米，分别得到 −37 和 −31 毫米。复现 RLR 年表须用两加数之差 238 毫米，得到 −39 毫米。对已统一的年值重复改正会得到 −277 毫米。

在**合成扰动**中，只给混拼序列的后两年减去 *s* 毫米。跨年差为 199 − *s* 毫米。等权、含截距的四点最小二乘斜率权重为 (−3, −1, 1, 3)/10，权重和为零，统一平移不改斜率。后两项权重和为 0.4，故斜率为 97.9 − 0.4*s* 毫米/年。跨年下降且斜率为正恰好要求 **199 < s < 244.75**。左端跨年差为零，右端斜率为零，均不计入。该区间用于检验计算对换尺的敏感性。

四年[标志](https://psmsl.org/data/obtaining/notes.php)均为 `N`、`010`，本站未把平均潮位 MTL 修正为平均海平面 MSL。港务局归档已统一到 LAT，用平均高潮位和平均低潮位的均值可复得 −39 毫米。两表可能同源，逐年差也非常数。LAT 整列减 2599 毫米得到马林高程基准 ODM 下的 MTL。另将重建 MSL 的米数乘 1000，其降幅多出 4.009899 毫米，无法用固定平移解释。小数位反映文件精度。四年数据未经大气改正，不能推出长期趋势或陆地垂直速度。

## Source distinctions · 资料与署名

- Permanent Service for Mean Sea Level (PSMSL), *Tide Gauge Data*, Dublin 432. Database extract 17 Dec 2026, station data last updated 15 Mar 2017. [Citation guidance · 引用说明](https://psmsl.org/data/obtaining/reference.php) · [Holgate et al. (2013)](https://doi.org/10.2112/JCOASTRES-D-12-00175.1). The archive licence below applies to the Zenodo data. PSMSL 年表另按站方指引引用。
- Shoari Nejad, McCarthy, Parnell, Thorne, Kelleher, Devoy & Greene (2021), [Dublin’s Corrected Mean Sea Level (1938–2016)](https://doi.org/10.5281/zenodo.6338475), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Four annual rows extracted, units converted and differences and slopes calculated here. 本页摘取四年数据，换算单位并计算差值和斜率。
- Shoari Nejad et al. (2022), [Ocean Science 18, 511–522, §§2–3](https://os.copernicus.org/articles/18/511/2022/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The paper discusses a 1976 change point. The [authors’ R script](https://github.com/Aminsn/Dublin-Bay-SLR/blob/7d405d3ade2831f96ccbfe111ec1b94e22603232/Code/Paper_codes.R#L538-L555) masks MTL after 1977 and subtracts 2.549 from the regression input. Its [input table](https://github.com/Aminsn/Dublin-Bay-SLR/blob/7d405d3ade2831f96ccbfe111ec1b94e22603232/Data/dub_ann_1938_to_2017.csv#L40-L43) gives 2.376 to 2.336 m (−40 mm). We use the Zenodo files and do not refit the model. 论文讨论的 1976 年变点与换尺不同。作者脚本将 1977 年后的 MTL 置缺，回归输入另减 2.549。其输入表的整毫米值给出 −40 毫米。本页只复核 Zenodo 归档值，未重拟合模型。
