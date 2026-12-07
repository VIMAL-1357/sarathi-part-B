"""Experimental local driver-type swap; not a deployable signal-control feature."""
import xml.etree.ElementTree as ET
import traci


class JunctionWaitDiagnostic:
    def __init__(self, network, node):
        root = ET.parse(network).getroot()
        if not any(j.get('id') == node for j in root.findall('junction')):
            raise ValueError(f'Unknown junction {node}')
        self.roads = {e.get('id') for e in root.findall('edge')
                      if (e.get('to') == node and e.get('function') != 'internal')
                      or e.get('id', '').startswith(':' + node + '_')}
        self.active = {}
        self.applied = self.restored = self.departed_active = 0

    @staticmethod
    def swap(vehicle, target):
        factor = traci.vehicle.getSpeedFactor(vehicle)
        traci.vehicle.setType(vehicle, target)
        traci.vehicle.setSpeedFactor(vehicle, factor)

    def step(self):
        live = set(traci.vehicle.getIDList())
        candidates = {v for road in self.roads for v in traci.edge.getLastStepVehicleIDs(road)}
        for vehicle in sorted(candidates - self.active.keys()):
            original = traci.vehicle.getTypeID(vehicle)
            if '@' in original:
                raise ValueError('Diagnostic cannot replace a pre-existing vehicle-specific type')
            clone = original + '@local_wait'
            if clone not in traci.vehicletype.getIDList():
                raise ValueError(f'Missing diagnostic clone {clone}')
            self.swap(vehicle, clone)
            self.active[vehicle] = original
            self.applied += 1
        for vehicle, original in list(self.active.items()):
            if vehicle not in live:
                del self.active[vehicle]
                self.departed_active += 1
            elif traci.vehicle.getRoadID(vehicle) not in self.roads and (
                    traci.vehicle.getLanePosition(vehicle) >= traci.vehicle.getLength(vehicle) + 1.):
                self.swap(vehicle, original)
                del self.active[vehicle]
                self.restored += 1

    def summary(self):
        return dict(applied=self.applied, restored=self.restored,
                    departed_while_active=self.departed_active, still_active=len(self.active))
