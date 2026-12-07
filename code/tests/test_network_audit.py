import tempfile
import unittest
from pathlib import Path

from audit_network_transitions import audit


class NetworkAuditTests(unittest.TestCase):
    def test_connection_flags_default_width_and_direction(self):
        xml = '''<net>
          <edge id="wide" to="j"><lane id="wide_0" width="7.5"/></edge>
          <edge id="normal" to="k"><lane id="normal_0"/></edge>
          <edge id=":j_0" function="internal"><lane id=":j_0_0" width="1"/></edge>
          <connection from="wide" to="normal" fromLane="0" toLane="0"/>
          <connection from="normal" to="wide" fromLane="0" toLane="0"/>
          <connection from=":j_0" to="normal" fromLane="0" toLane="0"/>
        </net>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'net.xml'
            path.write_text(xml)
            result = audit(path)
            self.assertEqual(result['flagged_connections'], 2)
            by_lane = {r['from_lane']: r for r in result['transitions']}
            self.assertTrue(by_lane['wide_0']['narrowing'])
            self.assertFalse(by_lane['normal_0']['narrowing'])
            self.assertEqual(by_lane['wide_0']['to_width_m'], 3.2)
            self.assertEqual(audit(path, 3)['flagged_connections'], 0)

    def test_invalid_threshold_rejected(self):
        with self.assertRaises(ValueError):
            audit(Path('unused'), 1)


if __name__ == '__main__':
    unittest.main()
