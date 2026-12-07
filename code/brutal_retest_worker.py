"""Run the unchanged stress worker with an extra read-only progress observer."""
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
spec_path=Path(sys.argv[1])
spec=json.loads(spec_path.read_text())
os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios'/spec['area']/'corridor.yaml')
os.environ['LIBSUMO_AS_TRACI']='quiet'
sys.path.insert(0,str(ROOT/'src'))
import traci
from saarathi.local_env import SharedLocalEnv
from run_final_part_b import write_json

original_reset=SharedLocalEnv.reset
def observed_reset(self,*args,**kwargs):
    original=self.corridor._sim_step
    def step():
        original()
        if int(self.corridor.t)%60==0:
            value=dict(simulation_time_s=self.corridor.t,
                       running=traci.vehicle.getIDCount(),remaining=traci.simulation.getMinExpectedNumber())
            # Diagnostic telemetry must not abort a valid simulation when a
            # Windows reader briefly prevents replacement of the live file.
            (spec_path.parent/f'progress_{int(self.corridor.t):06d}.json').write_text(json.dumps(value))
            try:
                write_json(spec_path.parent/'live.json',value)
            except OSError as error:
                print(f'Nonfatal live telemetry update: {error}',flush=True)
    self.corridor._sim_step=step
    return original_reset(self,*args,**kwargs)
SharedLocalEnv.reset=observed_reset

if __name__=='__main__':
    from brutal_part_b_worker import main
    main()
