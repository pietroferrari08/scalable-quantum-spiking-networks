import unittest

from sqsn.forecast import CONFIGURATIONS, forecast


def workload(epoch_seconds=1, peak=200_000_000):
    rows = [{"kind": "sustained_total", "elapsed_s": 601, "rss_bytes": peak, "rounds": 1},
            {"kind": "load", "elapsed_s": 3}]
    for task, family, width, memories, feedback in CONFIGURATIONS:
        cell = {"task": task, "family": family, "width": width, "memories": memories, "r": feedback,
                "fit_feature_s": 0.1, "val_feature_s": 0.05, "heads_s": 0.001, "updates_s": 10_000,
                "fit_examples": 1024 if task == "xor" else 6483,
                "validation_examples": 512 if task == "xor" else 1673}
        rows.append({"kind": "reservoir", **cell})
        if family != "count":
            rows.append({"kind": "sustained_reservoir", "round": 1, **cell})
    rows += [{"kind": "epoch", "index": i, "elapsed_s": epoch_seconds} for i in range(1, 13)]
    rows += [{"kind": "validation", "index": i, "elapsed_s": 0.1} for i in (3, 6, 9, 12)]
    rows += [{"kind": "sustained_epoch", "round": 1, "elapsed_s": epoch_seconds},
             {"kind": "sustained_validation", "round": 1, "elapsed_s": 0.1}]
    return rows


class ForecastTests(unittest.TestCase):
    def test_sustained_record_and_complete_workload_required(self):
        data = workload()
        with self.assertRaises(ValueError):
            forecast(data[1:], 1000)
        with self.assertRaises(ValueError):
            forecast(data[:3] + data[4:], 1000)
        with self.assertRaises(ValueError):
            forecast(data[:-1], 1000)

    def test_safety_margin_and_capacity_failure(self):
        accepted = forecast(workload(), 1000)
        self.assertTrue(accepted["time_and_measured_rss_within_caps"])
        self.assertEqual(accepted["phase_seconds"]["replay_audit"], 36000)
        over = forecast(workload(epoch_seconds=40), 1000)
        self.assertFalse(over["time_and_measured_rss_within_caps"])
        self.assertGreater(over["development_family_seconds"]["shd/SNN"], 5400)
        self.assertFalse(forecast(workload(peak=3*2**30 + 1), 1000)["time_and_measured_rss_within_caps"])
