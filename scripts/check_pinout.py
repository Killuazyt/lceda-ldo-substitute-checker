"""按实际 PCB 接线核对三脚固定输出 LDO 的替代料引脚。"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from read_component import read_project_component


EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "ap7333.json"
PINS = ("1", "2", "3")
PIN_ROLES = {"IN": "IN", "VIN": "IN", "OUT": "OUT", "VOUT": "OUT", "GND": "GND"}
EXIT_CODES = {"pin_match": 0, "pin_conflict": 1, "needs_review": 2}


def clean(value):
    return value.strip() if isinstance(value, str) else ""


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 含有重复字段 {key}。")
        result[key] = value
    return result


def load_evidence(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    sections = ("datasheet", "parts", "pinouts")
    if not isinstance(data, dict) or not all(isinstance(data.get(key), dict) for key in sections):
        raise ValueError("手册证据缺少来源、料号或封装引脚表。")
    source = data["datasheet"]
    labels = ("manufacturer", "title", "revision", "url")
    if not all(clean(source.get(key)) for key in labels):
        raise ValueError("手册证据缺少厂商、文档名称、版本或来源链接。")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", clean(source.get("sha256"))):
        raise ValueError("手册证据缺少有效的 SHA-256 摘要。")
    if not all(type(source.get(key)) is int and source[key] >= 1 for key in ("orderingPage", "pinoutPage")):
        raise ValueError("手册证据缺少有效的订购信息或引脚表页码。")
    return data


def part_pinout(part, label, evidence, issues):
    part = clean(part)
    package = clean(evidence["parts"].get(part.upper())) or None
    pins = evidence["pinouts"].get(package)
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
        pins = None
    return package, pins


def check_schematic(component, original_pins, issues):
    original = clean(component["manufacturerPart"])
    schematic = clean(component.get("schematicManufacturerPart"))
    if not schematic:
        issues.append("原理图中无法确定唯一的原器件制造商料号。")
    elif original and original.upper() != schematic.upper():
        issues.append(f"原理图料号 {schematic} 与 PCB 料号 {original} 不一致，请先核对工程版本。")
    footprint = clean(component["footprint"])
    schematic_footprint = clean(component.get("schematicFootprint"))
    if not footprint or not schematic_footprint:
        issues.append("原理图或 PCB 缺少原器件的封装名称。")
    elif footprint != schematic_footprint:
        issues.append(f"原理图封装 {schematic_footprint} 与 PCB 封装 {footprint} 不一致。")
    else:
        pcb_id = clean(component.get("footprintId"))
        schematic_id = clean(component.get("schematicFootprintId"))
        if not pcb_id or not schematic_id:
            issues.append("原理图或 PCB 缺少封装标识，无法确认同名封装。")
        elif pcb_id != schematic_id:
            issues.append(f"同名封装 {footprint} 的标识不一致，原理图为 {schematic_id}，PCB 为 {pcb_id}。")

    if original_pins:
        names = component.get("schematicPinNames")
        for number in PINS:
            name = clean(names.get(number)) if isinstance(names, dict) else ""
            expected = original_pins[number]
            if PIN_ROLES.get(name.upper()) != expected:
                issues.append(f"原理图 {number} 脚名称为 {name or '未提供'}，无法确认与原件手册中的 {expected} 一致。")


def observed_nets(pins, side, issues):
    nets = {str(pin["number"]): pin["net"] for pin in pins}
    if len(pins) != len(PINS) or set(nets) != set(PINS):
        numbers = "、".join(str(pin["number"]) for pin in pins) or "空"
        issues.append(f"{side}应包含各一个 1、2、3 脚，实际读到 {numbers}。")
    return nets


def compare_pinout(component, candidate, evidence, candidate_evidence=None):
    issues = []
    original = component["manufacturerPart"]
    original_package, original_pins = part_pinout(original, "原器件", evidence, issues)
    if candidate_evidence is None:
        candidate_evidence = evidence
    candidate_package, candidate_pins = part_pinout(candidate, "候选器件", candidate_evidence, issues)
    result = {
        "status": "needs_review", "designator": component["designator"],
        "pcb": component["pcb"], "schematic": component["schematic"], "footprint": component["footprint"],
        "schematicManufacturerPart": component.get("schematicManufacturerPart"),
        "footprintId": component.get("footprintId"),
        "schematicFootprintId": component.get("schematicFootprintId"),
        "schematicFootprint": component.get("schematicFootprint"),
        "schematicPinNames": component.get("schematicPinNames"),
        "originalPart": original, "originalPackage": original_package,
        "candidatePart": candidate, "candidatePackage": candidate_package,
        "datasheet": evidence["datasheet"], "pins": [], "issues": issues,
    }
    check_schematic(component, original_pins, issues)
    pcb = observed_nets(component["pads"], "PCB", issues)
    schematic = observed_nets(component["schematicPins"], "原理图", issues)
    for number in PINS:
        if number not in pcb or number not in schematic:
            continue
        if pcb[number] != schematic[number]:
            issues.append(f"焊盘 {number} 的 PCB 网络为 {pcb[number] or '未连接'}，原理图网络为 {schematic[number] or '未连接'}。")
        elif not clean(pcb[number]):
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
