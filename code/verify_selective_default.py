"""Verify default-scenario activation against the already tested selective plan."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent
REFERENCE=ROOT/'experiments/results/path_geometry/d957aa2c512b'


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/selective_default'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    jobs=[]
    for original in read(REFERENCE/'plan.json')['jobs']:
        case=folder/original['id']
        case.mkdir()
        job=dict(original,reference_spec=original['spec_file'],spec_file=str(case/'spec.json'))
        job.pop('scenario_manifest',None)
        (case/'spec.json').write_text(json.dumps(job,indent=2))
        jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'scenarios/build_corridor.py']
    inputs += [ROOT/'scenarios/old_airport_road'/name for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'brutal_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=read(case/'result.json') if (case/'result.json').exists() else None
        expected=read(Path(job['reference_spec']).parent/'result.json')['cycles'][0]
        actual=data['cycles'][0] if data and data['cycles'] else {}
        keys=('scheduled','completed','running','pending','collisions','teleports','queues','regular_loss',
              'clearance_extension_s','green_changes','emergency_trips')
        differences=[k for k in keys if actual.get(k)!=expected[k]]
        return dict(id=job['id'],seed=job['seed'],load=job['load'],return_code=code,
                    software_passed=bool(data and data['software_passed']),differences=differences,
                    passed=code==0 and bool(data and data['software_passed']) and not differences,spec_file=job['spec_file'])
    print('Default verification:',folder,flush=True)
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),row['seed'],row['load'],row['passed'],row['differences'],flush=True)
    changed=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]
    report=dict(expected=len(jobs),completed=len(rows),passed=len(rows)==len(jobs) and all(r['passed'] for r in rows) and not changed,
                changed_inputs=changed,records=rows)
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    print('Verified:',folder/'summary.json',flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
