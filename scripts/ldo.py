"""通过本地 PDF 和嘉立创 EDA 工程核验固定输出 LDO。"""

import argparse
from pathlib import Path
import subprocess
import sys

from datasheets import CACHE, catalog, fetch
from electrical import EXIT_CODES, assess, read_conditions
from ldo_report import LABEL, as_json, html_report, markdown
from read_component import read_project_component


FORMATS = {"md": markdown, "json": as_json, "html": html_report}


def run_check(args, docs):
    conditions = read_conditions(args.conditions)
    candidates = list(dict.fromkeys(s.strip().upper() for s in args.candidate))
    if not all(candidates):
        raise ValueError("候选料号不能为空。")
    component = read_project_component(args.project, args.designator, args.pcb,
                                       cli=args.cli, check_schematic=True)
    report = assess(args.project.name, component, candidates, conditions, docs)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for suffix, render in FORMATS.items():
            path = args.out / f"report.{suffix}"
            if path.is_symlink() or (path.exists() and path.stat().st_nlink > 1):
                raise ValueError(f"拒绝覆盖链接文件 {path}")
            path.write_text(render(report), encoding="utf-8", newline="\n")
    if args.format or not args.out:
        sys.stdout.write(FORMATS[args.format or "md"](report))
    else:
        for item in report["results"]:
            print(f"{item['part']}  {LABEL[item['status']]}")
        print(args.out / "report.html")
    return EXIT_CODES[report["status"]]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("fetch", help="从原厂下载两份手册并核对 SHA-256")
    parse = commands.add_parser("parse", help="从 PDF 提取订购代码、封装引脚和电气表，输出 JSON")
    check = commands.add_parser("check", help="读取工程并批量核验，0 初筛通过，1 冲突，2 待确认，3 运行失败")
    for command in (parse, check):
        command.add_argument("--datasheet", action="append", type=Path, help="本地 PDF，可重复传入。默认使用已下载的两份手册")
    check.add_argument("project", type=Path, help=".eprj3 工程")
    check.add_argument("designator", help="目标位号")
    check.add_argument("--pcb", help="多 PCB 工程指定板名")
    check.add_argument("--cli", help="EDA 程序路径，也可设置 LCEDA_CLI")
    check.add_argument("--candidate", action="append", required=True, help="候选制造商料号，可重复传入")
    check.add_argument("--conditions", type=Path, help="工况 JSON，缺失时标为待确认")
    check.add_argument("--out", type=Path, help="写入或更新本目录中的 report.html、report.md、report.json")
    check.add_argument("--format", choices=FORMATS, help="指定标准输出格式，无 --out 时默认 md")
    args = parser.parse_args()
    try:
        if args.action == "fetch":
            fetch()
            print(f"已核对两份原厂手册，保存在 {CACHE}")
            return 0
        docs = catalog(args.datasheet)
        if args.action == "parse":
            sys.stdout.write(as_json(docs))
            return 0
        return run_check(args, docs)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(3, f"核验未完成。{exc}\n")


if __name__ == "__main__":
    sys.exit(main())
