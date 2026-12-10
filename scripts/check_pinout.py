"""按实际 PCB 接线核对三脚固定输出 LDO 的替代料引脚。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from read_component import read_project_component


EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "ap7333.json"
PINS = ("1", "2", "3")
EXIT_CODES = {"pin_match": 0, "pin_conflict": 1, "needs_review": 2}


def load_evidence(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    sections = ("datasheet", "parts", "pinouts")
    if not isinstance(data, dict) or not all(isinstance(data.get(key), dict) for key in sections):
        raise ValueError("手册证据缺少来源、料号或封装引脚表。")
    source = data["datasheet"]
    labels = ("manufacturer", "title", "revision", "url")
    if not all(isinstance(source.get(key), str) and source[key].strip() for key in labels):
        raise ValueError("手册证据缺少厂商、文档名称、版本或来源链接。")
    if not all(type(source.get(key)) is int and source[key] >= 1 for key in ("orderingPage", "pinoutPage")):
        raise ValueError("手册证据缺少有效的订购信息或引脚表页码。")
    return data


def part_pinout(part, label, evidence, issues):
    package = evidence["parts"].get((part or "").strip().upper())
    pins = evidence["pinouts"].get(package) if isinstance(package, str) else None
    if not part:
        issues.append(f"{label}缺少完整制造商料号。")
    elif not package:
        issues.append(f"{label} {part} 缺少对应完整料号和封装的手册记录。")
    elif not (
        isinstance(pins, dict)
        and set(pins) == set(PINS)
        and all(role in pins.values() for role in ("IN", "OUT", "GND"))
    ):
        issues.append(f"{label}封装 {package} 的引脚证据不完整。")
    return package, pins


def observed_nets(pins, side, issues):
    nets = {str(pin["number"]): pin["net"] for pin in pins}
    if len(pins) != len(PINS) or set(nets) != set(PINS):
        numbers = "、".join(str(pin["number"]) for pin in pins) or "空"
        issues.append(f"{side}应包含各一个 1、2、3 脚，实际读到 {numbers}。")
    return nets


def compare_pinout(component, candidate, evidence):
    issues = []
    original = component["manufacturerPart"]
    original_package, original_pins = part_pinout(original, "原器件", evidence, issues)
    candidate_package, candidate_pins = part_pinout(candidate, "候选器件", evidence, issues)
    result = {
        "status": "needs_review", "designator": component["designator"],
        "pcb": component["pcb"], "schematic": component["schematic"], "footprint": component["footprint"],
        "originalPart": original, "originalPackage": original_package,
        "candidatePart": candidate, "candidatePackage": candidate_package,
        "datasheet": evidence["datasheet"], "pins": [], "issues": issues,
    }
    if not component["footprint"]:
        issues.append("工程中缺少原器件的 PCB 封装。")
    pcb = observed_nets(component["pads"], "PCB", issues)
    schematic = observed_nets(component["schematicPins"], "原理图", issues)
    for number in PINS:
        if number not in pcb or number not in schematic:
            continue
        if pcb[number] != schematic[number]:
            issues.append(f"焊盘 {number} 的 PCB 网络为 {pcb[number] or '未连接'}，原理图网络为 {schematic[number] or '未连接'}。")
        elif not pcb[number]:
            issues.append(f"焊盘 {number} 未连接，无法核实其板上用途。")
    if issues:
        return result
    if len(set(pcb.values())) != len(PINS):
        issues.append("板上不同功能的引脚共用网络，需确认实际电路。")
        return result

    for number in PINS:
        expected, proposed = original_pins[number], candidate_pins[number]
        result["pins"].append({
            "number": number, "net": pcb[number], "originalRole": expected, "candidateRole": proposed,
            "match": expected == proposed,
        })
    result["status"] = "pin_match" if all(pin["match"] for pin in result["pins"]) else "pin_conflict"
    return result


def markdown(report):
    def cell(value):
        return str(value or "未提供").replace("|", "\\|").replace("\r", " ").replace("\n", " ")

    conflicts = [p["number"] for p in report["pins"] if not p["match"]]
    verdict = {
        "pin_conflict": f"不能按原方向直接替换。焊盘 {'、'.join(conflicts)} 的功能冲突。",
        "pin_match": "三个焊盘的引脚功能一致。电气规格和封装尺寸仍需核验。",
        "needs_review": "资料或板上接线待人工确认。",
    }[report["status"]]
    lines = [
        f"# {cell(report['designator'])} 替代料引脚核验", "", f"**{verdict}**", "",
        f"原器件 {cell(report['originalPart'])}（{cell(report['originalPackage'])}），"
        f"候选器件 {cell(report['candidatePart'])}（{cell(report['candidatePackage'])}）。",
        f"工程 {cell(report['project'])} 的原理图 {cell(report['schematic'])} 与 PCB {cell(report['pcb'])} "
        f"提供板上接线，在板封装为 {cell(report['footprint'])}。",
    ]
    if report["issues"]:
        lines.append("")
        lines.extend(f"- {cell(issue)}" for issue in report["issues"])
    if report["pins"]:
        lines.extend(["", "| 焊盘 | 板上网络 | 原件功能 | 候选功能 | 结果 |", "| --- | --- | --- | --- | --- |"])
        for pin in report["pins"]:
            outcome = "一致" if pin["match"] else "冲突"
            row = [pin["number"], pin["net"], pin["originalRole"], pin["candidateRole"], outcome]
            lines.append("| " + " | ".join(cell(value) for value in row) + " |")
    source = report["datasheet"]
    url = source["url"]
    ordering, pinout = source["orderingPage"], source["pinoutPage"]
    lines.extend(["", f"{source['manufacturer']}《{source['title']}》，{source['revision']}。"
                  f"[订购信息与顶视图，第 {ordering} 页]({url}#page={ordering}) · "
                  f"[引脚功能表，第 {pinout} 页]({url}#page={pinout})"])
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help=".eprj3 工程索引")
    parser.add_argument("designator", help="工程位号，例如 U1")
    parser.add_argument("--candidate", required=True, help="候选器件完整制造商料号")
    parser.add_argument("--pcb", help="PCB 名称，多 PCB 工程必填")
    parser.add_argument("--cli", help="EDA 客户端路径，也可设置 LCEDA_CLI")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    try:
        evidence = load_evidence(EVIDENCE)
        component = read_project_component(args.project, args.designator, args.pcb, cli=args.cli, check_schematic=True)
        report = {"project": args.project.name, **compare_pinout(component, args.candidate.strip(), evidence)}
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(3, f"核验未运行完成。{exc}\n")
    print(markdown(report) if args.format == "markdown" else json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
