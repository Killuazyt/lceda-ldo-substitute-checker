"""Repeatable local acceptance of PDF extraction, EDA reads, decisions and all reports."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic

from datasheets import CACHE, ROOT
from ldo_report import html_report, markdown


SCRIPTS = ROOT / "scripts"
BOARD = ROOT / "examples" / "ap7333-power"
PROJECT = BOARD / "ap7333-power.eprj3"
ALTERNATIVE = "AP7313-33SAG-7"
SWAPPED = "AP7333-33SRG-7"
LOWER = "AP7333-30SAG-7"
INCOMPLETE = "AP7333-33"
CASES = (
    ("light", "light", 1, {ALTERNATIVE: "pass", SWAPPED: "conflict", LOWER: "conflict", INCOMPLETE: "needs_review"}),
    ("single", "light", 0, {ALTERNATIVE: "pass"}),
    ("heavy", "heavy", 1, {ALTERNATIVE: "conflict"}),
    ("incomplete", "incomplete", 2, {ALTERNATIVE: "needs_review"}),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(args, expected=0):
    proc = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, encoding="utf-8",
                          errors="replace", timeout=360)
    require(proc.returncode == expected and "Traceback" not in proc.stderr,
            f"expected exit {expected}, got {proc.returncode}\n{proc.stderr[-1200:]}\n{proc.stdout[-400:]}")
    return proc


def source_hashes():
    files = [PROJECT] + [p for folder in ("sch", "pcb", "panel")
                         for p in (BOARD / folder).rglob("*") if p.is_file()]
    return {p.relative_to(BOARD).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}


def verify_result(report, name, expected):
    results = {r["part"]: r for r in report["results"]}
    require({part: r["status"] for part, r in results.items()} == expected, f"{name}: wrong decisions")
    board = report["component"]
    require(board["manufacturerPart"] == "AP7333-33SAG-7" and board["connectionsMatch"], "Unexpected U1")
    r = results[ALTERNATIVE]
    require(r["pinStatus"] == "pin_match" and [p["net"] for p in r["pins"]] == ["5V", "3V3", "GND"],
            "Unexpected alternative pin mapping")
    checks = {row["key"]: row["status"] for row in r["checks"]}
    if name in ("light", "single"):
        require(len(checks) == 12 and set(checks.values()) == {"pass"}, "Electrical checks incomplete")
        require(r["metrics"]["loadMarginMa"] == 50, "Wrong continuous current margin")
    if name == "light":
        require([p["number"] for p in results[SWAPPED]["pins"] if not p["match"]] == ["1", "3"],
                "Incorrect swapped pins")
        require(any(row["key"] == "output" and row["status"] == "conflict" for row in results[LOWER]["checks"]),
                "Wrong voltage was not caught")
        require(not results[INCOMPLETE]["checks"] and results[INCOMPLETE]["issues"], "Unknown part was guessed")
    elif name == "heavy":
        require(checks["load"] == "conflict" and r["metrics"]["loadMarginMa"] == -50, "Overload was not caught")
        require("estimatedJunctionC" not in r["metrics"] and "dropoutMarginMv" not in r["metrics"],
                "Overload must not show an in-spec margin")
    elif name == "incomplete":
        require(checks["missing"] == "needs_review" and "estimatedPowerMw" not in r["metrics"],
                "Missing conditions were inferred")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="EDA client path, or set LCEDA_CLI")
    args = parser.parse_args()
    cli = ["--cli", args.cli] if args.cli else []
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    before = source_hashes()
    start = monotonic()
    unit = command(["-m", "unittest", "discover", "-s", "scripts"])
    print(unit.stderr.strip(), flush=True)
    docs = json.loads(command(["scripts/ldo.py", "parse"]).stdout)
    baseline = json.loads((ROOT / "evidence" / "parsed.json").read_text(encoding="utf-8"))
    require(docs == baseline, "Extracted values differ from the reviewed reference")
    print("PASS: 2 PDF files, 36 ordering combinations, pinouts and electrical tables", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "AP7333.pdf"
        bad.write_bytes((CACHE / bad.name).read_bytes() + b"changed")
        error = command(["scripts/ldo.py", "parse", "--datasheet", bad], 3)
        require("SHA-256" in error.stderr and not error.stdout, "Modified manual accepted")
    print("PASS: modified PDF rejected (exit 3)", flush=True)
    netlist = command(["scripts/verify_power_sample.py", "--datasheet", CACHE / "AP7333.pdf", *cli])
    print(netlist.stdout.strip(), flush=True)
    evidence = []
    for name, profile, code, expected in CASES:
        folder = out / name
        flags = [flag for part in expected for flag in ("--candidate", part)]
        run = command(["scripts/ldo.py", "check", PROJECT, "U1", "--pcb", "PCB1", *cli,
                       "--conditions", BOARD / "conditions" / f"{profile}.json", *flags,
                       "--out", folder, "--format", "json"], code)
        report = json.loads(run.stdout)
        verify_result(report, name, expected)
        require(report["status"] == {0: "pass", 1: "conflict", 2: "needs_review"}[code], "Wrong batch status")
        require(json.loads((folder / "report.json").read_text(encoding="utf-8")) == report, "JSON differs")
        for ext, render in (("html", html_report), ("md", markdown)):
            saved = (folder / f"report.{ext}").read_text(encoding="utf-8")
            require(saved == render(report) and all(item in saved for item in expected), f"{ext} differs")
        evidence.append({"case": name, "profile": profile, "exitCode": run.returncode,
                         "decisions": {r["part"]: r["status"] for r in report["results"]},
                         "reportSha256": {ext: sha256((folder / f"report.{ext}").read_bytes()).hexdigest()
                                         for ext in ("json", "md", "html")}})
        print(f"PASS: {name}, exit {code}, {len(expected)} candidates, HTML + Markdown + JSON", flush=True)
    require(source_hashes() == before, "Input EDA project changed")
    receipt = {"status": "passed", "unitTests": unit.stderr.strip().splitlines()[-3:],
               "project": before, "manuals": {k: v["datasheet"]["sha256"] for k, v in docs.items()},
               "cases": evidence, "elapsedSeconds": round(monotonic() - start, 2)}
    (out / "acceptance.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: original EDA files unchanged, elapsed {receipt['elapsedSeconds']} s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"FAIL: {exc}")
