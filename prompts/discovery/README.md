# Nine papers for a blind review · 九篇论文独立审读

[Choose a paper](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [在线选题](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html) · [JSONL EN](tasks-en.jsonl) · [JSONL 中文](tasks-zh.jsonl)

Give the solver **one TXT link** or paste the text into a fresh session. The file contains the task and the source it names. Verify access to the paper. Save the first answer before opening other material. These public links do not restrict browsing.

只把一个 TXT 链接或对应的完整题面交给新会话。每份题面都附有指定版本的原文链接。先确认原文能否访问，保存首答后再查阅其他材料。公开链接无法限制 Agent 的浏览范围。

| # | Paper · 论文原文 | English | 中文 |
| --- | --- | --- | --- |
| 01 | [Bschorr & Raida · Acoustics (2020)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf) | [TXT 01](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/01-en.txt) | [题面 01](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/01-zh.txt) |
| 02 | [Seager & Mallén-Ornelas · astro-ph/0206228v1](https://arxiv.org/pdf/astro-ph/0206228v1) | [TXT 02](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/02-en.txt) | [题面 02](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/02-zh.txt) |
| 03 | [OPERA · 1109.4897v2](https://arxiv.org/pdf/1109.4897v2) | [TXT 03](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/03-en.txt) | [题面 03](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/03-zh.txt) |
| 04 | [Weisberg & Huang · 1606.02744v1](https://arxiv.org/pdf/1606.02744v1) | [TXT 04](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/04-en.txt) | [题面 04](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/04-zh.txt) |
| 05 | [Zhang et al. · ACP (2019)](https://acp.copernicus.org/articles/19/5005/2019/acp-19-5005-2019.pdf) | [TXT 05](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/05-en.txt) | [题面 05](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/05-zh.txt) |
| 06 | [Bedrikovetsky & Borazjani · Mathematics (2022)](https://www.mdpi.com/2227-7390/10/14/2455) | [TXT 06](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/06-en.txt) | [题面 06](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/06-zh.txt) |
| 07 | [Susanto, Pan & Devlin · Remote Sensing 11 (2019)](https://www.mdpi.com/2072-4292/11/1/5) | [TXT 07](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-en.txt) | [题面 07](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-zh.txt) |
| 08 | [Zhang et al. · Sensors (2020)](https://www.mdpi.com/1424-8220/20/5/1490) | [TXT 08](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/08-en.txt) | [题面 08](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/08-zh.txt) |
| 09 | [Uchiyama et al. · Atmospheric Measurement Techniques (2019)](https://amt.copernicus.org/articles/12/6465/2019/amt-12-6465-2019.pdf) | [TXT 09](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/09-en.txt) | [题面 09](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/09-zh.txt) |

Regenerate with `node tools/discovery-prompts.cjs` and then `python tools/localize_site.py` from the repository root. Run `node --test tests/research-field.test.js` to compare each file with the CLI.
