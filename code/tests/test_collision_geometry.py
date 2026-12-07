from unittest import TestCase
from collision_geometry import body_rectangle, overlap


class BodyGeometryTests(TestCase):
    def test_front_reference_and_north_heading(self):
        polygon = body_rectangle(dict(xy=(0, 0), angle=0, length=4, width=2))
        self.assertEqual(polygon, [(1., 0.), (-1., 0.), (-1., -4.), (1., -4.)])

    def test_rotated_intersection_and_touching_edges(self):
        north = body_rectangle(dict(xy=(0, 2), angle=0, length=4, width=1))
        east = body_rectangle(dict(xy=(2, 0), angle=90, length=4, width=1))
        self.assertTrue(overlap(north, east)['overlap'])
        a = body_rectangle(dict(xy=(0, 0), angle=0, length=4, width=2))
        b = body_rectangle(dict(xy=(2, 0), angle=0, length=4, width=2))
        self.assertFalse(overlap(a, b)['overlap'])
