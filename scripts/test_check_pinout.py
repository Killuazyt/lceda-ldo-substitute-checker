"""Regression checks for the pinout decision, independent of the EDA desktop."""

import json
from pathlib import Path
import tempfile
import unittest

from check_pinout import EVIDENCE, compare_pinout, load_evidence


SA = "AP7333-33SAG-7"
SR = "AP7333-33SRG-7"


def component(nets=("5V", "3V3", "GND"), part=SA):
    pins = [{"number": str(i), "net": net} for i, net in enumerate(nets, 1)]
    return {
        "pcb": "PCB1", "schematic": "Schematic1", "designator": "U1",
        "manufacturerPart": part, "footprint": "SOT-23-3",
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

    def test_inconsistent_or_ambiguous_board_connections_require_review(self):
        mismatch = component()
        mismatch["schematicPins"][0]["net"] = "OTHER"
        duplicate = component()
        duplicate["pads"].append(duplicate["pads"][0].copy())
        for board in (mismatch, duplicate, component((None, "3V3", "GND")), component(("N1", "N2", "N1"))):
            with self.subTest(pads=board["pads"]):
                report = compare_pinout(board, SR, self.evidence)
                self.assertEqual(report["status"], "needs_review")
                self.assertEqual(report["pins"], [])


if __name__ == "__main__":
    unittest.main()
