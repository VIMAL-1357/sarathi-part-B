"""Shared physical-tick snapshots must retain rear-clearance protection."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from saarathi.controllers import SafetyShell
from saarathi.emergency import EmergencyPriority


def shell():
    value=SafetyShell.__new__(SafetyShell)
    value.tls,value.program_id='J','0'
    value.phases=[SimpleNamespace(state=s) for s in ('Gr','yr','rG','ry')]
    value.greens,value.current_green,value.n_links=[0,2],0,2
    value._pending,value._stage,value._transition_left=2,'allred',0.
    value.time_in_green,value.clearance_extension_s=60.,0.
    value.internal_prefixes,value.clearing_vehicles={':J_'},set()
    return value


class ClearanceSnapshotTests(TestCase):
    @patch('saarathi.controllers.traci')
    def test_snapshot_retains_bus_rear_and_handles_disappearance(self,api):
        value=shell()
        value.step(1.,vehicle_roads={'bus':':J_0'})
        self.assertEqual(value.current_green,0)
        api.vehicle.getLanePosition.return_value=6.
        api.vehicle.getLength.return_value=12.
        value.step(1.,vehicle_roads={'bus':'exit'})
        self.assertEqual(value.current_green,0)
        self.assertEqual(value.clearing_vehicles,{'bus'})
        # A removed vehicle cannot leave an immortal clearance blocker.
        value.step(1.,vehicle_roads={})
        self.assertEqual(value.current_green,2)
        api.vehicle.getIDList.assert_not_called()
        api.vehicle.getRoadID.assert_not_called()

    @patch('saarathi.controllers.traci')
    def test_snapshot_and_direct_reads_preserve_signal_commands(self,api):
        a,b=shell(),shell()
        for roads,position in [({'bus':':J_0'},0.),({'bus':'exit'},6.),({'bus':'exit'},13.)]:
            api.vehicle.getIDList.return_value=list(roads)
            api.vehicle.getRoadID.side_effect=roads.__getitem__
            api.vehicle.getLength.return_value=12.
            api.vehicle.getLanePosition.return_value=position
            api.trafficlight.reset_mock()
            a.step(1.)
            direct=list(api.trafficlight.mock_calls)
            api.trafficlight.reset_mock()
            b.step(1.,vehicle_roads=roads)
            self.assertEqual(api.trafficlight.mock_calls,direct)
            self.assertEqual((a.current_green,a._stage,a.clearing_vehicles,a.clearance_extension_s),
                             (b.current_green,b._stage,b.clearing_vehicles,b.clearance_extension_s))

    @patch('saarathi.emergency.traci.vehicle')
    def test_priority_passes_same_tick_snapshot_to_shell(self,vehicle):
        vehicle.getLeader.return_value=None
        vehicle.getSpeed.return_value=1.
        priority=EmergencyPriority()
        priority.targets['J']=(20.,'ambulance',0)
        value=MagicMock(tls='J',greens=[0],current_green=0)
        value.phases=[SimpleNamespace(state='G')]
        snapshot={'ambulance':'approach'}
        self.assertTrue(priority.step(SimpleNamespace(shell=value),30.,1.,vehicle_roads=snapshot))
        value.step.assert_called_once_with(1.,vehicle_roads=snapshot)
