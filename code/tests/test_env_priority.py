from unittest import TestCase
from unittest.mock import MagicMock, patch
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from saarathi.env import SaarathiHubEnv


class EnvPriorityTests(TestCase):
    @patch('saarathi.env.traci')
    def test_priority_advances_shell_once_and_falls_back(self, traci):
        env = SaarathiHubEnv.__new__(SaarathiHubEnv)
        env.t = 0.
        env.ambulance_priority = True
        first, second = MagicMock(), MagicMock()
        env.shells = {'J1': first, 'J2': second}
        env.priority = MagicMock()
        env.priority.step.side_effect = [True, False]
        env.release_messages = MagicMock()
        env.release_messages.for_signal.return_value = []
        env.tls_ids = ['J1', 'J2']
        env.messages = {}
        env._sim_step()
        env.priority.update.assert_called_once_with(env.t)
        self.assertEqual(env.priority.step.call_count, 2)
        first.step.assert_not_called()
        second.step.assert_called_once()

    @patch('saarathi.env.MessageAwareMaxPressure._pressure', return_value=1.)
    @patch('saarathi.env.MaxPressure._pressure', return_value=1.)
    @patch('saarathi.env.traci')
    def test_policy_request_cannot_override_priority(self, traci, local, message):
        env = SaarathiHubEnv.__new__(SaarathiHubEnv)
        env.t, env.sim_seconds = 60., 1800.
        env.ambulance_priority = True
        env.tls_ids = ['J1']
        shell = MagicMock()
        shell.greens = [0, 2]
        shell.current_green = 0
        shell.must_rotate.return_value = False
        env.shells = {'J1': shell}
        env.priority = MagicMock(targets={'J1': (20., 'ambulance', 0)})
        env.message_batches = {'J1': []}
        env.lanes = {'J1': []}
        env._sim_step = MagicMock()
        env._obs = MagicMock()
        _, _, _, _, info = env.step([1])
        self.assertTrue(info['rule_diagnostics'][0]['priority_override'])
        shell.request.assert_not_called()
        env.ambulance_priority = False
        env.step([1])
        shell.request.assert_called_once()
