"""Build four standalone classroom pages. Student files contain only the exercise."""
import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
LESSON = ROOT / "lesson"
SITE = "https://ephemeral6.github.io/OpenSciLang/"
DOI = "10.3390/axioms12040348"
SOURCE = ROOT / "audits" / "transit-metrics"


def activity(t, matrix):
    tn, fp, fn, tp = (matrix[k] for k in ("tn", "fp", "fn", "tp"))
    n = tn + fp + fn + tp
    questions = [
        (2, 2, t("Recalculate", "复算"),
         t("Calculate accuracy and TSS from Figure 9. Show the denominators and compare each result with the reported value.",
           "用图 9 的计数算出准确率和 TSS。写明各自的分母，逐项对照论文。")),
        (4, 3, t("Test every allocation", "检验所有分配"),
         t("Keep both actual row totals fixed. How many errors can display as 99.02% accuracy? Can any split between FP and FN also give TSS 0.97? Prove your answer with a bound.",
           "保持两个实际类别的总数不变。准确率显示为 99.02% 时，错误总数的范围是多少？是否有一种误报与漏报的分配，使 TSS 同时显示为 0.97？用界限证明。")),
        (2, 2, t("Design a control", "构造对照"),
         t("Keep 300,000 curves but choose new class sizes and errors. Give four integer counts that produce both reported values exactly, or prove that none exist.",
           "总数仍为 300,000，可重选类别人数和错误分配。给出四个整数计数，使两项指标精确等于报告值，或证明这样的表不存在。")),
        (2, 2, t("Write the verdict", "界定结论"),
         t("State what the evidence establishes. Name one assumption you would check with the authors and the evidence you would request.",
           "写出证据能支持的结论。列出一个需要向作者核实的假设，以及你希望查阅的材料。")),
    ]
    sections = []
    for i, (points, lines, title, task) in enumerate(questions, 1):
        sections.append(f"""<section class="question">
  <h2><span>0{i}</span> <label for="q{i}">{title}</label><small>{points} {t("pts", "分")}</small></h2>
  <p>{task}</p>
  <textarea id="q{i}" rows="{lines}" aria-describedby="privacy" autocomplete="off" spellcheck="false"></textarea>
  <div class="writing" aria-hidden="true" style="--lines:{lines}">{"<i></i>" * lines}</div>
</section>""")
    return f"""
<p class="lead">{t("A planet detector classified", "行星检测器对")} <b>{n:,}</b> {t("simulated light curves. The paper reports", "条模拟光变曲线进行了分类。论文报告的准确率为")} <b>{matrix["accuracy_pct"]}%</b>{t(" accuracy and a true skill statistic (TSS) of ", "，真技能统计量（TSS）为 ")}<b>{matrix["tss"]}</b>{t(".", "。")}</p>
<div class="evidence">
  <table>
    <caption>{t("Figure 9  /  Counts by transit label", "图 9  /  凌日信号分类计数")}</caption>
    <thead><tr><th scope="col">{t("Actual", "实际类别")}</th><th scope="col">{t("Predict no", "预测无")}</th><th scope="col">{t("Predict yes", "预测有")}</th></tr></thead>
    <tbody>
      <tr><th scope="row">{t("No transit", "无凌日")}</th><td><small>TN</small> {tn:,}</td><td><small>FP</small> {fp:,}</td></tr>
      <tr><th scope="row">{t("Transit", "有凌日")}</th><td><small>FN</small> {fn:,}</td><td><small>TP</small> {tp:,}</td></tr>
    </tbody>
  </table>
  <div class="math">
    <h2>{t("A transit is positive", "有凌日为阳性")}</h2>
    <p>P = TP + FN &nbsp; &nbsp; Q = TN + FP</p>
    <p>{t("Accuracy", "准确率")} (%) = 100 × (TP + TN) / (P + Q)</p>
    <p>TSS = TP / P − FP / Q</p>
  </div>
</div>
<p class="rule"><b>{t("Rules.", "规则")}</b> &nbsp; {t("Use one unweighted table and one threshold. Both classes must be present. Round each final value to the nearest hundredth in the units shown. Allow either choice at an exact tie.",
"使用同一张等权计数表和同一阈值，两类都要有样本。准确率先化为百分数。两项指标均仅在最后一步就近舍入到两位小数，恰在中点时允许向任一侧取舍。")}</p>
<p class="screen" id="privacy">{t("Type here or print a blank copy. Your work stays in this tab. Save your answers before leaving or switching languages.",
"可在线填写，也可打印空白卷。内容仅留在本页，离开或切换语言前请保存答案。")}</p>
{chr(10).join(sections)}"""


def guide(t, lang, matrix):
    qr = b64encode((LESSON / f"join-{lang}.png").read_bytes()).decode("ascii")
    control = json.loads((SOURCE / "control.json").read_text(encoding="utf-8"))
    tn, fp, fn, tp = (matrix[k] for k in ("tn", "fp", "fn", "tp"))
    p, q = tp + fn, tn + fp
    n = p + q
    url = SITE + f"lesson/transit-{lang}.html"
    lab = SITE + ("zh/metrics.html" if lang == "zh" else "metrics.html?lang=en")
    return f"""
<div class="assign">
  <div>
    <h2>{t("Give students the worksheet first", "先发学生练习")}</h2>
    <p>{t("Pairs need a calculator. Have one student defend the scores while the other looks for a bound. Swap roles for the control.",
      "两人一组，备好计算器。一人尝试让两个指标同时成立，另一人寻找界限。构造对照时交换角色。")}</p>
    <a id="student" href="{url}">{url.removeprefix("https://")}</a>
  </div>
  <a href="{url}"><img width="135" height="135" src="data:image/png;base64,{qr}" alt="{t("Scan to open the student worksheet", "扫码打开学生练习")}"></a>
</div>
<div class="screen resources">
  <button id="copy" type="button" hidden>{t("Copy student link", "复制学生链接")}</button>
  <a href="transit-{lang}.pdf" download>{t("Student PDF", "学生版 PDF")}</a>
  <a href="{lab}">{t("Project the experiment", "投屏演示实验")} ↗</a>
  <span role="status" id="note"></span>
</div>
<section>
  <h2><span>01</span> {t("Check the denominators", "核对分母")}<small>{t("4 min  /  2 pts", "4 分钟  /  2 分")}</small></h2>
  <p>{t("One point per calculation. Use actual row totals. Keep the two TSS fractions unrounded until subtraction.",
     "每项计算各 1 分。分母要用实际类别总数，TSS 中的两个分数相减前不能先舍入。")}</p>
  <div class="steps">
    <p>{t("Accuracy", "准确率")} = 100 × ({tp:,} + {tn:,}) / {n:,} ≈ <b>{100 * (tp + tn) / n:.6f}%</b> → 99.02%</p>
    <p>TSS = {tp:,} / {p:,} − {fp:,} / {q:,} ≈ <b>{tp / p - fp / q:.9f}</b> → 0.98</p>
  </div>
</section>
<section>
  <h2><span>02</span> {t("Rule out every error split", "排除所有错误分配")}<small>{t("8 min  /  4 pts", "8 分钟  /  4 分")}</small></h2>
  <p>{t("Award one point for each step. Ask which class loses more skill per extra error.",
     "以下四步各 1 分。可追问，多错一个样本时，哪一类让 TSS 降得更多？")}</p>
  <ol>
    <li>{t("Allow both rounding ties. Accuracy lies in [99.015%, 99.025%] and TSS in [0.965, 0.975].",
      "两个中点都计入。准确率须落在 [99.015%, 99.025%]，TSS 须落在 [0.965, 0.975]。")}</li>
    <li>{t("Convert accuracy to an integer error count.", "由准确率反推整数错误总数。")} 2,925 ≤ E = FN + FP ≤ 2,955.</li>
    <li>{t("Each error reduces TSS by at most 1/149,773. Use the smaller actual class as the denominator.",
       "每个错误让 TSS 至多下降 1/149,773，分母取人数较少的实际类别。")}</li>
    <li>TSS = 1 − FN/P − FP/Q ≥ 1 − 2,955/149,773 ≈ <b>0.980270 &gt; 0.975</b>.</li>
  </ol>
  <p>{t("The bound is attained with 2,955 false positives and no misses. Recomputing just the printed table earns no proof credit.",
    "误报 2,955 个且没有漏报时取到下界。只重算原表不能取得全称证明的分数。")}</p>
</section>
<section>
  <h2><span>03</span> {t("Build a synthetic control", "构造合成对照")}<small>{t("5 min  /  2 pts", "5 分钟  /  2 分")}</small></h2>
  <p>{t("One point for a valid table and one for checking both exact scores. Accept other solutions.",
    "有效的计数表得 1 分，两项指标均精确核对再得 1 分。接受其他可行解。")}</p>
  <div class="steps">
    <p>TN = {control["tn"]:,} &nbsp; FP = {control["fp"]:,} &nbsp; FN = {control["fn"]:,} &nbsp; TP = {control["tp"]:,}</p>
    <p>100 × (1 − 2,940/300,000) = <b>99.02</b> &nbsp; · &nbsp; TSS = 1 − 2,940/98,000 = <b>0.97</b></p>
  </div>
</section>
<section>
  <h2><span>04</span> {t("Keep the conclusion narrow", "明确结论边界")}<small>{t("3 min  /  2 pts", "3 分钟  /  2 分")}</small></h2>
  <p>{t("Give one point for limiting the incompatibility to these row totals and assumptions. Give one for a specific request, such as counts at each threshold or per-run tables to check averaging. The discrepancy alone cannot identify its cause.",
    "指出不相容结论依赖原表类别人数和计算假设，得 1 分。提出可核实的材料要求再得 1 分，例如索取各阈值的计数或各次运行的表格以核查平均方式。仅凭差异无法确定成因。")}</p>
</section>
<div class="rule">
  <p><b>{t("Extension.", "加问")}</b> &nbsp; {t("How large can the smaller class be? TSS ≤ 0.975 requires 0.025 ≤ E/min(P,Q), so its size is at most 118,200. Put all 2,955 errors there. Accuracy is 99.015% and TSS is 0.975.",
    "较小类别最多有多少个样本？TSS ≤ 0.975 要求 0.025 ≤ E/min(P,Q)，上限为 118,200。把 2,955 个错误全放在该类，准确率恰为 99.015%，TSS 恰为 0.975。")}</p>
  <p>{t("These ties must round in opposite directions. With half-up rounding, TSS must be strictly below 0.975. Try 118,199 instead, with the same errors.",
    "两个中点需要分别向上、向下舍入。若统一用四舍五入，TSS 必须严格小于 0.975。可让学生保持错误数不变，把较小类别改成 118,199 再算。")}</p>
</div>"""


def page(lang, teacher):
    def t(en, zh):
        return zh if lang == "zh" else en
    sheet = "guide" if teacher else "transit"
    other = t("zh", "en")
    title = (t("Where do the scores disagree?", "两个指标在哪里对不上？") if teacher
             else t("Can both scores come from one table?", "同一张表能得到这两个指标吗？"))
    role = t("Teacher guide", "教师讲义") if teacher else t("Student worksheet", "学生练习")
    url = SITE + f"lesson/{sheet}-{lang}.html"
    home = "https://github.com/Ephemeral6/OpenSciLang" if teacher else url
    description = (t("A 20-minute lesson with a QR link to the student worksheet, four worked checks and a 10-point rubric.",
                     "20 分钟课堂讲义，包含学生练习二维码、四步推导和 10 分制评分标准。") if teacher
                   else t("Test two scores from a planet detection paper. Recompute the scores, prove a bound and build your own example.",
                          "用一篇行星检测论文的分类表核算两项指标，证明界限并设计自己的对照。"))
    matrix = json.loads((SOURCE / "figure9.json").read_text(encoding="utf-8"))
    content = guide(t, lang, matrix) if teacher else activity(t, matrix)
    save = "" if teacher else '<button type="button" id="save" hidden>' + t("Save answers", "保存答案") + '</button>'
    style = (TOOLS / "lesson.css").read_text(encoding="utf-8").strip()
    script = (TOOLS / ("lesson_guide.js" if teacher else "lesson_student.js")).read_text(encoding="utf-8").strip()
    return f"""<!doctype html>
<!-- Generated by tools/transit_lesson.py -->
<html lang="{t("en", "zh-CN")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{escape(title)} · {role} · OpenSciLang</title>
<meta name="description" content="{escape(description)}">
<meta property="og:title" content="{escape(title)} · {role}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="article">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{SITE}lesson/{sheet}-en.html">
<link rel="alternate" hreflang="zh-CN" href="{SITE}lesson/{sheet}-zh.html">
<style>
{style}
</style>
</head>
<body class="{sheet}">
<nav class="screen" aria-label="{t("Worksheet tools", "讲义工具")}">
  <a lang="{t("zh-CN", "en")}" href="{sheet}-{other}.html">{t("中文", "English")}</a>
  <a href="{sheet}-{lang}.pdf" download>{t("Blank PDF" if not teacher else "Guide PDF", "空白卷 PDF" if not teacher else "教师版 PDF")}</a>
  <button id="print" type="button" hidden>{t("Print", "打印")}</button>
{save}
</nav>
<main>
  <header>
    <b><a href="{home}">OpenSciLang</a></b>
    <svg viewBox="0 0 120 26" width="120" height="26" aria-hidden="true">
      <path d="M0 6H27C38 6 33 20 44 20H76C87 20 82 6 93 6H120" fill="none" stroke="currentColor" stroke-width="2"/>
      <circle cx="60" cy="7" r="6" fill="#ba491c"/><circle cx="63" cy="7" r="2.6" fill="#112e28"/>
    </svg>
    <span>{role} &nbsp; / &nbsp; {t("20 min", "20 分钟")}</span>
  </header>
  <h1>{title}</h1>
{content}
  <footer>
    <a href="https://doi.org/{DOI}">Iglesias Álvarez et al. (2023) · <i>Axioms</i> 12, 348 · {t("Fig. 9 and Eq. (12)", "图 9 与式（12）")} · DOI {DOI}</a>
    <strong>{t("10 pts", "10 分")}</strong>
  </footer>
</main>
<script>
document.getElementById("print").hidden = false;
document.getElementById("print").onclick = () => window.print();
{script}
</script>
</body>
</html>
"""


def outputs():
    for lang in ("en", "zh"):
        for teacher in (False, True):
            name = f'{"guide" if teacher else "transit"}-{lang}.html'
            yield LESSON / name, page(lang, teacher)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, data in outputs():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != data:
                raise SystemExit(f"Refresh {path.name} using python tools/transit_lesson.py")
        else:
            path.write_text(data, encoding="utf-8", newline="\n")
