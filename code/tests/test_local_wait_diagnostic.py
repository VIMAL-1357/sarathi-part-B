from pathlib import Path
import tempfile
import sys
from unittest import TestCase
from unittest.mock import patch
from junction_wait_diagnostic import JunctionWaitDiagnostic

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))


class LocalWaitTests(TestCase):
    @patch('junction_wait_diagnostic.traci')
    def test_scope_speed_factor_and_rear_clearance_restoration(self, traci):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'net.xml'
            path.write_text('<net><junction id="J"/><edge id="in" to="J"/><edge id=":J_0" function="internal"/></net>')
            driver = JunctionWaitDiagnostic(path, 'J')
        traci.vehicle.getIDList.return_value = ['car1']
        traci.edge.getLastStepVehicleIDs.side_effect = lambda road: ['car1'] if road == 'in' else []
        traci.vehicle.getTypeID.return_value = 'car'
        traci.vehicle.getRoadID.return_value = 'in'
        traci.vehicle.getSpeedFactor.return_value = .97
        traci.vehicletype.getIDList.return_value = ['car', 'car@local_wait']
        driver.step()
        traci.vehicle.setType.assert_called_once_with('car1', 'car@local_wait')
        traci.vehicle.setSpeedFactor.assert_called_once_with('car1', .97)
        traci.edge.getLastStepVehicleIDs.side_effect = None
        traci.edge.getLastStepVehicleIDs.return_value = []
        traci.vehicle.getRoadID.return_value = 'out'
        traci.vehicle.getLength.return_value = 4.4
        traci.vehicle.getLanePosition.return_value = 2.
        driver.step()
        self.assertEqual(driver.restored, 0)
        traci.vehicle.getLanePosition.return_value = 6.
        driver.step()
        self.assertEqual(driver.restored, 1)
        self.assertEqual(traci.vehicle.setType.call_args.args, ('car1', 'car'))

    def test_type_alias_preserves_pcu_weight(self):
        from saarathi import pcu
        with patch.object(pcu.traci.vehicle, 'getTypeID', return_value='bus@local_wait'), patch.dict(pcu._type_cache, {}, clear=True), patch.dict(pcu.PCU, {'bus': 2.5}):
            self.assertEqual(pcu.vehicle_pcu('bus1'), 2.5)
