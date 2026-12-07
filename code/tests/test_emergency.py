"""Priority must request phases through the shell even during clearance."""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from saarathi.emergency import EmergencyPriority


class PriorityContract(TestCase):
    @patch('saarathi.emergency.traci.vehicle')
    def test_transition_is_advanced_then_phase_is_requested(self, vehicle):
        vehicle.getLeader.return_value = None
        vehicle.getSpeed.return_value = 1.
        priority = EmergencyPriority()
        priority.targets['J1'] = (20., 'ambulance', 0)
        shell = MagicMock()
        shell.tls, shell.greens, shell.current_green = 'J1', [0, 2], 2
        shell.phases = [MagicMock(state='Gr'), MagicMock(), MagicMock(state='rG')]
        controller = MagicMock(shell=shell)
        self.assertTrue(priority.step(controller, 30., 1.))
        shell.step.assert_called_once_with(1.)
        shell.request.assert_called_once_with(0)

    def test_no_priority_leaves_controller_in_charge(self):
        priority = EmergencyPriority()
        controller = MagicMock()
        controller.shell.tls = 'J1'
        self.assertFalse(priority.step(controller, 0., 1.))
        controller.shell.step.assert_not_called()

    @patch('saarathi.emergency.traci.lane')
    @patch('saarathi.emergency.traci.vehicle')
    def test_blocking_lane_head_is_served_before_ambulance_turn(self, vehicle, lane):
        priority = EmergencyPriority()
        priority.targets['J1'] = (50., 'ambulance', 1)
        vehicle.getSpeed.return_value = 0.
        vehicle.getLaneID.return_value = 'approach_0'
        vehicle.getLanePosition.side_effect = lambda v: {'ambulance': 50., 'head': 90.}[v]
        vehicle.getNextTLS.return_value = [('J1', 0, 10., 'r')]
        vehicle.getLeader.return_value = ('head', 35.)
        lane.getLastStepVehicleIDs.return_value = ['ambulance', 'head']
        shell = MagicMock(tls='J1', greens=[0, 2], current_green=2)
        shell.phases = [MagicMock(state='Gr'), MagicMock(), MagicMock(state='rG')]
        self.assertTrue(priority.step(MagicMock(shell=shell), 100., 1.))
        shell.request.assert_called_once_with(0)
        self.assertEqual(priority.requests[-1]['service_link_index'], 0)
        lane.getLastStepVehicleIDs.return_value = ['ambulance']
        shell.current_green = 0
        shell.request.reset_mock()
        priority.step(MagicMock(shell=shell), 101., 1.)
        shell.request.assert_called_once_with(2)
        self.assertEqual(priority.requests[-1]['service_link_index'], 1)
