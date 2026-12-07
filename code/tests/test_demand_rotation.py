from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from saarathi.controllers import SafetyShell
from saarathi.config import MAX_GREEN_S,YELLOW_S,ALL_RED_S
from saarathi.env import SaarathiHubEnv


def shell(demand=None):
    value=SafetyShell.__new__(SafetyShell)
    value.tls,value.program_id='J','0'
    value.phases=[SimpleNamespace(state=s) for s in ('Grr','yrr','rGr','ryr','rrG','rry')]
    value.greens,value.current_green,value.n_links=[0,2,4],0,3
    value._pending,value._stage,value._transition_left=None,None,0.
    value.time_in_green,value.clearance_extension_s=MAX_GREEN_S,0.
    value.internal_prefixes,value.clearing_vehicles=set(),set()
    value.rotation_demand=demand
    return value


class DemandRotationTests(TestCase):
    @patch('saarathi.controllers.traci')
    def test_shell_collects_fresh_demand_without_gym_environment(self,api):
        api.vehicle.getIDList.return_value=[]
        value=shell()
        value.demand_aware_rotation=True
        value.time_in_green=MAX_GREEN_S-1
        with patch.object(value,'movement_demand',return_value={0:3,2:0,4:2}) as collect:
            value.step(1.)
            collect.assert_called_once_with()
        self.assertEqual(value._pending,4)
        value.step(1.)
        self.assertIsNone(value.rotation_demand)

    @patch('saarathi.controllers.traci')
    def test_moving_route_specific_demand_counts_once_per_movement(self,api):
        value=SimpleNamespace(greens=[0,2],served_links=lambda green:[('in','out_a'),('in','out_b')] if green==0 else [('in','out_b')])
        api.lane.getEdgeID.side_effect=lambda lane:lane
        api.lane.getLastStepVehicleIDs.return_value=['moving','other']
        api.vehicle.getRoute.side_effect=lambda v:('in','out_a') if v=='moving' else ('in','elsewhere')
        api.vehicle.getRouteIndex.return_value=0
        env=SaarathiHubEnv.__new__(SaarathiHubEnv)
        self.assertEqual(SafetyShell.movement_demand(value),{0:1,2:0})
        api.vehicle.getSpeed.assert_not_called()

    def test_skips_only_empty_movements_preserving_cyclic_service(self):
        value=shell({0:8,2:0,4:2})
        self.assertEqual(value.safe_target(0),4)
        value.rotation_demand={0:8,2:.1,4:100}
        self.assertEqual(value.safe_target(0),2)

    @patch('saarathi.controllers.traci')
    def test_self_cycle_keeps_yellow_allred_and_rear_clearance(self,api):
        api.vehicle.getIDList.return_value=[]
        value=shell({0:3,2:0,4:0})
        value.request(value.safe_target(0))
        self.assertEqual(value._stage,'yellow')
        api.trafficlight.setRedYellowGreenState.assert_called_with('J','yrr')
        value.step(YELLOW_S)
        self.assertEqual(value._stage,'allred')
        api.trafficlight.setRedYellowGreenState.assert_called_with('J','rrr')
        value.clearing_vehicles={'bus'}
        api.vehicle.getIDList.return_value=['bus']
        api.vehicle.getRoadID.return_value='exit'
        api.vehicle.getLanePosition.return_value=6.
        api.vehicle.getLength.return_value=12.
        value.step(ALL_RED_S)
        self.assertEqual(value._stage,'allred')
        api.vehicle.getLanePosition.return_value=13.
        value.step(1.)
        self.assertIsNone(value._stage)
        self.assertEqual(value.time_in_green,0.)
        self.assertEqual(value.current_green,0)

    def test_legacy_and_no_demand_keep_existing_rotation(self):
        self.assertEqual(shell().safe_target(0),2)
        self.assertEqual(shell({0:0,2:0,4:0}).safe_target(0),2)

    def test_malformed_demands_cannot_select_a_phase(self):
        for demand in ({0:1},{0:1,2:-1,4:0},{0:1,2:float('nan'),4:0}):
            with self.assertRaises(ValueError):
                shell(demand).safe_target(0)

    @patch('saarathi.controllers.traci')
    def test_repeated_self_cycles_never_exceed_green_bound(self,api):
        api.vehicle.getIDList.return_value=[]
        value=shell({0:3,2:0,4:0})
        value.time_in_green=0.
        transitions=0
        for _ in range(1000):
            old=value._stage
            value.step(1.)
            self.assertLessEqual(value.time_in_green,MAX_GREEN_S)
            transitions+=old is None and value._stage=='yellow'
        self.assertGreater(transitions,10)
