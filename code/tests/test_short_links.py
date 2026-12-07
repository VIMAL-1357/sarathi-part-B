from pathlib import Path
import tempfile
import unittest
from audit_short_junction_links import audit


class ShortLinkTests(unittest.TestCase):
    def test_only_short_external_priority_links_are_flagged(self):
        xml = '''<net>
          <junction id="a" type="priority"/><junction id="b" type="priority"/>
          <junction id="c" type="traffic_light"/>
          <edge id="short" from="a" to="b"><lane length="0.2"/></edge>
          <edge id="long" from="a" to="b"><lane length="12"/></edge>
          <edge id="signal" from="a" to="c"><lane length="0.2"/></edge>
          <edge id=":internal" function="internal"><lane length="0.1"/></edge>
        </net>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'net.xml'
            path.write_text(xml)
            self.assertEqual([r['edge'] for r in audit(path)['links']], ['short'])
        with self.assertRaises(ValueError):
            audit(Path('unused'), 0)
