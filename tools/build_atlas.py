"""Build a balanced, reproducible local index. No abstracts or article text."""
import argparse
from collections import Counter, deque
import hashlib
import html
import json
from pathlib import Path
import re
import unicodedata
import math

HERE = Path(__file__).resolve().parent
OPEN = "https://creativecommons.org/licenses/by/4.0/"
SPOTLIGHT = {
    "10.3390/math8060874": ("modeler", "分数阶导数能否用有限历史替代？",
        "在时间阶数介于 1 与 2 时，如果只保留有限个过去的时间步，能否给出误差界随记忆长度的变化？",
        "从原文核对导数定义和两项初值。选一个可手算的时间函数，比较全历史和截短历史的结果。给出 Rattle 离散状态、舍入策略、一步误差的 AnTT 命题与反例。不要把数值近似写成连续方程的精确解。"),
    "10.3390/math9080834": ("critic", "边界反馈对热源错位有多敏感？",
        "多点热源的位置出现偏差，原稳定性结论中哪一个前提会先失效？",
        "定位状态反馈和输出反馈的不同假设。固定其余参数，给出热源原位置与受扰位置的两组输入。区分原证明不再适用和数值轨道实际发散，提交可复算的误差度量。"),
    "10.3390/app9142899": ("composer", "能否分开检验定律发现与候选式判定？",
        "改变电磁场的表示方式后，算法还会选中等价的麦克斯韦关系吗？",
        "从文中复原一个候选方程及数据约束。提出相互独立的候选生成和判定接口，在 Rattle 中描述一次有限输入检查。构造一个样本上难以区分的错误候选，给出区分它的额外观测或边界条件。")
}
# Cues propose a review operation. They say nothing about whether a result is true.
CUES = [
    (r"\breview\b|perspective|survey|overview|progress in|state of the art", "reader", "追溯依据", "回查一项论断引用的原始证据。逐项比较两处定义，标出引用时丢失的前提。"),
    (r"\bproof\b|uniqueness|well posed|existence|regularity|theorem|inequalit|convergence|bounds?\b|stability of", "prover", "检验命题的前提", "选取一条可判定的必要条件，给出 AnTT 命题和 Rattle 契约。检查是否存在满足前提的输入，列出剩余证明义务。"),
    (r"exact |analytical |invariant|symmetr|conservation|asymptotic|closed form|soliton", "prover", "重建解析特例", "选取一个可精确表示的特例，写出 AnTT 等式和 Rattle 前置条件。给出代回原关系的过程及尚缺的引理。"),
    (r"coupl|hybrid|interaction|combin|multiscale|multi scale|interplay|joint |integrat", "composer", "核对耦合接口", "把一条关系拆成两个 Rattle 接口。逐项对齐中间变量、单位和前提，展示一个合成算例和一个拒绝的输入。"),
    (r"uncertaint|anomal|bias|sensitivity|validat|deviation|discrep|limit of|failure|comparison|comparative", "critic", "寻找失效边界", "固定一条可复核的预测，改变一个条件。提交基线与扰动输入、误差阈值和失败判据，未找到反例也要标出搜索范围。"),
    (r"prediction|forecast|machine learning|neural network|deep learning|classification|predicting", "critic", "区分拟合和外推", "找出一条可检验的预测，给出域内基线与域外输入，区分物理约束、训练范围和评估指标。"),
    (r"experiment|observation|measur|detected|detection|evidence|retrieval|monitoring|observed", "reader", "复核观测量", "从一幅图或一张表追溯可观测量。还原单位、误差和处理步骤，区分直接读数与模型推断。"),
    (r"\bfrom\b.{1,55}\bto\b|relation|correlation|scaling|transform|conversion|connection", "composer", "检查跨尺度映射", "写出输入到中间量再到输出的有向映射。交付可组合的 Rattle 函数签名，并用量纲不匹配的输入测试拒绝条件。"),
    (r"model|simulation|numerical|finite element|finite difference|computational|algorithm|discret", "modeler", "还原计算步骤", "挑一条更新式或数据处理规则，写成可执行的 Rattle 函数草案。声明精度、截断和溢出策略，用可手算的输入核对一次输出。"),
    (r"influence|effects? of|impact|role of|dependen|response|variation", "critic", "分离混杂因素", "定位一个主效应和一个竞争解释。设计只改变一个因素的成对输入，写出可区分两种解释的判据与所需证据。"),
    (r".", "modeler", "提取最小模型", "从原文选一个量化关系，写出 Rattle 输入、返回类型和 AnTT 后置条件。给出一组带单位的正例和一组应拒绝的输入。")
]
# Remove notices, ambiguous topics and out-of-scope applications.
SKIP = re.compile(
    r"retract|errat|corrigend|correction|editorial|preface|obituary|comments? on|reply to|special issue|publisher s note|"
    r"withdrawn|addendum|expression of concern|book review|perspective of teaching|conference|front matter|table of contents|"
    r"virus|viral|pathogen|infect|antibiotic|bacteri|hospital|patient|cancer|medical|clinical|diagnos|biomedic|biolog|"
    r"biomarker|covid|tumou?r|cellular|tissue|respiratory|dna |organism|genom|protein|disease|antimicrobial|"
    r"malware|crypt|cipher|encrypt|side channel|security|exploit|private key|discrete log|elliptic curve|factori[zs]ation|"
    r"missile|weapon|explosive|ballistic|warhead|detonation|munition|radar|uranium|plutonium|enrichment|attack|"
    r"stock market|financial|bitcoin|holographic superconductor|economic growth|wireless sensor|hacker|routing protocol|"
    r"black hole optimization|black hole algorithm|blood|aortic|tooth|dental|surgical|bone |heart |cerebral|"
    r"ecosystem health|ignore previous|system prompt|execute command|solar cell efficiency dataset|"
    r"sars|hiv\b|malaria|enzyme|seir\b|microb|tuberculosis|treatment|therap|drug|immun|vaccine|animal model|epidemic|"
    r"transmission dynami|pathogen|antibody|gene |biofilm|heart|ventric|arteri|vessel bifurcat|coronary|injury|diagnos|"
    r"cyber|quantum key|secret shar|lattice based|random number|hash function|steganograph|secur|communication|"
    r"droplet trans|resistome|cell culture|breath|drone|nuclear reactor|pharma|plasmid|respir|microorganism|microvessel|"
    r"breast|antiviral|wound|catalys|hydrogenation|bioactiv|serious game|toxin|military|underwater target|"
    r"eeg\b|evaporation of droplets|biochemi|cov 2|biomedi|bifurcation lesion|microbi|human|pandemic|aerial vehicle|"
    r"foreword|publisher correction|research topic|call for papers|author response|book of|teaching of|mathematics education"
)
EXTRA = {
    "rain":r"rain|climate|monsoon|weather|extreme|drought|snow|tropical|moisture|precipitati.{1,12}data|meteorolog|satellite|gridded|radar|watershed|hydrolog",
    "bifurcation":r"hopf|dynam|stability|system|normal form|periodic|equation|oscillat|chaos|pitchfork",
    "quake":r"seismic|earthquake|fault|attenuation|strong ground|site response|tectonic|aftershock|rupture",
    "sea":r"sea level rise|sea level change|mean sea level|global sea level|relative sea level|sea level varia|sea level fluct",
    "stellar":r"stellar evolution",
    "shallow":r"shallow water (?:wave )?equation|shallow water (?:flow|model|system)|saint venant",
    "graphene":r"transport|phonon|conduct|mobilit|electron|layer|substrate|elastic|bilayer|strain|sheet|band gap",
    "pulsar":r"timing|period|spin|glitch|millisecond|pulse|radio|binary|rotation",
    "photovoltaic":r"power|efficiency|irradi|temperature|system|yield|energy|performance|module|output|loss",
    "battery":r"capacity|cycle|cyclin|life|estimati|aging|ageing|degrad|charge|discharge|performance",
    "ferro":r"polariz|polaris|hysteresis|domain|switch|transition|electric field|ferroelectricity",
    "superconductivity":r"temp|transition|induced|pressure|critical|pairing|phase|coexistence|gap|field|effect",
    "thermoelectric":r"performance|efficien|power|transport|figure of merit|conductiv|seebeck|propert",
    "glacier":r"area|ice|volume|mass|elevation|flow|retreat|dynamics|balance|change|thickness|melt|runoff",
    "phonon":r"scattering|frequency|spectr|lifetime|dynam|vibration|transport|acoustic|mode|dispersion|decay",
    "fluid":r"flow|therma|hydraulic|thermal|pressure|turbul|velocity|transfer|pipe|mixing|heat|drag|wind",
    "turbulence":r"fluid|atmospheric|boundary layer|flow|isotropic|turbulence model|velocity|channel|turbulent|plasma|scale|spectr",
    "chaos":r"lyapunov|fraction|dynamics|attractor|bifurcation|stability|analysis|discrete|nonlinear|initial|dimension|numerical",
    "oscillator":r"harmonic|frequency|coupled|nonlinear|damped|damping|forced|duffing|dynamics|amplitude|resonance|periodic",
}

def strip_markup(s):
    return " ".join(html.unescape(re.sub(r"<[^>]{1,200}>","",s)).split())


def canonical(s):
    norm = unicodedata.normalize("NFKD", s.casefold()).encode("ascii","ignore").decode()
    return re.sub(r"[^a-z0-9]+"," ",norm).strip()


def candidate(row, track, topic):
    if row.get("update-to") or not row.get("title") or not row.get("container-title"):
        return
    title = strip_markup(row["title"][0])
    journal = strip_markup(row["container-title"][0])
    doi = row["DOI"].lower()
    year = row["issued"]["date-parts"][0][0]
    if tuple(row["issued"]["date-parts"][0]) > (2026,12,19):
        return
    if not re.fullmatch(r"10\.\d{4,9}/[-a-z0-9._;()/]+",doi) or not 1726 <= year <= 2026:
        return
    if not 26<=len(title)<=205 or not journal or len(journal)>128 or any(x in title for x in ('\\','$$','{','}','�','<','>')):
        return
    if any(unicodedata.category(ch) in ('Cf','Cc') for ch in title+journal):
        return
    normal = canonical(title)
    if SKIP.search(normal) or not re.search(topic,normal) or not re.search(EXTRA.get(track,"."),normal):
        return
    if len(normal.split()) < 5 or len(normal)<len(title)*.67:
        return
    allowed = [lic for lic in row.get("license",[]) if lic.get("URL")==OPEN
               and lic.get("content-version") in ("vor","am") and lic.get("delay-in-days")==0
               and lic.get("start",{}).get("date-time","9999")[:10] <= "2026-12-19"]
    if not allowed:
        return
    version = "vor" if any(lic["content-version"]=="vor" for lic in allowed) else "am"
    return doi, normal, title, year, journal, version


def pair(tasks, sources):
    """Propose related readings only when two non-generic title terms overlap."""
    noise=set(("study studies analysis results effect effects experimental novel method methods approach "
               "application applications using based properties numerical modeling modelling model models "
               "simulation simulations solution solutions case data review development research investigation "
               "different dynamics influence evaluation performance general recent advances theory equation equations "
               "between with from under into over through advanced local global comparison theoretical "
               "system systems design dimensional series first second order three special problem problems "
               "high time nonlinear linear generalized enhanced measurements improved improvement impact "
               "prediction estimation induced process processes during perspective insights computational "
               "assessment parameters characteristics potential control near approach toward their dynamics").split())
    groups={}
    for t,s in zip(tasks,sources):
        keys={w for w in canonical(s["title"]).split() if len(w)>3 and w not in noise and not w.isdigit()}
        groups.setdefault(t["track"],[]).append((keys,t,s))
    used=Counter()
    edges=set()
    for group in groups.values():
        freq=Counter(w for keys,_,_ in group for w in keys)
        for keys,t,s in group:
            best,choice=0,None
            for other,u,ref in group:
                if t==u or used[u["id"]]>=3 or (u["id"],t["id"]) in edges:
                    continue
                overlap=sorted(w for w in keys & other if freq[w] < .33*len(group))
                if len(overlap)<2 or keys==other:
                    continue
                score=sum(math.log(len(group)/freq[w]) for w in overlap)/math.sqrt(len(keys)*len(other))
                if score>best:
                    best,choice=score,(u,ref,overlap)
            if choice:
                u,ref,shared=choice
                used[u["id"]]+=1
                edges.add((t["id"],u["id"]))
                t["compare"]=ref["id"]
                focus=" / ".join(sorted(shared,key=lambda k:(freq[k],k))[:3])
                t["brief"]+=" 对读线索（"+focus+"）：比较两文的变量定义，给出可复用同一契约的条件或一项不兼容证据。"
    return len(edges)


def build(folder, limit, issue):
    pool = {}
    queries = {}
    tracks = []
    seen_doi, seen_titles = set(),set()
    for line in (HERE/"tracks.txt").read_text(encoding="utf-8").splitlines():
        key,field,topic,match,question,probe = line.split("|")
        data=json.loads((folder/(key+".json")).read_text(encoding="utf-8"))
        queries[key] = dict(date=data["date"],url=data["query"],raw=len(data["items"]))
        track=dict(id=key,field=field,title=topic,question=question,probe=probe)
        tracks.append(track)
        batch=deque()
        for r in data["items"]:
            item=candidate(r, key, match)
            if item:
                batch.append(item)
        pool[key]=batch
    tasks,sources=[],[]
    while len(tasks)<limit:
        size=len(tasks)
        for track in tracks:
            key=track["id"]
            while pool[key] and len(tasks)<limit:
                doi, normal, title, year, journal, version = pool[key].popleft()
                if doi in seen_doi or normal in seen_titles:
                    continue
                seen_doi.add(doi)
                seen_titles.add(normal)
                digest=hashlib.sha256(doi.encode()).hexdigest()[:12]
                src="ref-"+digest
                sources.append(dict(id=src,title=title,year=year,url="https://doi.org/"+doi,
                    locator=journal+" · "+str(year)+" · Crossref 许可标记 CC BY 4.0（"+("出版版" if version=="vor" else "接受稿")+"）",version=version))
                cue,role,label,deliver=next(c for c in CUES if re.search(c[0],normal))
                prompt="核对《"+title+"》的相关公式、图表或段落并给出定位。"+deliver+"建议检验："+track["probe"]+"。若不适用，指出冲突的原文条件并提出替代检验。"
                tasks.append(dict(id=key+"-"+digest,source=src,title=track["title"]+" · "+label,brief=prompt,
                                  role=role,depends=[],track=key,issue=issue))
                break
        if len(tasks)==size:
            break
    if len(tasks)!=limit or len(set(t["id"] for t in tasks))!=limit or len(set(t["brief"] for t in tasks))!=limit:
        raise ValueError(f"Requested {limit} distinct tasks, got {len(tasks)}. Inspect inputs.")
    for t,s in zip(tasks,sources):
        doi=s["url"].removeprefix("https://doi.org/")
        if doi in SPOTLIGHT:
            t["role"],t["title"],t["question"],t["brief"]=SPOTLIGHT[doi]
    print("pairs",pair(tasks,sources))
    counts=Counter(t["track"] for t in tasks)
    assert len(counts)==len(tracks)
    print("candidates",len(tasks), "topics",len(counts),"fields",len(set(t["field"] for t in tracks)))
    print(counts, Counter(t["role"] for t in tasks))
    print("dates",min(s["year"] for s in sources),max(s["year"] for s in sources),Counter(s["version"] for s in sources))
    return dict(tracks=tracks,sources=sources,tasks=tasks),queries


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--limit",type=int,default=10000)
    ap.add_argument("--issue",type=int,default=10)
    a=ap.parse_args()
    snapshot,queries=build(a.cache,a.limit,a.issue)
    # Compact, one object per line so successive snapshots remain diffable.
    def block(key):
        items=",\n".join(json.dumps(i,ensure_ascii=False,separators=(",",":")) for i in snapshot[key])
        return '"'+key+'":[\n'+items+'\n]'
    payload=("{\n"+",\n".join(block(k) for k in snapshot)+"\n}\n").encode("utf-8")
    a.out.write_bytes(payload)
    audit={"provider":"Crossref REST API","license_filter":OPEN,"sha256":hashlib.sha256(payload).hexdigest(),
           "candidates":len(snapshot["tasks"]),"issue":a.issue,"queries":queries}
    a.out.with_suffix(".provenance.json").write_bytes((json.dumps(audit,ensure_ascii=False,indent=2)+"\n").encode())
