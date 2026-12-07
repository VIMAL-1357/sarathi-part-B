"""Full-episode localized treatment with the unchanged production policy/shell."""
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
from saarathi.env import SaarathiHubEnv
from lateral_treatments import LocalTreatment

original_start,original_step=SaarathiHubEnv._start_sumo,SaarathiHubEnv._sim_step
drivers=[]
events=[]


def start(self,seed):
    original_start(self,seed)
    self.local_lateral=LocalTreatment(traci,ROOT/'scenarios'/spec['area']/'corridor.net.xml',spec['node'],spec['treatment'])
    drivers.append(self.local_lateral)


def step(self):
    original_step(self)
    for collision in traci.simulation.getCollisions():
        events.append(dict(time_s=self.t,collider=collision.collider,victim=collision.victim,lane=collision.lane))
    self.local_lateral.step()


SaarathiHubEnv._start_sumo=start
SaarathiHubEnv._sim_step=step

if __name__=='__main__':
    try:
        from brutal_part_b_worker import main
        main()
    finally:
        (path.parent/'treatment.json').write_text(json.dumps(dict(drivers=[d.summary() for d in drivers],events=events,
            limit='Local one-factor diagnostic; production driving/network configurations remain unchanged'),indent=2))
