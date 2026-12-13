"""Check the bundled board, candidate decisions and saved conflict report locally."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from check_pinout import EVIDENCE, compare_pinout, load_evidence, markdown


EXPECTED_NETS = {
    "U1": ("5V", "3V3", "GND"),
    "J1": ("5V", "GND"),
    "C1": ("5V", "GND"),
    "C2": ("3V3", "GND"),
    "J2": ("3V3", "GND"),
}
REGULATOR = {
    "manufacturerPart": "AP7333-33SAG-7",
    "supplierPart": "C150746",
    "footprint": "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
}
CANDIDATES = {
    "AP7333-33SAG-7": "pin_match",
    "AP7333-33SRG-7": "pin_conflict",
    "AP7333-33": "needs_review",
}


def verify_candidates(project, component, evidence):
    for candidate, expected in CANDIDATES.items():
        report = {"project": project.name, **compare_pinout(component, candidate, evidence)}
        if report["status"] != expected:
            raise ValueError(f"{candidate}: expected {expected}, got {report['status']} {report['issues']}")
        if expected == "pin_conflict":
            saved = project.parent / "reports" / "ap7333-33srg-7.md"
            if markdown(report) != saved.read_text(encoding="utf-8").rstrip("\n"):
                raise ValueError(f"Generated conflict report differs from {saved}")
        print(f"U1  {candidate}  {expected}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="EDA executable path, or set LCEDA_CLI")
    parser.add_argument("--datasheet", type=Path, help="Local AP7333 PDF to compare with the recorded SHA-256")
    args = parser.parse_args()
    try:
        evidence = load_evidence(EVIDENCE)
        if args.datasheet:
            digest = hashlib.sha256(args.datasheet.read_bytes()).hexdigest()
            if digest != evidence["datasheet"]["sha256"].lower():
                raise ValueError("AP7333 PDF SHA-256 mismatch. Check the datasheet revision.")
            print("PASS: AP7333 PDF SHA-256 matches the evidence.", flush=True)
        else:
            print("SKIP: PDF digest check (supply --datasheet to enable).", flush=True)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    reader = Path(__file__).resolve().with_name("read_component.py")
    project = reader.parent.parent / "examples" / "ap7333-power" / "ap7333-power.eprj3"
    pin_count = 0
    for ref, nets in EXPECTED_NETS.items():
        command = [sys.executable, str(reader), str(project), ref, "--pcb", "PCB1", "--check-schematic"]
        if args.cli:
            command.extend(["--cli", args.cli])
        result = subprocess.run(command, stdout=subprocess.PIPE, encoding="utf-8")
        if result.returncode:
            parser.exit(1, result.stdout or f"Could not verify {ref}\n")
        report = json.loads(result.stdout)
        expected = [{"number": str(i), "net": net} for i, net in enumerate(nets, start=1)]
        if report["pads"] != expected or report["schematicPins"] != expected:
            parser.exit(1, f"{ref}: expected {expected}, got PCB {report['pads']} and schematic {report['schematicPins']}\n")
        if ref == "U1":
            if any(report[key] != value for key, value in REGULATOR.items()):
                parser.exit(1, f"Unexpected U1 part or footprint: {report}\n")
            try:
                verify_candidates(project, report, evidence)
            except (OSError, ValueError) as exc:
                parser.exit(1, f"{exc}\n")
        pin_count += len(nets)
        print(f"{ref}  " + ", ".join(f"{pin['number']}={pin['net']}" for pin in expected), flush=True)
    print(f"PASS: {len(EXPECTED_NETS)} components, {pin_count} pin networks match on schematic and PCB.")
    print(f"PASS: {len(CANDIDATES)} candidate decisions and saved conflict report.")


if __name__ == "__main__":
    main()
