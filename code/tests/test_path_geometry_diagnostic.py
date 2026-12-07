from unittest import TestCase
from path_geometry_diagnostic import offset_path
from run_path_conflicts import add_bit


class PathDiagnosticContract(TestCase):
    def test_endpoints_and_original_path_are_preserved(self):
        source=[(0.,0.),(5.,0.),(10.,0.)]
        self.assertEqual(offset_path(source,0.),source)
        self.assertEqual(offset_path(source,.25),[(0.,0.),(5.,.25),(10.,0.)])
        self.assertEqual(offset_path(source,-.25),[(0.,0.),(5.,-.25),(10.,0.)])
        self.assertEqual(source,[(0.,0.),(5.,0.),(10.,0.)])

    def test_invalid_geometry_cannot_be_written(self):
        for points,offset in [([],0.),([(0.,0.),(0.,0.)],.25),([(0.,0.),(1.,1.)],float('nan'))]:
            with self.assertRaises(ValueError):
                offset_path(points,offset)

    def test_sumo_request_index_zero_is_rightmost(self):
        self.assertEqual(add_bit('10000000',5),'10100000')
        self.assertEqual(add_bit('10000110',4),'10010110')
        self.assertEqual(add_bit('00000110',4),'00010110')
        self.assertEqual(add_bit('10010110',4),'10010110')
        with self.assertRaises(ValueError):
            add_bit('10000000',8)
