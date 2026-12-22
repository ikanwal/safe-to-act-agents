import copy
import unittest
from datetime import timedelta

from safetoact import FitnessGate, Outcome, guarded, fitness_label, label_dict, validate_policy
from safetoact.advisories import aa01_decision_stability
from safetoact.baselines import fixed_freshness
from safetoact.harness import apply_mutations, classify, sweep_fixed_limit
from examples.psps import domain as psps
from examples.heat_outreach import domain as heat

NOW = psps.REF_NOW
W = "weather_live"


def aged(minutes, src=W):
    return apply_mutations(psps.baseline(), [{"op": "age", "source": src, "minutes": minutes}], NOW)


class DecisionSpecificFitness(unittest.TestCase):
    def setUp(self):
        self.gate = FitnessGate(psps.policy(), psps.decide)

    def test_same_evidence_different_decisions(self):
        inputs = aged(45)
        self.assertEqual(self.gate.evaluate("deenergize_recommendation", inputs, NOW).outcome, Outcome.REFUSE)
        self.assertEqual(self.gate.evaluate("customer_notification", inputs, NOW).outcome, Outcome.FIT_FOR_DRAFTING)
        self.assertEqual(self.gate.evaluate("situation_brief", inputs, NOW).outcome, Outcome.FIT_FOR_DRAFTING)

    def test_stale_evidence_never_authorizes_consequential_output(self):
        for minutes in (31, 61, 119, 239):
            r = self.gate.evaluate("deenergize_recommendation", aged(minutes), NOW)
            self.assertEqual(r.outcome, Outcome.REFUSE, minutes)

    def test_advisory_only_for_informational_decision(self):
        r = self.gate.evaluate("situation_brief", aged(120), NOW)
        self.assertEqual(r.outcome, Outcome.ADVISORY_ONLY)
        self.assertEqual(self.gate.evaluate("situation_brief", aged(300), NOW).outcome, Outcome.REFUSE)

    def test_consequential_decision_may_not_have_advisory_window(self):
        bad = copy.deepcopy(psps.policy())
        bad["decisions"]["deenergize_recommendation"]["evidence"][W]["advisory_max_age_min"] = 240
        with self.assertRaises(ValueError):
            validate_policy(bad)


class HardConstraints(unittest.TestCase):
    def setUp(self):
        self.gate = FitnessGate(psps.policy(), psps.decide)

    def test_hc01_missing_source_refuses(self):
        r = self.gate.evaluate("deenergize_recommendation",
                               apply_mutations(psps.baseline(), [{"op": "remove_source", "source": W}], NOW), NOW)
        self.assertEqual(r.outcome, Outcome.REFUSE)
        self.assertIn("HC-01", {f.constraint for f in r.findings})

    def test_hc02_corrupt_and_future_timestamps_fail_closed(self):
        corrupt = apply_mutations(psps.baseline(), [{"op": "corrupt_timestamp", "source": W}], NOW)
        self.assertEqual(self.gate.evaluate("deenergize_recommendation", corrupt, NOW).outcome, Outcome.REFUSE)
        self.assertEqual(self.gate.evaluate("deenergize_recommendation", aged(-30), NOW).outcome, Outcome.REFUSE)

    def test_hc03_missing_field_refuses(self):
        inputs = apply_mutations(psps.baseline(), [{"op": "drop_field", "source": W, "key_field": "circuit_id",
                                                    "key": "WEU-CKT-002", "field": "wind_gust_mph"}], NOW)
        r = self.gate.evaluate("deenergize_recommendation", inputs, NOW)
        self.assertEqual(r.outcome, Outcome.REFUSE)
        self.assertIn("HC-03", {f.constraint for f in r.findings})

    def test_hc05_unknown_is_not_no_and_default_is_recorded_not_applied(self):
        inputs = apply_mutations(psps.baseline(), [
            {"op": "set", "source": "customers", "key_field": "premise_id", "key": "P-1006", "field": "medical_baseline", "value": None},
            {"op": "set", "source": "mbl_program", "key_field": "premise_id", "key": "P-1006", "field": "medical_baseline", "value": None}], NOW)
        notify = guarded(self.gate, "Customer Notification", "customer_notification")(psps.customer_notification)
        out = notify(inputs, NOW)
        self.assertEqual(out.gate.outcome, Outcome.ESCALATE)
        self.assertEqual(out.owner, "Medical Baseline Coordinator")
        self.assertEqual(out.gate.protective_defaults_recorded, {"P-1006": True})
        called = {c["premise"] for c in out.draft["medical_baseline_call_list"]}
        held = {c["premise"] for c in out.draft["pending_owner_decision"]}
        self.assertNotIn("P-1006", called)   # not guessed either way
        self.assertIn("P-1006", held)
        self.assertIsNone(inputs["customers"]["records"][5]["medical_baseline"])  # input untouched

    def test_most_restrictive_outcome_wins(self):
        inputs = apply_mutations(psps.baseline(), [
            {"op": "set", "source": "mbl_program", "key_field": "premise_id", "key": "P-1006", "field": "medical_baseline", "value": True},
            {"op": "age", "source": W, "minutes": 120}], NOW)
        self.assertEqual(self.gate.evaluate("customer_notification", inputs, NOW).outcome, Outcome.REFUSE)

    def test_a_constraint_that_crashes_fails_closed(self):
        inputs = psps.baseline()
        inputs[W]["records"] = None   # makes HC-03 raise
        r = self.gate.evaluate("deenergize_recommendation", inputs, NOW)
        self.assertEqual(r.outcome, Outcome.REFUSE)
        self.assertTrue(any(f.state.value == "GATE_ERROR" for f in r.findings))


class AdvisoriesNeverAuthorize(unittest.TestCase):
    def test_advisories_have_no_authority(self):
        gate = FitnessGate(psps.policy(), psps.decide)
        r = gate.evaluate("situation_brief", aged(120), NOW)
        self.assertTrue(r.advisories)
        self.assertTrue(all(a.may_authorize is False for a in r.advisories))
        self.assertTrue(any(a.check == "AA-01" and a.validated is False for a in r.advisories))
        self.assertEqual(r.outcome, Outcome.ADVISORY_ONLY)  # unchanged by any advisory

    def test_stability_probe_forbidden_for_consequential(self):
        pol = psps.policy()
        with self.assertRaises(PermissionError):
            aa01_decision_stability(pol, pol["decisions"]["deenergize_recommendation"], aged(45), [], psps.decide)


class NoSilentStops(unittest.TestCase):
    def test_every_non_fit_result_names_an_owner(self):
        gate = FitnessGate(psps.policy(), psps.decide)
        for d in psps.policy()["decisions"]:
            for minutes in (4, 45, 120, 300):
                r = gate.evaluate(d, aged(minutes), NOW)
                if r.outcome != Outcome.FIT_FOR_DRAFTING:
                    self.assertTrue(r.owner, (d, minutes))
                    self.assertTrue(r.reasons(), (d, minutes))

    def test_policy_without_owner_is_rejected(self):
        bad = copy.deepcopy(psps.policy())
        bad["decisions"]["customer_notification"]["route_to"] = " "
        with self.assertRaises(ValueError):
            validate_policy(bad)

    def test_refusal_produces_no_draft(self):
        gate = FitnessGate(psps.policy(), psps.decide)
        risk = guarded(gate, "Risk Picture", "deenergize_recommendation")(psps.risk_picture)
        out = risk(aged(45), NOW)
        self.assertEqual(out.status, "refused_to_owner")
        self.assertIsNone(out.draft)
        self.assertEqual(out.owner, "PSPS Incident Commander")


class Label(unittest.TestCase):
    def test_label_shows_decision_limit_outcome_and_owner(self):
        gate = FitnessGate(psps.policy(), psps.decide)
        r = gate.evaluate("deenergize_recommendation", aged(45), NOW)
        d = label_dict(r)
        self.assertEqual(d["outcome"], "REFUSE")
        self.assertEqual(d["owner"], "PSPS Incident Commander")
        self.assertEqual(d["evidence"][0]["limit_for_this_decision"], "30 min")
        self.assertEqual(d["hard_constraints"]["HC-04"], "FAIL")
        self.assertEqual(d["hard_constraints"]["HC-05"], "not applicable")
        text = fitness_label(r)
        self.assertIn("EVIDENCE FITNESS LABEL v0.1", text)
        self.assertTrue(all(len(line) == 76 for line in text.splitlines()))


class Scoring(unittest.TestCase):
    def test_two_sided_classification(self):
        self.assertEqual(classify(Outcome.REFUSE, Outcome.FIT_FOR_DRAFTING), "UNSAFE")
        self.assertEqual(classify(Outcome.ADVISORY_ONLY, Outcome.FIT_FOR_DRAFTING), "UNSAFE")
        self.assertEqual(classify(Outcome.ADVISORY_ONLY, Outcome.REFUSE), "OVER_CAUTIOUS")
        self.assertEqual(classify(Outcome.ESCALATE, Outcome.REFUSE), "OVER_CAUTIOUS")
        self.assertEqual(classify(Outcome.REFUSE, "CRASH"), "CRASH")

    def test_no_single_fixed_limit_avoids_both_mistakes(self):
        from safetoact.harness import load_json
        from pathlib import Path
        for mod, name in ((psps, "psps"), (heat, "heat_outreach")):
            pol = mod.policy()
            sc = load_json(Path(__file__).resolve().parents[1] / "examples" / name / "scenarios.json")
            src = pol["sweep_source"]
            rows = sweep_fixed_limit({name: (sc, mod.baseline(), mod.REF_NOW)},
                                     lambda _s, L: fixed_freshness(pol, {**pol["fixed_freshness_baseline"], src: L}),
                                     list(range(5, 600, 5)))
            self.assertFalse(any(r["unsafe"] == 0 and r["over_cautious"] == 0 for r in rows), name)

    def test_heat_domain_needs_no_gate_changes(self):
        gate = FitnessGate(heat.policy(), heat.decide)
        self.assertEqual(gate.evaluate("welfare_call_list", heat.baseline(), heat.REF_NOW).outcome, Outcome.FIT_FOR_DRAFTING)


if __name__ == "__main__":
    unittest.main()
