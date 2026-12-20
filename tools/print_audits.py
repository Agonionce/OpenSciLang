"""Make printable HTML for the nine prompts. Optional dependency: qrcode."""
import argparse
from html import escape
from pathlib import Path

if __package__:
    from .paper_audits import ORIGIN, DIRECTORY, papers
else:
    from paper_audits import ORIGIN, DIRECTORY, papers


def qr(url):
    import qrcode
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    code.add_data(url)
    code.make(fit=True)
    matrix = code.get_matrix()
    side = len(matrix)
    # One vector path, with a full four-module quiet zone on every side.
    d = "".join(f"M{x} {y}h1v1h-1z" for y, line in enumerate(matrix)
                for x, value in enumerate(line) if value)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" aria-hidden="true">'
            f'<path d="{d}"/></svg>')


def handout(lang):
    zh = lang == "zh"

    def t(en, cn):
        return cn if zh else en

    address = ORIGIN + t("paper-audits.html?lang=en", "zh/paper-audits.html")
    title = t("Can your AI audit a paper?", "给 AI 一篇论文，它会查什么？")
    cells = []
    for paper in papers():
        n = paper["number"]
        topic = escape(paper["label"][lang])
        citation = escape(paper["citation"]).replace("Atmospheric Measurement Techniques", "Atmos. Meas. Tech.")
        citation = citation.replace(" · ", "<br>")
        url = f"{ORIGIN}{DIRECTORY}/{n}-{lang}.txt"
        cells.append(
            f'<a class="tile" href="{url}"><h2><span>{n}</span>{topic}</h2>'
            f'{qr(url)}<div>{citation}</div></a>')
    return f"""<!doctype html>
<html lang="{t('en','zh-CN')}">
<head>
<meta charset="utf-8">
<title>{title} · OpenSciLang</title>
<style>
@page {{size:A4 portrait;margin:0}}
* {{box-sizing:border-box}}
body {{width:210mm;margin:0 auto;padding:11mm 13mm 9mm;color:#17372f;
  font:11pt/1.38 Arial,"Microsoft YaHei","PingFang SC",sans-serif}}
a {{color:inherit;text-decoration:none}}
header,footer {{display:flex;align-items:center;justify-content:space-between}}
header {{border-bottom:.4mm solid;padding-bottom:2mm;font: bold 17pt Georgia,serif}}
header span,h2 span {{color:#a03814;font: bold 10pt Consolas,monospace;letter-spacing:.6pt}}
h1 {{font: bold 25pt/1.18 Georgia,"SimSun","Songti SC",serif;margin:4mm 0 2mm}}
p {{margin:0}}
main {{margin:5mm 0 4mm;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3mm}}
.tile {{height:62mm;display:flex;flex-direction:column;align-items:center;
  padding:3mm;border:.3mm solid #9caea4;border-radius:2mm;justify-content:space-between}}
h2 {{margin:0;display:flex;align-items:baseline;gap:2mm;font-size:11pt;line-height:1.3}}
svg {{width:36mm;height:36mm;display:block;flex:none}}
.tile div {{height:9mm;display:flex;align-items:center;text-align:center;color:#314c46;
  font-size:9pt;line-height:1.25;overflow-wrap:anywhere}}
section {{border-left:1mm solid #ac421d;padding:0 0 0 3mm}}
strong {{font-size:11.5pt}}
footer {{margin-top:5mm;border-top:.3mm solid #9caea4;padding-top:3mm;font-size:9.5pt}}
footer a {{text-decoration:underline;text-underline-offset:2px}}
</style>
</head>
<body>
<header><a href="{ORIGIN}">OpenSciLang</a><span>{t("L5 · NINE PAPER AUDITS", "L5 · 九篇论文独立审读")}</span></header>
<h1>{title}</h1>
<p>{t("Scan or click one code. Paste only the text it opens into a fresh chat. Check that the agent can read the linked paper. Save the first response before giving feedback.", "任选一题，扫码或点击方格。在新对话中只发送打开的纯文本题面，确认 Agent 能读到指定论文。先保存原始回答，再给反馈。")}</p>
<main>{"".join(cells)}</main>
<section><strong>{t("After the first reply", "保存首答后")}</strong>
<p>{t("Locate the claim. Reproduce one calculation. Change a single assumption and try to reverse the conclusion. An unresolved question is a valid outcome. Record any access failure separately.", "核对原文位置，复算关键一步。只改变一个假设，尝试推翻结论。证据不足可以保留判断。无法取得原文时，单独记录访问限制。")}</p></section>
<footer><a href="{address}">{t("Review and plain text", "评审入口与纯文本题面")} ↗</a>
<a href="https://github.com/Ephemeral6/OpenSciLang">github.com/Ephemeral6/OpenSciLang</a></footer>
</body></html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    for language in ("en", "zh"):
        (args.directory / f"nine-{language}.html").write_text(handout(language), encoding="utf-8")
