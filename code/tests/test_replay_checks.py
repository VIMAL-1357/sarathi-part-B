from unittest import TestCase
from replay_checks import numeric_close


class ReplayComparisonTests(TestCase):
    def test_live_tuple_matches_json_coordinate_list(self):
        self.assertTrue(numeric_close({'xy':(1.,2.)},{'xy':[1.,2.]}))

    def test_precision_noise_is_bounded(self):
        self.assertTrue(numeric_close(1000.,1000.+1e-9))
        self.assertFalse(numeric_close(1000.,1000.+1e-4))

    def test_missing_vehicle_or_different_signal_cannot_match(self):
        self.assertFalse(numeric_close({'a':1,'b':2},{'a':1}))
        self.assertFalse(numeric_close({'state':'Gr'},{'state':'rG'}))
        self.assertFalse(numeric_close([1,2],[1]))

    def test_nonfinite_telemetry_cannot_match(self):
        self.assertFalse(numeric_close(float('nan'),float('nan')))
        self.assertFalse(numeric_close(float('inf'),float('inf')))
