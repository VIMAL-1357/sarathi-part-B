"""Read-only audit of forced empty-phase visits in the active protected-turn plan."""
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
path=Path(sys.argv[1]).resolve()
spec=json.loads(path.read_text())
os.environ['LIBSUMO_AS_TRACI']='quiet'
os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios'/spec['area']/'corridor.yaml')
sys.path.insert(0,str(ROOT/'src'))
import traci
from saarathi.controllers import SafetyShell
from saarathi.config import MAX_GREEN_S

events=[]
base=SafetyShell.step


def demand(shell,green):
    movements={}
    for incoming,outgoing in shell.served_links(green):
        movements.setdefault(incoming,set()).add(traci.lane.getEdgeID(outgoing))
    count=0
    for incoming,outgoing in movements.items():
        for vehicle in traci.lane.getLastStepVehicleIDs(incoming):
            route=traci.vehicle.getRoute(vehicle)
            index=traci.vehicle.getRouteIndex(vehicle)+1
            count+=int(index<len(route) and route[index] in outgoing)
    return count


def observed(self,dt,vehicle_roads=None):
    if self._pending is None and self.time_in_green+dt>=MAX_GREEN_S and len(self.greens)>2:
        nxt=self.greens[(self.greens.index(self.current_green)+1)%len(self.greens)]
        events.append(dict(time_s=traci.simulation.getTime(),tls=self.tls,current=self.current_green,next=nxt,
            demand={str(g):demand(self,g) for g in self.greens}))
    return base(self,dt,vehicle_roads=vehicle_roads)


SafetyShell.step=observed

if __name__=='__main__':
    try:
        from brutal_part_b_worker import main
        main()
    finally:
        (path.parent/'rotation_audit.json').write_text(json.dumps(dict(events=events,
            empty_forced_visits=sum(e['demand'][str(e['next'])]==0 and any(v>0 for g,v in e['demand'].items() if int(g)!=e['current']) for e in events)),indent=2))
