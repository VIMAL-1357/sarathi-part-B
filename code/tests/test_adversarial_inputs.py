import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from saarathi.env import SaarathiHubEnv
from saarathi.controllers import NeighborMessage, SafetyShell
from saarathi import demand


class AdversarialInputTests(TestCase):
    def test_malformed_actions_rejected_before_controller_access(self):
        env = SaarathiHubEnv.__new__(SaarathiHubEnv)
        env.tls_ids = ['A', 'B']
        for action in ([.5, 0], [-.5, 1], [0., 1.], [[0, 1]], ['0', '1'],
                       [False, True], [float('nan'), 0], [float('inf'), 1], [], [0], [0, 2]):
            with self.subTest(action=action), self.assertRaises(ValueError):
                env.step(action)

    def test_nonfinite_runtime_parameters_rejected(self):
        for kwargs in (dict(demand_scale=float('nan')), dict(demand_scale=-1),
                       dict(demand_scale=float('inf')), dict(drain_seconds=float('inf')),
                       dict(drain_seconds=float('nan')), dict(demand_cutoff_s=float('nan')),
                       dict(demand_cutoff_s=float('inf'))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                SaarathiHubEnv(**kwargs)

    def test_nonfinite_message_fields_rejected(self):
        for field in ('released_pcu', 'eta_s', 'age_s', 'sent_at'):
            for value in (float('nan'), float('inf'), -float('inf')):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    NeighborMessage(**{field: value})

    @patch('saarathi.controllers.traci')
    def test_noninteger_phase_and_invalid_time_step_rejected(self, api):
        shell = SafetyShell.__new__(SafetyShell)
        shell.tls, shell.greens, shell.current_green = 'J', [0, 2], 0
        shell._pending, shell._stage, shell.time_in_green = None, None, 0.
        shell.internal_prefixes, shell.clearing_vehicles = set(), set()
        api.vehicle.getIDList.return_value = []
        for phase in (0., False, 2.5, -1):
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                shell.request(phase)
        for step in (-1., 0., float('nan')):
            with self.subTest(step=step), self.assertRaises(ValueError):
                shell.step(step)

    def test_zero_demand_avoids_osm_route_generator(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(demand, 'SCENARIO', SimpleNamespace(is_osm=True)), patch.object(demand, '_generate_osm') as generator:
            path = demand.generate(out=Path(directory) / 'empty.xml', scale=0)
            generator.assert_not_called()
            self.assertEqual(len(ET.parse(path).getroot()), 0)
