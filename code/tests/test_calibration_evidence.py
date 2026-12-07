import copy
from unittest import TestCase
from calibration_evidence import validate


class CalibrationEvidenceTests(TestCase):
    def test_complete_counts_need_sources_and_valid_units(self):
        source = dict(source_reference='field notebook', observed_at='2026-12-06T08:00:00')
        record = dict(geometry=dict(**source, turning_path_reference='survey sketch', approaches=[dict(edge_id='in', lane_widths_m=[3.2])]),
                      control=dict(**source, type='priority', right_of_way_description='in yields to crossing road'), traffic=dict(**source, interval_s=900,
                      turning_counts=[dict(from_edge='in', to_edge='out', counts_by_class={'car': 0})]))
        self.assertEqual(validate(record, {'in'}, {('in', 'out')}, {'car'}), [])
        invalid = copy.deepcopy(record)
        invalid['geometry']['approaches'][0]['lane_widths_m'] = [float('nan')]
        invalid['traffic']['source_reference'] = None
        invalid['traffic']['turning_counts'][0]['counts_by_class']['car'] = -1
        self.assertEqual(len(validate(invalid, {'in'}, {('in', 'out')}, {'car'})), 3)

    def test_empty_template_is_not_calibration_ready(self):
        self.assertTrue(validate({}, {'in'}, {('in', 'out')}, {'car'}))
