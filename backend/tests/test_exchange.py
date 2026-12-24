import unittest
from types import SimpleNamespace

from app.services.fhir import lab_bundle
from app.services.hema_terms import normalize_lab, normalize_diagnosis


class ExchangeTest(unittest.TestCase):
    def lab(self, **overrides):
        data = dict(item_name="Custom", standard_code=None, unit=None, measured_at=None, value=0)
        return SimpleNamespace(**{**data, **overrides})

    def test_empty_bundle(self):
        self.assertEqual(len(lab_bundle([])["entry"]), 1)

    def test_reference_and_zero(self):
        patient, lab = lab_bundle([self.lab()])["entry"]
        self.assertEqual(patient["fullUrl"], lab["resource"]["subject"]["reference"])
        self.assertEqual(lab["resource"]["valueQuantity"], {"value": 0})
        self.assertNotIn("coding", lab["resource"]["code"])
        self.assertNotEqual(patient["fullUrl"], lab_bundle([])["entry"][0]["fullUrl"])

    def test_missing_value_and_invalid_date(self):
        for value in (None, float("nan"), float("inf")):
            obs = lab_bundle([self.lab(value=value, measured_at="2025-02-29")])["entry"][1]["resource"]
            self.assertIn("dataAbsentReason", obs)
            self.assertNotIn("valueQuantity", obs)
            self.assertNotIn("effectiveDateTime", obs)

    def test_times_and_units(self):
        for stamp, expected in [("2026-01-01 04:00", "2026-01-01"),
                                ("2026-02-01T12:00:00+08:00", "2026-02-01T12:00:00+08:00")]:
            obs = lab_bundle([self.lab(measured_at=stamp, unit="local")])["entry"][1]["resource"]
            self.assertEqual(obs["effectiveDateTime"], expected)
            self.assertEqual(obs["valueQuantity"]["unit"], "local")

    def test_term_boundaries(self):
        self.assertEqual(normalize_lab("Hemoglobin")["code"], "HGB")
        self.assertIsNone(normalize_lab("Hemoglobin custom")["code"])
        self.assertIsNone(normalize_diagnosis("summary")["code"])
        self.assertIsNone(normalize_diagnosis("small")["code"])
        self.assertEqual(normalize_diagnosis("Ph+ B-ALL")["code"], "HEM-BALL")
        self.assertEqual(normalize_diagnosis("MM随访")["code"], "HEM-MM")
