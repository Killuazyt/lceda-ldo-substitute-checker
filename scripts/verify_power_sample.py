"""Verify the reference regulator and every pin of the bundled power board."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="EDA executable path, or set LCEDA_CLI")
    args = parser.parse_args()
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
        if ref == "U1" and any(report[key] != value for key, value in REGULATOR.items()):
            parser.exit(1, f"Unexpected U1 part or footprint: {report}\n")
        pin_count += len(nets)
        print(f"{ref}  " + ", ".join(f"{pin['number']}={pin['net']}" for pin in expected), flush=True)
    print(f"PASS: {len(EXPECTED_NETS)} components, {pin_count} pin networks match on schematic and PCB.")


if __name__ == "__main__":
    main()
