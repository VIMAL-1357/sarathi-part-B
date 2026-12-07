from pathlib import Path
import tempfile
import unittest

from triage_collision_locations import triage


class CollisionTriageTests(unittest.TestCase):
    def test_internal_subjunction_does_not_replace_physical_node(self):
        xml = '''<net>
          <junction id="cluster_a_b" type="priority" intLanes=":cluster_a_b_1_0"/>
          <junction id=":cluster_a_b_2_0" type="internal" intLanes=":cluster_a_b_1_0"/>
          <edge id=":cluster_a_b_1" function="internal"><lane id=":cluster_a_b_1_0"/></edge>
          <edge id="road"><lane id="road_0"/></edge>
        </net>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'net.xml'
            path.write_text(xml)
            rows = triage(path, [{'lane': ':cluster_a_b_1_0'}, {'lane': ':cluster_a_b_1_0'},
                                 {'lane': 'road_0'}, {'lane': 'missing'}])
        self.assertEqual(rows[0]['junction'], 'cluster_a_b')
        self.assertEqual(rows[0]['junction_type'], 'priority')
        self.assertEqual(rows[0]['events'], 2)
        self.assertEqual(rows[1]['classification'], 'external_lane')
        self.assertEqual(rows[2]['classification'], 'unmapped')


if __name__ == '__main__':
    unittest.main()
