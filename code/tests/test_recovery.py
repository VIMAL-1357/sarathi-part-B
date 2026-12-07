import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from saarathi.recovery import queue_recovery


class RecoveryTests(unittest.TestCase):
    def test_nonfinite_parameters_cannot_claim_recovery(self):
        for kwargs in (dict(relative_tolerance=float('inf')), dict(stable_s=float('nan')),
                       dict(absolute_tolerance_pcu=float('nan'))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                queue_recovery([], [], 0, 600, **kwargs)

    def test_nan_queue_is_not_treated_as_recovered(self):
        series = [dict(time_s=i, queue_pcu=float('nan')) for i in range(40)]
        with self.assertRaises(ValueError):
            queue_recovery(series, series, 0, 39)

    def test_unfinished_ambulance_is_censored(self):
        self.assertIsNone(queue_recovery([], [], -1, 600))

    def test_no_extrapolation_for_undrained_treatment(self):
        series = [dict(time_s=i, queue_pcu=0) for i in range(1, 6)]
        self.assertIsNone(queue_recovery(series, series, 1, 40, stable_s=30))

    def test_drained_future_has_zero_queue(self):
        series = [dict(time_s=i, queue_pcu=0) for i in range(1, 6)]
        self.assertEqual(queue_recovery(series, series, 1, 40, stable_s=30,
            reference_drained=True, treatment_drained=True), 0)

    def test_threshold_violation_restarts_stability_window(self):
        ref = [dict(time_s=i, queue_pcu=0) for i in range(1, 9)]
        on = [dict(time_s=i, queue_pcu=5 if i==3 else 0) for i in range(1, 9)]
        self.assertEqual(queue_recovery(ref, on, 1, 8, stable_s=4), 3)

    def test_missing_sample_breaks_continuity(self):
        series = [dict(time_s=i, queue_pcu=0) for i in (1,2,4,5)]
        self.assertIsNone(queue_recovery(series, series, 1, 5, stable_s=3))
