"""Export one component from an EasyEDA Pro PCB through its desktop CLI."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def call_cli(executable, *arguments):
    process = subprocess.run(
        [executable, *arguments], capture_output=True, encoding="utf-8",
        errors="replace", timeout=90,
    )
    try:
        response = json.loads(process.stdout.lstrip("\ufeff"))
    except ValueError as exc:
        message = process.stderr.strip() or process.stdout.strip() or "no output"
        raise RuntimeError(f"EDA CLI {arguments[0]} returned invalid JSON: {message}") from exc
    if not isinstance(response, dict):
        raise RuntimeError(f"EDA CLI {arguments[0]} returned an unexpected JSON response")
    if process.returncode or response.get("ok") is not True:
        raise RuntimeError(f"EDA CLI {arguments[0]} failed: {response.get('error') or process.stderr}")
    if "value" not in response:
        raise RuntimeError(f"EDA CLI {arguments[0]} returned no value")
    return response["value"]


def read_component(executable, project, designator, pcb, check_schematic=False):
    sessions = call_cli(executable, "session", "list")
    if not isinstance(sessions, list) or any(not isinstance(s, dict) or s.get("sessionId") is None for s in sessions):
        raise RuntimeError("EDA CLI returned an invalid session list")
    existing = {str(item["sessionId"]) for item in sessions}
    session = call_cli(executable, "open", "--path", project.as_posix(), "--headless", "true")
    if not isinstance(session, dict) or session.get("sessionId") is None:
        raise RuntimeError("EDA CLI did not return a session ID")
    session_id = str(session["sessionId"])
    if session_id in existing or session.get("headless") is not True:
        raise RuntimeError("Expected a new hidden session. Run against a separate project copy.")
    try:
        if not session.get("path") or Path(session["path"]).resolve() != project:
            raise RuntimeError("EDA opened a different project than requested")
        script = Path(__file__).with_name("read_component.js").resolve()
        report = call_cli(
            executable, "invoke", "--session", session_id, "--code-file", script.as_posix(),
            "--args", json.dumps({"designator": designator, "pcb": pcb, "checkSchematic": check_schematic}),
            "--timeout", "60000",
        )
        if not isinstance(report, dict) or report.get("designator") != designator:
            raise RuntimeError(f"EDA CLI returned no matching result for {designator}")
        fields = {"pcb", "manufacturerPart", "footprint"}
        if check_schematic:
            fields.add("schematic")
        if not fields.issubset(report):
            raise RuntimeError(f"EDA CLI returned incomplete component data for {designator}")
        for field in (("pads", "schematicPins") if check_schematic else ("pads",)):
            pins = report.get(field)
            if not isinstance(pins, list) or not pins or not all(valid_pin(pin) for pin in pins):
                raise RuntimeError(f"EDA CLI returned invalid {field} for {designator}")
        return report
    finally:
        call_cli(executable, "session", "close", "--session", session_id, "--destroy")


def copy_project(project, destination):
    # The client can rewrite the index when opening even a read-only query.
    index = destination / project.name
    shutil.copyfile(project, index)
    for folder in ("sch", "pcb", "panel"):
        source = project.parent / folder
        if source.is_dir():
            shutil.copytree(source, destination / folder)
    return index


def valid_pin(pin):
    return (isinstance(pin, dict) and isinstance(pin.get("number"), (str, int))
            and "net" in pin and (pin["net"] is None or isinstance(pin["net"], str)))


def pin_networks(pins):
    return Counter((str(pin["number"]), pin["net"]) for pin in pins)


def read_project_component(project, designator, pcb=None, *, cli=None, check_schematic=False):
    project = Path(project).resolve()
    if not project.is_file() or project.suffix.lower() != ".eprj3":
        raise ValueError("project must be an existing .eprj3 file")
    executable = cli or os.environ.get("LCEDA_CLI") or shutil.which("lceda-pro") or shutil.which("easyeda-pro")
    if not executable:
        raise ValueError("set LCEDA_CLI or pass --cli with the EasyEDA Pro executable path")
    with tempfile.TemporaryDirectory(prefix="lceda-ldo-read-") as temp:
        snapshot = copy_project(project, Path(temp))
        report = read_component(executable, snapshot, designator, pcb, check_schematic)
    if check_schematic:
        report["connectionsMatch"] = pin_networks(report["pads"]) == pin_networks(report["schematicPins"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to the .eprj3 project index")
    parser.add_argument("designator", help="PCB reference designator, for example U1")
    parser.add_argument("--pcb", help="PCB name (required for multi-PCB projects)")
    parser.add_argument("--check-schematic", action="store_true",
                        help="Compare each PCB pad with the linked schematic netlist")
    parser.add_argument("--cli", help="Path to lceda-pro or easyeda-pro")
    args = parser.parse_args()
    try:
        report = read_project_component(
            args.project, args.designator, args.pcb, cli=args.cli, check_schematic=args.check_schematic,
        )
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"{exc}\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("connectionsMatch") is False:
        parser.exit(1, f"{args.designator}: PCB and schematic pin networks differ\n")


if __name__ == "__main__":
    main()
