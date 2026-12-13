"""Regression checks for the pinout decision, independent of the EDA desktop."""

import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

from check_pinout import EVIDENCE, compare_pinout, load_evidence
from read_component import call_cli, pin_networks, read_component


SA = "AP7333-33SAG-7"
SR = "AP7333-33SRG-7"


def component(nets=("5V", "3V3", "GND"), part=SA):
    pins = [{"number": str(i), "net": net} for i, net in enumerate(nets, 1)]
    names = ("GND", "OUT", "VIN") if part == SR else ("VIN", "OUT", "GND")
    return {
        "pcb": "PCB1", "schematic": "Schematic1", "designator": "U1",
        "manufacturerPart": part, "footprint": "SOT-23-3",
        "schematicManufacturerPart": part, "schematicFootprint": "SOT-23-3",
        "footprintId": "fp1", "schematicFootprintId": "fp1",
        "schematicPinNames": dict(zip(("1", "2", "3"), names)),
        "pads": pins, "schematicPins": [pin.copy() for pin in pins],
    }


class PinoutTests(unittest.TestCase):
    def setUp(self):
        self.evidence = load_evidence(EVIDENCE)

    def test_swapped_pins_have_the_actual_board_nets(self):
        report = compare_pinout(component(), SR, self.evidence)
        self.assertEqual(report["status"], "pin_conflict")
        self.assertEqual([(p["number"], p["net"], p["originalRole"], p["candidateRole"], p["match"])
                          for p in report["pins"]], [
            ("1", "5V", "IN", "GND", False),
            ("2", "3V3", "OUT", "OUT", True),
            ("3", "GND", "GND", "IN", False),
        ])

    def test_original_package_and_renamed_networks_are_read_from_the_board(self):
        board = component(("RETURN_A", "OUTPUT_B", "INPUT_C"), SR)
        board["pads"].reverse()
        report = compare_pinout(board, SA, self.evidence)
        conflicts = [(p["net"], p["originalRole"], p["candidateRole"]) for p in report["pins"] if not p["match"]]
        self.assertEqual(conflicts, [("RETURN_A", "GND", "IN"), ("INPUT_C", "IN", "GND")])

    def test_same_pinout_is_only_a_pin_match(self):
        report = compare_pinout(component(), SA, self.evidence)
        self.assertEqual(report["status"], "pin_match")
        self.assertEqual(len(report["pins"]), 3)
        self.assertTrue(all(p["match"] for p in report["pins"]))

    def test_stale_schematic_with_identical_nets_cannot_pass(self):
        board = component()
        board["schematicManufacturerPart"] = SR
        report = compare_pinout(board, SA, self.evidence)
        self.assertEqual(report["status"], "needs_review")
        self.assertEqual(report["pins"], [])
        self.assertTrue(any(SA in issue and SR in issue for issue in report["issues"]))

    def test_missing_or_inconsistent_identity_requires_review(self):
        for field, value in (("schematicManufacturerPart", None), ("schematicFootprint", "SOT-89"),
                             ("footprintId", None), ("schematicFootprintId", "fp2"),
                             ("footprint", " "), ("schematicFootprint", None), ("manufacturerPart", " ")):
            with self.subTest(field=field, value=value):
                board = component()
                board[field] = value
                report = compare_pinout(board, SA, self.evidence)
                self.assertEqual(report["status"], "needs_review")
                self.assertTrue(report["issues"])

    def test_schematic_pin_functions_must_agree_with_original_datasheet(self):
        for name in ("GND", None, "P1"):
            with self.subTest(name=name):
                board = component()
                board["schematicPinNames"]["1"] = name
                report = compare_pinout(board, SA, self.evidence)
                self.assertEqual(report["status"], "needs_review")
                self.assertIn("1 脚", report["issues"][0])
                self.assertEqual(report["pins"], [])

    def test_known_aliases_and_case_are_accepted(self):
        board = component()
        board["schematicManufacturerPart"] = SA.lower()
        board["schematicPinNames"] = {"1": " IN ", "2": "vout", "3": "GND"}
        self.assertEqual(compare_pinout(board, SA.lower(), self.evidence)["status"], "pin_match")

    def test_missing_or_incomplete_evidence_requires_review(self):
        damaged = load_evidence(EVIDENCE)
        del damaged["pinouts"]["SOT23R"]["3"]
        for part, candidate, evidence in [(SA, "AP7333-33", self.evidence), (None, SR, self.evidence), (SA, SR, damaged)]:
            with self.subTest(part=part, candidate=candidate):
                report = compare_pinout(component(part=part), candidate, evidence)
                self.assertEqual(report["status"], "needs_review")
                self.assertTrue(report["issues"])

    def test_missing_page_cannot_produce_an_evidence_backed_verdict(self):
        del self.evidence["datasheet"]["pinoutPage"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "missing-page.json"
            path.write_text(json.dumps(self.evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "页码"):
                load_evidence(path)

    def test_invalid_digest_or_duplicate_json_pin_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.json"
            self.evidence["datasheet"]["sha256"] = "invalid"
            path.write_text(json.dumps(self.evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                load_evidence(path)
            path.write_text('{"pinouts":{"SOT23":{"1":"GND","1":"IN"}}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "重复字段"):
                load_evidence(path)

    def test_inconsistent_or_ambiguous_board_connections_require_review(self):
        mismatch = component()
        mismatch["schematicPins"][0]["net"] = "OTHER"
        duplicate = component()
        duplicate["pads"].append(duplicate["pads"][0].copy())
        for board in (mismatch, duplicate, component((None, "3V3", "GND")),
                      component((" ", "3V3", "GND")), component(("N1", "N2", "N1"))):
            with self.subTest(pads=board["pads"]):
                report = compare_pinout(board, SR, self.evidence)
                self.assertEqual(report["status"], "needs_review")
                self.assertEqual(report["pins"], [])


class ReaderTests(unittest.TestCase):
    def test_network_comparison_counts_duplicates(self):
        pins = component()["pads"]
        self.assertEqual(pin_networks(pins), pin_networks(pins[::-1]))
        self.assertNotEqual(pin_networks(pins), pin_networks(pins + [pins[0]]))

    @patch("read_component.subprocess.run")
    def test_malformed_cli_responses_are_reported(self, run):
        for output in ("bad JSON", "null", "[]", '{"ok": true}', '{"ok": false, "error": "failure"}'):
            with self.subTest(output=output):
                run.return_value = CompletedProcess([], 0, output, "")
                with self.assertRaisesRegex(RuntimeError, "EDA CLI invoke"):
                    call_cli("lceda-pro", "invoke")

    @patch("read_component.call_cli")
    def test_reader_never_closes_existing_or_visible_sessions(self, cli):
        for session in ({"sessionId": 1, "headless": True}, {"sessionId": 2, "headless": False}):
            with self.subTest(session=session):
                cli.reset_mock()
                cli.side_effect = [[{"sessionId": 1}], session]
                with self.assertRaisesRegex(RuntimeError, "new hidden session"):
                    read_component("eda", Path("board.eprj3"), "U1", "PCB1")
                self.assertEqual(cli.call_count, 2)

    @patch("read_component.call_cli")
    def test_invalid_component_data_closes_only_the_new_hidden_session(self, cli):
        project = Path("board.eprj3").resolve()
        session = {"sessionId": 2, "headless": True, "path": str(project)}
        for result in (None, {"designator": "U1"}, {**component(), "pads": [{"number": 1}]}):
            with self.subTest(result=result):
                cli.side_effect = [[{"sessionId": 1}], session, result, None]
                with self.assertRaisesRegex(RuntimeError, "EDA CLI"):
                    read_component("eda", project, "U1", "PCB1", check_schematic=True)
                cli.assert_called_with("eda", "session", "close", "--session", "2", "--destroy")


if __name__ == "__main__":
    unittest.main()
