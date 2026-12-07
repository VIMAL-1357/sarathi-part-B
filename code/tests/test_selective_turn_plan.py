from pathlib import Path
import tempfile
from unittest import TestCase
import xml.etree.ElementTree as ET
from selective_turn_plan import split_turn


class SelectiveTurnPlanTests(TestCase):
    def test_isro_same_approach_turn_and_straight_never_share_green(self):
        source=Path(__file__).resolve().parents[1]/'scenarios/old_airport_road/corridor.net.xml'
        tls='cluster_4703745979_6884057005'
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'net.xml'
            path.write_bytes(source.read_bytes())
            before=ET.parse(path).getroot()
            split_turn(path,tls,8)
            after=ET.parse(path).getroot()
        phases=after.find(f"tlLogic[@id='{tls}']").findall('phase')
        self.assertTrue(any(p.get('state')=='rrrrrrrrG' for p in phases))
        for phase in phases:
            state=phase.get('state')
            if state[8] in 'Gg':
                self.assertTrue(all(c=='r' for c in state[:8]))
            self.assertFalse(state[7] in 'Gg' and state[8] in 'Gg')
        self.assertEqual([ET.tostring(e) for e in before if not(e.tag=='tlLogic' and e.get('id')==tls)],
                         [ET.tostring(e) for e in after if not(e.tag=='tlLogic' and e.get('id')==tls)])

    def test_split_prevents_shared_service_and_preserves_cycle_and_other_signals(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'net.xml'
            path.write_text('<net><tlLogic id="J"><phase duration="39" state="GGg"/><phase duration="6" state="yyy"/><phase duration="39" state="Grr"/><phase duration="6" state="yrr"/></tlLogic><tlLogic id="Other"><phase duration="90" state="G"/></tlLogic></net>')
            result=split_turn(path,'J',2)
            root=ET.parse(path).getroot()
            phases=root.find("tlLogic[@id='J']").findall('phase')
            greens=[p for p in phases if 'G' in p.get('state') and 'y' not in p.get('state')]
            self.assertTrue(all(not (p.get('state')[1] in 'Gg' and p.get('state')[2] in 'Gg') for p in greens))
            self.assertTrue(any(p.get('state')=='rrG' for p in greens))
            self.assertTrue(all(float(p.get('duration'))>=10 for p in greens))
            self.assertAlmostEqual(sum(float(p.get('duration')) for p in phases),90.)
            self.assertEqual(root.find("tlLogic[@id='Other']/phase").attrib,{'duration':'90','state':'G'})
            self.assertEqual(len(phases),9)

    def test_invalid_link_does_not_write_partial_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'net.xml'
            original='<net><tlLogic id="J"><phase duration="90" state="Gg"/></tlLogic></net>'
            path.write_text(original)
            with self.assertRaises(ValueError):
                split_turn(path,'J',2)
            self.assertEqual(path.read_text(),original)
