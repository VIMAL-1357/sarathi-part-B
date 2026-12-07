from concurrent.futures import ThreadPoolExecutor,as_completed
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent


def main():
    folder=ROOT/'experiments/results/rotation_audit'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    source=json.loads((ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json').read_text())['jobs']
    selected=[j for j in source if j['plan_treatment']=='current' and j['seed']==4107 and j['load'] in (1,4)]
    jobs=[]
    for job in selected:
        case=folder/f'd{job["load"]}'
        case.mkdir()
        spec=dict(job,id=case.name,reference_spec=job['spec_file'],spec_file=str(case/'spec.json'))
        (case/'spec.json').write_text(json.dumps(spec,indent=2))
        jobs.append(spec)
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            proc=subprocess.run([sys._base_executable,'audit_rotation_worker.py',job['spec_file']],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        audit=json.loads((case/'rotation_audit.json').read_text())
        result=json.loads((case/'result.json').read_text())
        original=json.loads((Path(job['reference_spec']).parent/'result.json').read_text())
        keys=('queues','regular_loss','collisions','teleports','completed','green_changes')
        match=all(result['cycles'][0][k]==original['cycles'][0][k] for k in keys)
        return dict(load=job['load'],return_code=proc.returncode,read_only_outcomes_match=match,
                    empty_forced_visits=audit['empty_forced_visits'],events=audit['events'])
    print('Rotation audit:',folder,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=[future.result() for future in as_completed([pool.submit(run,j) for j in jobs])]
    (folder/'summary.json').write_text(json.dumps(dict(rows=rows),indent=2))
    print(rows,flush=True)
    if any(r['return_code'] or not r['read_only_outcomes_match'] for r in rows):
        raise SystemExit(1)


if __name__=='__main__':
    main()
