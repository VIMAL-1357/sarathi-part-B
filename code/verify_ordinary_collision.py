import json,os,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
f=Path(Path('experiments/results/merge_collision/latest.txt').read_text());capture=f/'ordinary/capture/capture.json';j=json.loads((capture.parent/'spec.json').read_text())
env=dict(os.environ,PYTHONPATH=str(Path('.venv/Lib/site-packages').resolve()),PATH=str(Path('.venv/Scripts').resolve())+os.pathsep+os.environ.get('PATH',''))
def run(t):
 p=f/f'ordinary/control_{t}/spec.json';p.parent.mkdir();item=dict(j,capture=str(capture),snapshot_time=t,variant='control');item['spec_file']=str(p);p.write_text(json.dumps(item,indent=2))
 with (p.parent/'run.log').open('w') as log:r=subprocess.run([sys._base_executable,'merge_collision_worker.py','continue',str(p)],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
 out=json.loads((p.parent/'replay.json').read_text());return dict(time=t,return_code=r.returncode,initial_matches=out['initial_state_matches'],trajectory_matches=out['trajectory_matches'],target_collision_ticks=len(out['target_collisions']))
with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,[566,574]))
(f/'controls.json').write_text(json.dumps(rows,indent=2));print(rows)
