from unittest import TestCase
from analyze_junction_rear_clearance import rear_clearance


class RearClearanceAnalysisTests(TestCase):
    def test_requires_known_type_and_outgoing_edge(self):
        sample = dict(road='out', type='bus', position=5.)
        result = rear_clearance(sample, 'node', {'out': 'node'}, {'bus': 12.})
        self.assertTrue(result['rear_not_past_outgoing_start'])
        self.assertEqual(result['rear_distance_past_outgoing_start_m'], -7.)
        self.assertIsNone(rear_clearance(sample, 'other', {'out': 'node'}, {'bus': 12.}))
        self.assertIsNone(rear_clearance(sample, 'node', {'out': 'node'}, {}))
        sample['position'] = 12.
        self.assertFalse(rear_clearance(sample, 'node', {'out': 'node'}, {'bus': 12.})['rear_not_past_outgoing_start'])
