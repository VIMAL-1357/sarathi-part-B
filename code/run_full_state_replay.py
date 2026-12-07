"""Preserve failed replay controls before drawing causal conclusions from variants."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'experiments/results/targeted_part_b/07c6362b9b14'


def read(path):
    return json.loads(path.read_text())


def main():
    folder=ROOT/'experiments/results/full_state_replay'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    records=[]
    def run(mode,spec,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(spec,indent=2))
        with (path.parent/'run.log').open('w') as log:
            try:
                process=subprocess.run([sys._base_executable,'full_state_replay_worker.py',mode,str(path)],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
                code=process.returncode
            except subprocess.TimeoutExpired:
                code=-1
        records.append(dict(mode=mode,spec=str(path),return_code=code))
        (folder/'progress.json').write_text(json.dumps(records,indent=2))
        print(len(records),mode,spec['area'],spec.get('variant'),code,flush=True)
        return code
    print('Full-state campaign:',folder,flush=True)
    for case_id in ('001_collision_trace_old_airport_road','003_collision_trace_trinity'):
        source=SOURCE/case_id
        original=read(source/'spec.json')
        event=read(source/'collisions.json')['events'][0]
        case=folder/original['area']
        spec=dict(original,id='state_capture_'+original['area'],save_times=[event['time_s']-8,event['time_s']-4],
                  replay_end=event['time_s']+5)
        capture_path=case/'capture/spec.json'
        if run('capture',spec,capture_path):
            continue
        capture=read(capture_path.parent/'capture.json')
        for snapshot in capture['snapshots']:
            for variant in ('control','remove_active_surroundings'):
                replay_spec=dict(spec,capture=str(capture_path.parent/'capture.json'),snapshot_time=snapshot['time_s'],
                                 variant=variant,pair=[event['collider'],event['victim']])
                run('replay',replay_spec,case/f'{int(snapshot["time_s"])}_{variant}'/'spec.json')
                run('continue',replay_spec,case/f'{int(snapshot["time_s"])}_continuation_{variant}'/'spec.json')
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src/saarathi').glob('*.py')}
    (folder/'provenance.json').write_text(json.dumps(dict(core_sha256_observed_at_end=hashes,records=records),indent=2))
    print('Finished:',folder,flush=True)


if __name__=='__main__':
    main()
