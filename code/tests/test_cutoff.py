"""Cutoff keeps earlier departures and clips flows without changing routes."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from saarathi.demand import apply_cutoff


class CutoffTests(unittest.TestCase):
    def test_no_new_demand_at_or_after_cutoff(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'routes.xml'
            path.write_text('<routes><route id="r" edges="a b"/><vehicle id="before" depart="99" route="r"/>'
                '<vehicle id="boundary" depart="100" route="r"/><flow id="ongoing" begin="0" end="200"/>'
                '<flow id="future" begin="100" end="200"/></routes>')
            apply_cutoff(path, 100)
            root = ET.parse(path).getroot()
            self.assertEqual([v.get('id') for v in root.findall('vehicle')], ['before'])
            self.assertEqual([f.get('id') for f in root.findall('flow')], ['ongoing'])
            self.assertEqual(float(root.find('flow').get('end')), 100.)
            self.assertEqual(root.find('route').get('edges'), 'a b')
