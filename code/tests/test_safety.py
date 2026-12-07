"""Unit tests for controller safety decisions that do not need SUMO."""
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from saarathi.controllers import SafetyShell  # noqa: E402


class SafetyTargetTests(unittest.TestCase):
    def shell(self, elapsed):
        shell = SafetyShell.__new__(SafetyShell)
        shell.greens = [0, 2]
        shell.current_green = 0
        shell.time_in_green = elapsed
        shell.phases = [SimpleNamespace(state=s) for s in ('Gr', 'yr', 'rG', 'ry')]
        return shell

    def test_hold_is_preserved_before_maximum_green(self):
        shell = self.shell(1.0)
        self.assertEqual(shell.safe_target(0), 0)

    def test_hold_is_forced_to_next_green_at_maximum(self):
        shell = self.shell(10_000.0)
        self.assertEqual(shell.safe_target(0), 2)

    def test_explicit_switch_is_not_overridden_at_maximum(self):
        shell = self.shell(10_000.0)
        self.assertEqual(shell.safe_target(2), 2)

    def test_all_red_waits_for_bus_rear_to_clear(self):
        shell = self.shell(10_000.0)
        shell.tls, shell.program_id = 'J1', '0'
        shell.internal_prefixes = {':J1_'}
        shell.clearing_vehicles = {'bus'}
        shell.clearance_extension_s = 0.0
        shell._pending, shell._stage, shell._transition_left = 2, 'allred', 0.0
        with patch('saarathi.controllers.traci') as api:
            api.vehicle.getIDList.return_value = ['bus']
            api.vehicle.getRoadID.return_value = 'J1_J2'
            api.vehicle.getLength.return_value = 12.0
            api.vehicle.getLanePosition.return_value = 5.0
            shell.step(1.0)
            self.assertEqual(shell.current_green, 0)
            self.assertEqual(shell._stage, 'allred')
            api.trafficlight.setPhase.assert_not_called()
            api.vehicle.getLanePosition.return_value = 13.0
            shell.step(1.0)
            self.assertEqual(shell.current_green, 2)
            api.trafficlight.setPhase.assert_called_once_with('J1', 2)

    def test_hold_forever_rotates_without_controller_request(self):
        from saarathi.config import MAX_GREEN_S, YELLOW_S, ALL_RED_S
        shell = self.shell(MAX_GREEN_S - 1)
        shell.tls, shell.program_id = 'J1', '0'
        shell.internal_prefixes, shell.clearing_vehicles = {':J1_'}, set()
        shell.clearance_extension_s = 0.
        shell.yellow_after, shell.n_links = {0:1,2:3}, 2
        shell._pending, shell._stage, shell._transition_left = None, None, 0.
        with patch('saarathi.controllers.traci') as api:
            api.vehicle.getIDList.return_value = []
            shell.step(1.)
            self.assertEqual(shell._stage,'yellow')
            self.assertEqual(shell._pending,2)
            shell.step(YELLOW_S)
            self.assertEqual(shell._stage,'allred')
            self.assertEqual(shell.current_green,0)
            api.trafficlight.setRedYellowGreenState.assert_called_with('J1','rr')
            shell.step(ALL_RED_S)
            self.assertEqual(shell.current_green,2)
            self.assertIsNone(shell._pending)


if __name__ == "__main__":
    unittest.main()
