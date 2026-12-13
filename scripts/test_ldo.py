"""No network or EDA required. The integration suite separately re-extracts real PDFs."""

import json
from pathlib import Path
import tempfile
import unittest

from datasheets import ROOT, ordering, pin_table, parse_pdf
from electrical import FIELDS, assess, read_conditions
from ldo_report import html_report, markdown
from test_check_pinout import SA, SR, component


ALT = "AP7313-33SAG-7"
DOCS = json.loads((ROOT / "evidence" / "parsed.json").read_text(encoding="utf-8"))
LIGHT = read_conditions(ROOT / "examples" / "ap7333-power" / "conditions" / "light.json")


def result(part=ALT, **overrides):
    return assess("board", component(), [part], {**LIGHT, **overrides}, DOCS)["results"][0]


def check(item, key):
    return next(c["status"] for c in item["checks"] if c["key"] == key)


class ElectricalTests(unittest.TestCase):
    def test_different_family_same_pinout(self):
        r = result()
        self.assertEqual((r["status"], r["pinStatus"], r["source"]), ("pass", "pin_match", "AP7313"))
        self.assertEqual(len(r["checks"]), 12)
        self.assertEqual(r["metrics"]["loadMarginMa"], 50)
        self.assertEqual(r["metrics"]["dropoutMarginMv"], 1150)
        self.assertAlmostEqual(r["metrics"]["estimatedPowerMw"], 211.94625)
        self.assertAlmostEqual(r["metrics"]["estimatedJunctionC"], 68.872874, places=5)

    def test_load_limit_is_family_specific(self):
        for part, limit in ((ALT, 150), (SA, 300)):
            with self.subTest(part=part):
                self.assertEqual(check(result(part, loadMa=limit), "load"), "pass")
                self.assertEqual(check(result(part, loadMa=limit+0.01), "load"), "conflict")
        self.assertEqual(result(ALT, loadMa=200)["status"], "conflict")
        self.assertEqual(result(SA, loadMa=200)["status"], "pass")

    def test_recommended_voltage_not_absolute_max(self):
        self.assertEqual(check(result(vinMaxV=6), "input"), "pass")
        self.assertEqual(check(result(vinMaxV=6.1), "input"), "conflict")
        self.assertEqual(check(result(vinMinV=1.9), "input"), "conflict")

    def test_no_extrapolation_of_margins_beyond_ratings(self):
        for conditions in ({"loadMa": 200}, {"vinMaxV": 6.5}, {"vinMinV": 3.1}):
            with self.subTest(conditions=conditions):
                r = result(**conditions)
                self.assertEqual(r["status"], "conflict")
                self.assertNotIn("estimatedPowerMw", r["metrics"])
                self.assertNotIn("estimatedJunctionC", r["metrics"])
                self.assertNotIn("dropoutMarginMv", r["metrics"])
                self.assertNotIn("estimatedErrorPct", r["metrics"])

    def test_wrong_nominal_even_when_pins_match(self):
        r = result("AP7333-30SAG-7")
        self.assertEqual((r["pinStatus"], check(r, "output")), ("pin_match", "conflict"))
        self.assertEqual(result(voutV=3)["status"], "conflict")

    def test_pin_conflict_dominates_missing_load(self):
        r = result(SR, loadMa=None)
        self.assertEqual((r["pinStatus"], r["status"]), ("pin_conflict", "conflict"))
        self.assertNotIn("estimatedPowerMw", r["metrics"])

    def test_rating_must_be_applicable_to_voltage_and_temperature(self):
        self.assertEqual(check(result("AP7333-18SAG-7"), "dropout"), "needs_review")
        self.assertEqual(check(result(ambientC=60), "dropout"), "needs_review")
        self.assertEqual(check(result(ambientC=86), "ambient"), "conflict")
        self.assertEqual(check(result(ambientC=-41), "ambient"), "conflict")

    def test_uses_max_dropout_and_flags_insufficient_headroom(self):
        self.assertEqual(check(result(vinMinV=3.5), "dropout"), "needs_review")
        self.assertEqual(check(result(vinMinV=3.6), "dropout"), "pass")
        self.assertEqual(check(result(vinMinV=3.2), "dropout"), "conflict")

    def test_tight_tolerance_and_no_load_cannot_silently_pass(self):
        self.assertEqual(check(result(tolerancePct=1), "accuracy"), "needs_review")
        self.assertEqual(check(result(loadMa=0), "accuracy"), "needs_review")
        self.assertEqual(check(result(loadMa=0), "load"), "pass")

    def test_packaged_thermal_limits_are_distinct(self):
        self.assertEqual(check(result(SA, loadMa=300, vinMaxV=6), "power"), "conflict")
        self.assertEqual(check(result(SA, loadMa=250), "junction"), "needs_review")
        self.assertEqual(check(result(ambientC=45), "power"), "needs_review")
        self.assertGreater(result(SR)["metrics"]["estimatedJunctionC"], result(SA)["metrics"]["estimatedJunctionC"])

    def test_capacitor_recommendations(self):
        for key, value in (("cinUf", 0.9), ("coutUf", 4.8), ("coutDielectric", "Y5V"),
                           ("coutEsrMohm", 201), ("coutEsrMohm", 9)):
            with self.subTest(key=key, value=value):
                self.assertEqual(result(**{key: value})["status"], "needs_review")
        self.assertEqual(result(coutUf=4.7, coutDielectric="x5r", coutEsrMohm=200)["status"], "pass")

    def test_each_missing_field_blocks_a_pass(self):
        for field in FIELDS:
            with self.subTest(field=field):
                r = result(**{field: None})
                self.assertEqual(r["status"], "needs_review")
                self.assertIn(FIELDS[field], r["checks"][0]["detail"])

    def test_missing_manual_or_unsupported_suffix_not_guessed(self):
        for part in ("AP7313-33", "AP7313-35SAG-7", "AP7333-33SAG-13", "UNKNOWN"):
            with self.subTest(part=part):
                self.assertEqual(result(part)["checks"], [])
                self.assertEqual(result(part)["status"], "needs_review")
        for source in DOCS:
            one_doc = assess("x", component(), [ALT], LIGHT, {source: DOCS[source]})
            self.assertEqual(one_doc["status"], "needs_review")

    def test_board_mismatch_does_not_get_an_electrical_verdict(self):
        bad = component()
        bad["schematicManufacturerPart"] = ALT
        r = assess("board", bad, [ALT], LIGHT, DOCS)["results"][0]
        self.assertEqual((r["status"], r["checks"]), ("needs_review", []))


class InputAndReportTests(unittest.TestCase):
    def test_invalid_conditions_fail_before_eda(self):
        for data in ("[]", '{"loadMa": true}', '{"loadMa":-1}', '{"loadMa":1,"loadMa":2}',
                     '{"loadMa":"100"}', '{"loadMa":NaN}', '{"loadMa":Infinity}', '{"vinMinV":6,"vinMaxV":5}',
                     '{"loadA":1}', '{"voutV":0}', '{"tolerancePct":100}'):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "bad.json"
                path.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_conditions(path)

    def test_wrong_pdf_never_falls_back_to_builtin_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "AP7333.pdf"
            path.write_bytes(b"wrong revision")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                parse_pdf(path)

    def test_incomplete_ordering_and_duplicate_pins_rejected(self):
        with self.assertRaises(ValueError):
            ordering("10 : 1.0V", "AP7333")
        with self.assertRaises(ValueError):
            pin_table("Description SOT23 SOT23R IN 1 3 OUT 1 2 GND 3 1 end")

    def test_batch_priority_and_distinct_evidence_pages(self):
        report = assess("x", component(), [ALT, SR, "AP7313"], LIGHT, DOCS)
        self.assertEqual(report["status"], "conflict")
        for body in (markdown(report), html_report(report)):
            for expected in ("AP7313.pdf#page=10", "AP7333.pdf#page=9", "AP7333.pdf#page=3", "AP7313.pdf#page=5",
                             "持续负载余量 50 mA", "焊盘 1、3", "待确认"):
                self.assertIn(expected, body)

    def test_report_escapes_untrusted_text(self):
        report = assess("<script>demo()</script>", component(), [ALT, "x|[bad](url)"],
                        {**LIGHT, "note": "<img src=x> &"}, DOCS)
        body = html_report(report)
        self.assertNotIn("<script>", body)
        self.assertNotIn("<img ", body)
        self.assertIn("&lt;img src=x&gt;", body)
        self.assertIn(r"X\|\[BAD\]", markdown(report))


if __name__ == "__main__":
    unittest.main()
