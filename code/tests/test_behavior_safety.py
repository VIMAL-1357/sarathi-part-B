from pathlib import Path
import tempfile
import unittest
from audit_behavior_safety import audit


class BehaviorSafetyTests(unittest.TestCase):
    def test_flags_subsecond_gap_and_preserves_explicit_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'types.xml'
            xml = '<additional><vType id="risk" jmTimegapMinor="0.5"/><vType id="reference" jmTimegapMinor="1"/><vType id="default"/></additional>'
            path.write_text(xml)
            result = audit(path)
            self.assertFalse(result['conservative_gap_check_passed'])
            self.assertEqual([r['vehicle_type'] for r in result['findings']], ['risk'])
            self.assertEqual(path.read_text(), xml)
