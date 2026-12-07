"""New seed/load comparisons of the combined plan against the current default."""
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
    folder=ROOT/'experiments/results/hotspot_validation'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    reference=json.loads((ROOT/'experiments/results/path_geometry/ef1cb820ecb8/plan.json').read_text())
    manifest=next(j['scenario_manifest'] for j in reference['jobs'] if j['plan_treatment']=='combined')
    template=next(j for j in reference['jobs'] if j['plan_treatment']=='combined')
    models=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/models'
    jobs=[]
    for seed in (4107,4108):
        for load in (1,2,4,8):
            routes=folder/'routes'/f'old_airport_road_s{seed}_d{load}.xml'
            for candidate in (False,True):
                case=folder/f'{len(jobs):03d}_s{seed}_d{load}_{"combined" if candidate else "current"}'
                case.mkdir()
                job=dict(template,id=case.name,seed=seed,load=load,horizon=1800 if load==1 else 900,
                    routes=str(routes),model=str(models/f's{(11,22,33)[seed%3]}.zip'),
                    plan_treatment='combined' if candidate else 'current',spec_file=str(case/'spec.json'))
                if candidate:
                    job['scenario_manifest']=manifest
                else:
                    job.pop('scenario_manifest',None)
                (case/'spec.json').write_text(json.dumps(job,indent=2))
                jobs.append(job)
    plan=dict(jobs=jobs,scope='Fresh traffic seeds; previously inspected area, not a pristine area holdout')
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    print('Hotspot validation:',folder,flush=True)
    with (folder/'prepare.log').open('w') as log:
        subprocess.run([sys.executable,'prepare_brutal_routes.py',str(folder/'plan.json'),'old_airport_road'],
            cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'brutal_part_b_worker.py',ROOT/'path_geometry_worker.py']
    inputs += [Path(j[k]) for j in jobs for k in ('routes','model')]
    inputs += [Path(manifest).parent/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    inputs += [ROOT/'scenarios/old_airport_road'/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    plan['sha256']=hashes
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,'path_geometry_worker.py' if job.get('scenario_manifest') else 'brutal_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        c=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],seed=job['seed'],load=job['load'],plan_treatment=job['plan_treatment'],spec_file=job['spec_file'],
            return_code=code,software_passed=bool(data and data['software_passed']),collisions=c.get('collisions'),completed=c.get('completed'),fully_drained=c.get('fully_drained'))
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            records.append(row)
            (folder/'progress.json').write_text(json.dumps(records,indent=2))
            print(len(records),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
