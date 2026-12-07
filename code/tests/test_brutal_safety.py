from pathlib import Path
import random
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from saarathi.controllers import SafetyShell
from saarathi.config import MIN_GREEN_S, MAX_GREEN_S


class BrutalSafetyTests(TestCase):
    def shell(self):
        shell = SafetyShell.__new__(SafetyShell)
        shell.tls, shell.program_id = 'J', '0'
        shell.phases = [SimpleNamespace(state=s) for s in ('GGr', 'Gyr', 'rrG', 'rry')]
        shell.greens, shell.current_green, shell.n_links = [0, 2], 0, 3
        shell.yellow_after = {0:1, 2:3}
        shell._pending, shell._stage, shell._transition_left = None, None, 0.
        shell.time_in_green, shell.clearance_extension_s = 0., 0.
        shell.internal_prefixes, shell.clearing_vehicles = {':J_'}, set()
        return shell

    @patch('saarathi.controllers.traci')
    def test_every_served_movement_gets_yellow_before_forced_allred(self, api):
        shell = self.shell()
        shell.time_in_green = MIN_GREEN_S
        shell.request(2)
        api.trafficlight.setRedYellowGreenState.assert_called_once_with('J', 'yyr')

    @patch('saarathi.controllers.traci')
    def test_random_switch_storm_preserves_bounds_for_20000_ticks(self, api):
        api.vehicle.getIDList.return_value = []
        shell = self.shell()
        rng, transitions = random.Random(719), 0
        for _ in range(20000):
            shell.request(rng.choice(shell.greens))
            old, elapsed, stage = shell.current_green, shell.time_in_green, shell._stage
            shell.step(1.)
            self.assertLessEqual(shell.time_in_green, MAX_GREEN_S)
            if old != shell.current_green:
                transitions += 1
                self.assertGreaterEqual(elapsed, MIN_GREEN_S)
                self.assertEqual(stage, 'allred')
        self.assertGreater(transitions, 100)

    @patch('saarathi.controllers.traci')
    def test_blockage_cannot_expire_clearance_protection(self, api):
        shell = self.shell()
        shell._pending, shell._stage, shell._transition_left = 2, 'allred', 0.
        shell.time_in_green = MAX_GREEN_S
        api.vehicle.getIDList.return_value = ['bus']
        api.vehicle.getRoadID.return_value = ':J_0'
        for _ in range(1000):
            shell.step(1.)
            self.assertEqual(shell.current_green, 0)
        self.assertEqual(shell.clearance_extension_s, 1000.)
        api.vehicle.getIDList.return_value = []
        shell.step(1.)
        self.assertEqual(shell.current_green, 2)

    @patch('saarathi.controllers.traci')
    def test_single_green_program_still_has_a_hard_maximum(self, api):
        api.vehicle.getIDList.return_value = []
        shell = self.shell()
        shell.greens = [0]
        shell.time_in_green = MAX_GREEN_S-1
        shell.step(1.)
        self.assertEqual(shell._stage, 'yellow')
        self.assertEqual(shell._pending, 0)
