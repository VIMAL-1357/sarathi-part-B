"""Guard the scope and connectivity of the experimental fan-out correction."""
import sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from single_turn_path import single_turn_path,NODE,INCOMING,OUTGOING
class SingleTurnPathTests(unittest.TestCase):
    def test_only_target_internal_geometry_changes_and_connections_resolve(self):
        source=ROOT/'scenarios/old_airport_road/corridor.net.xml'
        before=ET.parse(source).getroot()
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'net.xml';single_turn_path(source,output);after=ET.parse(output).getroot()
        def unrelated(root):
            return [ET.tostring(e) for e in root if not
                (e.tag=='edge' and e.get('id')==':'+NODE+'_2' or
                 e.tag=='junction' and e.get('id')==NODE or
                 e.tag=='connection' and (e.get('from')==':'+NODE+'_2' or
                   e.get('from')==INCOMING and e.get('to')==OUTGOING))]
        self.assertEqual(unrelated(before),unrelated(after))
        lanes={l.get('id') for e in after.findall('edge') for l in e.findall('lane')}
        for c in after.findall('connection'):
            self.assertIn(c.get('from')+'_'+c.get('fromLane'),lanes)
            self.assertIn(c.get('to')+'_'+c.get('toLane'),lanes)
            if c.get('via'):self.assertIn(c.get('via'),lanes)
        turns=[c for c in after.findall('connection') if c.get('from')==INCOMING and c.get('to')==OUTGOING]
        self.assertEqual(len(turns),1)
        self.assertEqual(turns[0].get('toLane'),'1')
    def test_rejects_unrecognized_input_without_writing_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'source.xml';output=Path(folder)/'output.xml';source.write_text('<net/>')
            with self.assertRaises(ValueError):single_turn_path(source,output)
            self.assertFalse(output.exists())
