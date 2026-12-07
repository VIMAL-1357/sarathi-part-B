"""Select a diagnostic scenario explicitly before importing the stable stress harness."""
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
path=Path(sys.argv[1]).resolve()
spec=json.loads(path.read_text())
manifest=Path(spec['scenario_manifest']).resolve()
if not manifest.is_relative_to(ROOT/'experiments/results/path_geometry'):
    raise ValueError('Path diagnostic manifest must be an owned experiment copy')
os.environ['LIBSUMO_AS_TRACI']='quiet'
os.environ['SAARATHI_SCENARIO']=str(manifest)
sys.path.insert(0,str(ROOT/'src'))
from saarathi.config import SCENARIO
from saarathi.env import SaarathiHubEnv
import traci

if SCENARIO.path.resolve()!=manifest:
    raise AssertionError('Diagnostic scenario selection did not bind')
base=SaarathiHubEnv._sim_step
events=[]


def step(self):
    base(self)
    for c in traci.simulation.getCollisions():
        events.append(dict(time_s=self.t,collider=c.collider,victim=c.victim,lane=c.lane))


SaarathiHubEnv._sim_step=step

if __name__=='__main__':
    try:
        # The stress worker sets a nominal environment variable, but scenario
        # modules are already bound above. Assert the resolved manifest again
        # rather than relying on an implicit scenario cache.
        from brutal_part_b_worker import main
        if SCENARIO.path.resolve()!=manifest:
            raise AssertionError('Scenario was rebound')
        main()
    finally:
        (path.parent/'geometry_events.json').write_text(json.dumps(dict(manifest=str(manifest),events=events),indent=2))
