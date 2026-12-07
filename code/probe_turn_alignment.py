"""Probe turn alignment after reaching the exact reproduced ISRO state."""
import json,os,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
f=Path((ROOT/'experiments/results/isro_correction/latest.txt').read_text());capture=f/'capture/capture.json';base=json.loads((capture.parent/'spec.json').read_text())
env=dict(os.environ,PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
def run(treatment):
    p=f/treatment/'spec.json';p.parent.mkdir();j=dict(base,capture=str(capture),snapshot_time=674,variant='treatment',treatment=treatment,spec_file=str(p));p.write_text(json.dumps(j,indent=2))
    with (p.parent/'run.log').open('w') as log:r=subprocess.run([sys._base_executable,'turn_alignment_replay_worker.py','continue',str(p)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
    if not (p.parent/'replay.json').exists():return dict(treatment=treatment,return_code=r.returncode,error=(p.parent/'run.log').read_text()[-2000:])
    out=json.loads((p.parent/'replay.json').read_text());return dict(treatment=treatment,return_code=r.returncode,initial_matches=out['initial_state_matches'],trajectory_matches=out['trajectory_matches'],target_collision_ticks=len(out['target_collisions']),audit=out['treatment_audit'])
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=1) as pool:rows=list(pool.map(run,['turn_alignment_sham','turn_alignment_60']))
    (f/'alignment_probe.json').write_text(json.dumps(rows,indent=2));print(rows,flush=True)

