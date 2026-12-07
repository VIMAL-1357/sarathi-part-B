import copy
from pathlib import Path
from types import SimpleNamespace
import tempfile
from unittest import TestCase
from lateral_treatments import LocalTreatment,apply,restore


def fake_api():
    cars={v:dict(road=road,pos=0.,params={'lcPushy':1.,'lcSublane':1.,'lcAssertive':5.},mode=1621)
          for v,road in [('bus','approach'),('remote','elsewhere')]}
    writes=[]
    def set_param(v,k,value):
        writes.append((v,k,value))
        cars[v]['params'][k.split('.')[-1]]=float(value)
    def set_mode(v,value):
        writes.append((v,'mode',value))
        cars[v]['mode']=value
    vehicle=SimpleNamespace(getIDList=lambda:list(cars),getParameter=lambda v,k:str(cars[v]['params'][k.split('.')[-1]]),
        setParameter=set_param,getLaneChangeMode=lambda v:cars[v]['mode'],setLaneChangeMode=set_mode,
        getTypeID=lambda v:'bus',getSpeedFactor=lambda v:.93,getLength=lambda v:12.,getWidth=lambda v:2.5,
        getRoute=lambda v:('approach','exit'),getRoadID=lambda v:cars[v]['road'],getLanePosition=lambda v:cars[v]['pos'])
    edge=SimpleNamespace(getLastStepVehicleIDs=lambda road:[v for v,s in cars.items() if s['road']==road])
    return SimpleNamespace(vehicle=vehicle,edge=edge),cars,writes


class LateralTreatmentContract(TestCase):
    def test_scope_and_rear_clearance_restore_original_parameters(self):
        api,cars,writes=fake_api()
        original=copy.deepcopy(cars['bus'])
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'net.xml'
            path.write_text('<net><junction id="J"/><edge id="approach" to="J"/><edge id=":J_0"/></net>')
            driver=LocalTreatment(api,path,'J','pushy_zero')
        driver.step()
        self.assertEqual(cars['bus']['params']['lcPushy'],0.)
        self.assertEqual({v for v,_,_ in writes},{'bus'})
        cars['bus'].update(road='exit',pos=6.)
        driver.step()
        self.assertEqual(driver.restored,0)
        cars['bus']['pos']=13.
        driver.step()
        self.assertEqual(cars['bus']['params'],original['params'])
        self.assertEqual(driver.restored,1)
        self.assertFalse(driver.active)

    def test_mode_change_preserves_safety_bits_and_restores_exactly(self):
        api,cars,_=fake_api()
        audit=apply(api,['bus'],'no_sublane_changes')
        self.assertEqual(cars['bus']['mode'] & (3<<8),1621 & (3<<8))
        self.assertEqual(cars['bus']['mode'] & (3<<10),0)
        self.assertEqual(audit[0]['after']['speed_factor'],.93)
        self.assertEqual(audit[0]['after']['route'],['approach','exit'])
        self.assertEqual(restore(api,audit),['bus'])
        self.assertEqual(cars['bus']['mode'],1621)

    def test_invalid_targets_cannot_partially_change_an_existing_vehicle(self):
        api,cars,writes=fake_api()
        with self.assertRaises(ValueError):
            apply(api,['bus','missing'],'pushy_zero')
        self.assertFalse(writes)
        with self.assertRaises(ValueError):
            apply(api,['bus'],'unsupported_setting')
        self.assertFalse(writes)
