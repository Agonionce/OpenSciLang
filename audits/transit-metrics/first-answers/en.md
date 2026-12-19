# English first answer

[Task](../../../prompts/paper-en.txt) · [Run conditions and review](README.md)

---

**Verdict.** Equation (11) cannot produce the reported test loss of 0.03. Correcting its overall sign alone still fails. Conventional binary cross-entropy can reproduce both headline metrics on synthetic predictions. The training implementation remains unverified.

**Source and authors’ claim.** Iglesias Álvarez et al., *Axioms* 12(4), 348 (2023), [§§2.3–3](https://doi.org/10.3390/axioms12040348), describe 300,000 approximately balanced synthetic test light curves, identify Equation (11) as binary cross-entropy, and report 99.02% accuracy and 0.03 loss after Figure 9. I checked [PDF v4, pp. 10–11](https://digibuo.uniovi.es/dspace/bitstream/handle/10651/69430/axioms-12-00348-v4.pdf?isAllowed=y&sequence=1#page=10) against the publisher’s HTML. Both show the same signs and values. [Version notes](https://www.mdpi.com/2075-1680/12/4/348/notes) date the updated PDF to 24 April 2023 and the latest HTML update to 25 August 2026. The direct publisher PDF was inaccessible. I used the university’s copy.

**Reconstruction.** Each curve has label $y\in\{0,1\}$, with 1 denoting a transit, and predicted transit probability $0<p<1$. I use natural logs, giving loss in nats per curve. There is no initial condition. Endpoints require limits or clipping. I assume the mean covers both terms, although the printed summation lacks grouping. For one observation this ambiguity disappears.

$$
s(y,p)=y\ln p+(1+y)\ln(1-p).
$$

Both logarithms are negative and $1+y>0$. Consequently every finite sample mean is negative. Rounding cannot yield positive 0.03.

**Change one assumption.** Suppose only an overall minus sign was omitted. For positive examples the resulting loss is $-\ln[p(1-p)^2]$. Differentiation gives a maximum of $4/27$ for the product at $p=1/3$. Negative examples contribute nonnegative loss. With equal classes, mean loss therefore exceeds or equals $\tfrac12\ln(27/4)=0.95477$. This attempted repair fails.

**Independent control, synthetic predictions.** Conventional Bernoulli cross-entropy is $-\ln q$, where $q$ is the probability assigned to the true class. In each class of 150,000, assign $q=0.979$ to 148,530 curves and $q=0.4$ to 1,470. At threshold 0.5, accuracy is $297060/300000=99.02\%$, and

$$
-0.9902\ln(0.979)-0.0098\ln(0.4)=0.0299953.
$$

The discrepancy concerns the printed equation. The control establishes numerical compatibility only. Verifying the reported experiment requires the actual loss configuration, labels, and predicted probabilities.
