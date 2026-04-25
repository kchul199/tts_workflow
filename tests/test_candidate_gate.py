import unittest

from scripts.run_tts_candidate_gate import (
    build_metric_sections,
    determine_snapshot_status,
    evaluate_gate_rules,
)


class TestCandidateGate(unittest.TestCase):
    def test_gate_rules_pass_for_required_metrics(self):
        gate_spec = {
            "metrics": {
                "offline": [{"name": "mcd_like", "direction": "min", "threshold": 25.0, "required": True}],
                "runtime": [{"name": "health_ready", "direction": "max", "threshold": 1, "required": True}],
                "stability": [{"name": "e2e_smoke_pass", "direction": "max", "threshold": 1, "required": True}],
            }
        }
        metrics = {
            "offline": {"mcd_like": 12.5},
            "runtime": {"health_ready": 1},
            "stability": {"e2e_smoke_pass": 1},
        }
        results = evaluate_gate_rules(gate_spec, metrics)
        self.assertEqual(determine_snapshot_status(results), "passed")

    def test_gate_rules_fail_when_required_metric_missing(self):
        gate_spec = {
            "metrics": {
                "offline": [{"name": "mcd_like", "direction": "min", "threshold": 25.0, "required": True}],
                "runtime": [],
                "stability": [],
            }
        }
        metrics = {"offline": {}, "runtime": {}, "stability": {}}
        results = evaluate_gate_rules(gate_spec, metrics)
        self.assertEqual(results[0]["status"], "unavailable")
        self.assertEqual(determine_snapshot_status(results), "failed")

    def test_metric_section_builder_extracts_runtime_signals(self):
        metrics = build_metric_sections(
            acoustic_report={"avg_mcd_like": 10.0},
            semantic_report={"status": "passed", "avg_cer": 0.1, "avg_wer": 0.2},
            smoke_report={
                "status": "passed",
                "health": {"status": "healthy"},
                "sync": {"trace_event_count": 3, "response": {"latency_ms": 123}},
                "stream": {"trace_event_count": 4, "byte_length": 2048},
            },
        )
        self.assertEqual(metrics["runtime"]["health_ready"], 1)
        self.assertEqual(metrics["runtime"]["stream_byte_length"], 2048)
        self.assertEqual(metrics["stability"]["trace_lookup_pass"], 1)


if __name__ == "__main__":
    unittest.main()
