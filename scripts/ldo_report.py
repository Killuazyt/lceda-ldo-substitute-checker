"""Offline report renderers sharing the same structured verdict."""

from html import escape
import json
from pathlib import Path
import re

from electrical import FAIL, FIELDS, PASS, REVIEW


LABEL = {PASS: "初筛通过", FAIL: "存在冲突", REVIEW: "待确认"}


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def reason(result):
    if result["issues"]:
        return " ".join(result["issues"])
    pins = [p["number"] for p in result["pins"] if not p["match"]]
    reasons = ["焊盘 " + "、".join(pins) + " 功能冲突，不能按原方向替换。"] if pins else []
    for row in result["checks"]:
        if row["status"] == FAIL or row["key"] == "missing":
            reasons.append(row["detail"])
    if reasons:
        return " ".join(reasons)
    review = [r["label"] for r in result["checks"] if r["status"] == REVIEW]
    if review:
        return "需复核" + "、".join(review) + "。"
    return f"引脚一致，所列 {len(result['checks'])} 项初筛通过。持续负载余量 {result['metrics']['loadMarginMa']:g} mA。"


def conditions(report):
    c = report["conditions"]
    for key, label in FIELDS.items():
        value = c.get(key)
        yield label, "未知" if value is None else str(value)


def info(report):
    board = report["component"]
    return (f"{report['project']} · {board['schematic']} / {board['pcb']} · "
            f"{board['designator']} · {board['manufacturerPart'] or '料号未知'} · {board['footprint'] or '封装未知'}")


def links(report, refs, html=False):
    parts = []
    for source, pages in refs:
        if source is None:
            continue
        for page in pages:
            url = report["sources"][source]["url"] + f"#page={page}"
            caption = f"{source} p.{page}" if len(refs) > 1 else f"p.{page}"
            link = (f'<a href="{escape(url)}" target="_blank" rel="noopener">{caption}</a>'
                    if html else f"[{caption}]({url})")
            if link not in parts:
                parts.append(link)
    return " · ".join(parts) or "工况"


def pin_refs(report, result):
    return [(source, [2, 3]) for source in (report["originalSource"], result["source"])]


def md(value):
    text = escape(str(value)).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\|\x60\[\]*_])", r"\\\1", text)


def markdown(report):
    lines = [f"# {md(report['component']['designator'])} · LDO 替代料核验", "", md(info(report)), "",
             f"> {report['limitations']}", "", "## 候选比较", "", "| 料号 | 结果 | 依据 |", "| --- | --- | --- |"]
    for item in report["results"]:
        lines.append(f"| {md(item['part'])} | {LABEL[item['status']]} | {md(reason(item))} |")
    lines += ["", "## 设计工况", "", md(report["conditions"].get("note") or "以下数值由工况文件提供。"), "",
              "| 工况 | 值 |", "| --- | --- |"]
    lines += [f"| {key} | {md(value)} |" for key, value in conditions(report)]
    for r in report["results"]:
        lines += ["", f"## {md(r['part'])} · {LABEL[r['status']]}", "", md(reason(r)), ""]
        if r["pins"]:
            lines += [f"{r['package']} · {links(report, pin_refs(report, r))}", "",
                      "| 焊盘 | 网络 | 原件 | 候选 | 结果 |", "| --- | --- | --- | --- | --- |"]
            for p in r["pins"]:
                lines.append(f"| {p['number']} | {md(p['net'])} | {p['originalRole']} | {p['candidateRole']} | "
                             f"{'一致' if p['match'] else '冲突'} |")
            lines += ["", "| 项目 | 结果 | 说明 | 来源 |", "| --- | --- | --- | --- |"]
        for check in r["checks"]:
            refs = links(report, [(r["source"], check["pages"])])
            lines.append(f"| {check['label']} | {LABEL[check['status']]} | {md(check['detail'])} | {refs} |")
    lines += ["", "## 方法与来源", "", report["method"], ""]
    for doc in report["sources"].values():
        lines.append(f"- [{doc['manufacturer']} {doc['title']}]({doc['url']}) · {doc['revision']} · SHA-256 {doc['sha256']}")
    return "\n".join(lines) + "\n"


def h(value):
    return escape(str(value))


def badge(status):
    return f'<span class="badge {status}">{LABEL[status]}</span>'


def detail(report, index, result):
    r = result
    html = [f'<section id="part-{index}"><header><span class="n">{index:02}</span>'
            f'<h2>{h(r["part"])}</h2>{badge(r["status"])}<a class="back" href="#top">返回比较 ↑</a></header>',
            f'<p class="reason {r["status"]}">{h(reason(r))}</p>']
    if r["pins"]:
        html.append(f'<div class="line"><h3>焊盘核对 · {h(r["package"])}</h3>'
                    f'<small>{links(report, pin_refs(report, r), True)}</small></div><div class="pins">')
        for p in r["pins"]:
            cls, symbol = ("ok", "＝") if p["match"] else ("bad", "≠")
            html.append(f'<div class="pin {cls}"><b>{h(p["number"])}</b><span>{h(p["net"])}</span>'
                        f'<code>{p["originalRole"]} {symbol} {p["candidateRole"]}</code></div>')
        html.append('</div><h3>电气核验</h3><table><thead><tr><th>项目</th><th>结果</th>'
                    '<th>工况与依据</th><th>页码</th></tr></thead><tbody>')
        for row in r["checks"]:
            src = links(report, [(r["source"], row["pages"])], True)
            html.append(f'<tr><th>{row["label"]}</th><td>{badge(row["status"])}</td>'
                        f'<td>{h(row["detail"])}</td><td>{src}</td></tr>')
        html.append('</tbody></table>')
    html.append('</section>')
    return "".join(html)


def html_report(report):
    style = Path(__file__).with_name("report.css").read_text(encoding="utf-8")
    board = report["component"]
    title = f"{h(board['designator'])} · LDO 替代料核验"
    rows = report["results"]
    html = [f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{title}</title><style>{style}</style></head>
<body id="top"><main><div class="brand"><b><i></i> LDO CHECK</b><span>嘉立创 EDA &nbsp; / &nbsp; 工程核验报告</span></div>
<h1>{title}</h1><p class="info">{h(info(report))}</p><div class="counts">"""]
    for state in (PASS, FAIL, REVIEW):
        count = sum(r["status"] == state for r in rows)
        html.append(f'<div class="{state}"><strong>{count:02}</strong>{LABEL[state]}</div>')
    html.append('</div><section class="overview"><header><h2>候选比较</h2><small>选择料号查看依据 ↓</small></header>')
    for i, r in enumerate(rows, 1):
        html.append(f'<a class="choice" href="#part-{i}"><b>{h(r["part"])}</b>{badge(r["status"])}'
                    f'<span>{h(reason(r))}</span><em>↘</em></a>')
    html.append(f'<p class="limit">{h(report["limitations"])}</p></section><section class="conditions"><h2>设计工况</h2>'
                f'<p>{h(report["conditions"].get("note") or "工况文件提供，未知值需补充。")}</p><dl>')
    for label, value in conditions(report):
        html.append(f'<div><dt>{h(label)}</dt><dd>{h(value)}</dd></div>')
    html.append('</dl></section>')
    html.extend(detail(report, i, item) for i, item in enumerate(rows, 1))
    html.append(f'<footer><h2>估算方法与来源</h2><p>{h(report["method"])}</p>')
    for doc in report["sources"].values():
        html.append(f'<p><a href="{h(doc["url"])}">{h(doc["manufacturer"])} · {doc["title"]} ↗</a> '
                    f'{h(doc["revision"])}<br><code>SHA-256 {doc["sha256"]}</code></p>')
    html.append('</footer></main></body></html>')
    return "\n".join(html) + "\n"
