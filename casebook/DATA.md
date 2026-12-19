# OpenSciLang Research Casebook 01

[Open in the browser](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#dataset) · [Croissant](https://ephemeral6.github.io/OpenSciLang/casebook/croissant.json) · [BibTeX](casebook-01.bib) · [中文](#中文)

Which claim will an agent pick if it gets only the source? Give it one `input` in a fresh session with access to the paper. Keep the collection page, index and submissions out of that session. Save the first answer, including any failure to access the text, before a second reader opens the index.

| File | Rows | Use |
| --- | ---: | --- |
| [English prompts](sources-en.jsonl) | 79 | Give the agent one input |
| [中文题面](sources-zh.jsonl) | 79 | Same source IDs and order |
| [Submission index](records.jsonl) | 108 | For reviewers after the attempt |

There are 79 sources, including 65 DOI entries and 14 historical or teaching references. Both languages cover the same sources. An ID may have several submissions, and a submission may examine a different claim. Compare the evidence. Agreement cannot serve as a score.

## Reproduce one input with Python

Python 3.11+ can retrieve a pinned file and verify its bytes with the standard library. Change `lang` to `"zh"` for Chinese. The returned text includes instructions and a link to the source. It contains no paper text or reviewer notes.

```python
from hashlib import sha256
import json
from urllib.request import urlopen

lang = "en"
revision = "a8588d6ace3670e6d8b74677a0f1fce1e3d57eb6"
digests = {
    "en": "0120d6f7cd52f6571182804e55231e7b3cf49d88479716693ded2d51ee6de5ff",
    "zh": "ab1777fb50a944981ecc0e7b912423b1fe6d81d3b7e26528c5c34e11edfb0be9",
}
base = f"https://raw.githubusercontent.com/Ephemeral6/OpenSciLang/{revision}/casebook/"
with urlopen(base + f"sources-{lang}.jsonl", timeout=30) as stream:
    raw = stream.read()
if sha256(raw).hexdigest() != digests[lang]:
    raise ValueError("Unexpected prompt file")
prompts = [json.loads(line) for line in raw.splitlines()]
assert len(prompts) == 79
print(prompts[0]["input"])
```

To work with [Hugging Face Datasets](https://huggingface.co/docs/datasets/loading), install `datasets` and continue in the same session. This example builds a dataset in memory from the verified records. It needs no Hub account.

```python
from datasets import Dataset

audit = Dataset.from_list(prompts)
assert audit.column_names == ["id", "input"]
assert len(audit) == 79
print(audit[0]["input"])
```

## Load the two prompt sets with Croissant

The [MLCommons Croissant](https://docs.mlcommons.org/croissant/docs/croissant-spec.html) descriptor lists only the two prompt files. Use the example below independently with `mlcroissant` installed. Versions tested were mlcroissant 1.1.1 and Datasets 5.2.0.

```python
import mlcroissant as mlc

manifest = "https://ephemeral6.github.io/OpenSciLang/casebook/croissant.json"
data = mlc.Dataset(manifest)
group = "sources-en"
rows = list(data.records(record_set=group))
assert len(rows) == 79
text = rows[0][group + "/input"]
print(text.decode("utf-8") if isinstance(text, bytes) else text)
```

To read offline, download the descriptor and both JSONL prompt files to one directory. Pass `mlc.Dataset("croissant.json", mapping={name: name for name in ("sources-en.jsonl", "sources-zh.jsonl")})` from that directory. The reader may warn about the edition number `01` and the lack of a single dataset license. The published edition keeps its original numbering. OpenSciLang code is Apache-2.0. Each source retains its own terms.

## Review and cite

Match the saved `id` to `source` in the index. Trace each result to its source locator, assumptions, inputs and controls. Record the model, tools, date and document version. [Selection and limitations](METHOD.md) · [Run a batch](RUN.md) · [Check a first answer](pilot/)

OpenSciLang contributors (2026). [OpenSciLang Research Casebook 01](https://github.com/Ephemeral6/OpenSciLang/releases/tag/casebook-01). [BibTeX](casebook-01.bib)

Cite the paper and the submission you discuss separately. The [data revision](https://github.com/Ephemeral6/OpenSciLang/tree/a8588d6ace3670e6d8b74677a0f1fce1e3d57eb6/casebook) freezes the prompts and index. The [submission revision](https://github.com/Ephemeral6/OpenSciLang/tree/4fa1d15483de1f87835064f65a3fb8f47d6ee095/contributions) pins the original evidence. The public sample reflects contributor choices and cannot measure performance on unseen tasks.

## 中文

[在浏览器打开](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#dataset) · [中文纯题面](sources-zh.jsonl) · [批量实验](RUN.md#中文) · [选材与局限](METHOD.md#中文)

中英题面按顺序对应同一批 79 个来源，含 65 条 DOI 和 14 条历史或教学资料。在上方 Python 示例中将 `lang` 改为 `"zh"`，或在 Croissant 示例中将 `group` 改为 `"sources-zh"`。第一段只用标准库，并核对文件摘要。第二段沿用已核验的数据，在内存中建立 Hugging Face Dataset。第三段可以单独运行，读取的清单只含两份题面文件。

1. 每次只把一条 `input` 发到可查原文的新会话。题面包含文献信息、来源链接和任务要求。不要附上本页、投稿索引或评审资料。
2. 留存首答、原文版本、检索失败记录、模型、工具和日期。之后由另一位读者按题面 `id` 对应[索引](records.jsonl)的 `source`，从 108 条投稿中找出同一来源的记录。
3. 核对双方选择的命题、原文位置、假设、输入与对照。投稿可能检验了另一项主张。公开材料无法说明模型在未见问题上的表现。

引用时使用[第一辑 BibTeX](casebook-01.bib)，另列所查文献和所用投稿。数据文件固定在 `a8588d6`，原始投稿固定在 `4fa1d15`。读取器可能提示版本号和许可字段。这里沿用第一辑编号 `01`，项目代码采用 Apache-2.0，第三方资料各自保留原有条款。
