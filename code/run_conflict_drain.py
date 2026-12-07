"""Extend only the fresh-seed nominal pairs, preserving their original prefix."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent


def main():
    source=ROOT/'experiments/results/conflict_validation/e35aa7bdc67b'
    folder=ROOT/'experiments/results/conflict_drain'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    jobs=[]
    for original in json.loads((source/'plan.json').read_text())['jobs']:
        if original['load']!=1:
            continue
        case=folder/original['id']
        case.mkdir()
        job=dict(original,horizon=1800,prefix_reference=original['spec_file'],spec_file=str(case/'spec.json'))
        (case/'spec.json').write_text(json.dumps(job,indent=2))
        jobs.append(job)
    source_plan=json.loads((source/'plan.json').read_text())
    hashes={name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in source_plan['sha256']}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        cycle=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],return_code=code,
            software_passed=bool(data and data['software_passed']),fully_drained=cycle.get('fully_drained'),
            collisions=cycle.get('collisions'),completed=cycle.get('completed'))
    print('Conflict drain:',folder,flush=True)
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
