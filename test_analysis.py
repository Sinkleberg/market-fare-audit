import copy
import unittest

from analysis import audit, pair_audit, verify_pdf, with_boston


class FareAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit()
        cls.raw = cls.result["raw"]

    def audit_inputs(self, **changes):
        replacement = self.raw | changes
        rows, orphans = pair_audit(*(replacement[key] for key in ("fares", "airports", "markets", "carriers")))
        self.assertFalse(orphans)
        return {row["market_id"]: row for row in rows}

    def test_exact_public_scope_and_report_control(self):
        self.assertEqual((self.result["pair_count"], self.result["hold_count"]), (13, 2))
        self.assertEqual((len(self.result["pdf_spots"]), self.result["pdf_fields"]), (8, 72))
        self.assertEqual(len(self.raw["airports"]), 96)

    def test_city_market_reversal_validated_with_stable_pair_id(self):
        fares = copy.deepcopy(self.raw["fares"])
        row = next(r for r in fares if with_boston(r)[0] == "30397" and r["year"] == "2025")
        row["citymarketid_1"], row["citymarketid_2"] = row["citymarketid_2"], row["citymarketid_1"]
        row["city1"], row["city2"] = row["city2"], row["city1"]
        self.assertEqual(self.audit_inputs(fares=fares)["30397"]["status"], "Compare")

    def test_duplicate_one_quarter_blocks_comparison_even_if_same_fares(self):
        row = next(r for r in self.raw["fares"] if with_boston(r)[0] == "30397" and r["year"] == "2025")
        duplicate = self.audit_inputs(fares=[*self.raw["fares"], row])["30397"]
        self.assertEqual(duplicate["status"], "Hold")
        self.assertIn("2025 Q1 fare rows: 2", duplicate["reasons"])
        self.assertIsNone(duplicate["metrics"])

    def test_changed_id_stays_held_even_when_market_name_and_fare_match(self):
        fares = copy.deepcopy(self.raw["fares"])
        row = next(r for r in fares if with_boston(r)[0] == "30397" and r["year"] == "2025")
        row["citymarketid_1"] = "39999"
        rows = self.audit_inputs(fares=fares)
        self.assertEqual((rows["30397"]["status"], rows["39999"]["status"]), ("Hold", "Hold"))
        self.assertTrue(any("39999 matched 0 rows" in reason for reason in rows["39999"]["reasons"]))

    def test_missing_or_ambiguous_carrier_mapping_blocks_affected_rows(self):
        lookup = [r for r in self.raw["carriers"] if r["Code"] != "B6"]
        self.assertEqual(self.audit_inputs(carriers=lookup)["30397"]["status"], "Hold")
        duplicated = self.raw["carriers"] + [{"Code": "DL", "Description": "Conflicting synthetic alias"}]
        self.assertTrue(any("DL matched 2 rows" in r for r in self.audit_inputs(carriers=duplicated)["30397"]["reasons"]))

    def test_ambiguous_airport_id_disqualifies_segment_screen(self):
        airport = next(r for r in self.raw["airports"] if with_boston(r)[0] == "30397")
        ambiguous = self.audit_inputs(airports=self.raw["airports"] + [airport])["30397"]
        self.assertTrue(ambiguous["airport_warnings"])
        self.assertFalse(ambiguous["metrics"]["qualifies"])

    def test_priority_uses_both_periods_and_different_airline_roles(self):
        self.assertEqual(self.result["priority_market_id"], "30397")
        self.assertEqual(self.result["screen_count"], 1)
        row = self.audit_inputs()["30397"]
        self.assertEqual((row["periods"]["2024"]["gap"], row["periods"]["2025"]["gap"]), (197.19, 122.56))
        self.assertEqual(row["metrics"]["change_usd"], -21.45)
        self.assertEqual(row["airports"]["2025"]["boston"], ["BOS", "MHT", "PVD"])

    def test_pdf_control_fails_wrong_role_or_wrong_number(self):
        bad = copy.deepcopy(self.raw["spots"])
        bad[0]["low"] = "DL"
        with self.assertRaisesRegex(ValueError, "PDF and API differ"):
            verify_pdf(self.raw["fares"], bad)

    def test_census_scope_holds_the_two_observed_unmatched_markets(self):
        rows = self.audit_inputs()
        self.assertEqual(rows["33342"]["reasons"], ["2025 Q1 fare rows: 0"])
        self.assertEqual(rows["33044"]["reasons"], ["2024 Q1 fare rows: 0"])

    def test_normalized_yields_are_per_100_miles(self):
        atlanta = self.audit_inputs()["30397"]
        self.assertEqual((atlanta["periods"]["2024"]["per_100"], atlanta["periods"]["2025"]["per_100"]),
                         (27.23, 24.97))


if __name__ == "__main__":
    unittest.main()
