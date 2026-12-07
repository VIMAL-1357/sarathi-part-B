"""Fresh-seed/load validation of the copied conflict-plus-entry-yield candidate."""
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
    folder=ROOT/'experiments/results/conflict_validation'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    reference=json.loads((ROOT/'experiments/results/path_geometry/6b71a52db835/plan.json').read_text())
    models=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/models'
    jobs=[]
    for seed in (4105,4106):
        for load in (1,4,8):
            route=folder/'routes'/f'old_airport_road_s{seed}_d{load}.xml'
            for treatment in ('sham','foes_entry_yield'):
                template=next(j for j in reference['jobs'] if j['request_treatment']==treatment)
                case=folder/f'{len(jobs):03d}_s{seed}_d{load}_{treatment}'
                case.mkdir()
                job=dict(template,id=case.name,seed=seed,load=load,horizon=900,
                    model=str(models/f's{(11,22,33)[seed%3]}.zip'),routes=str(route),spec_file=str(case/'spec.json'))
                (case/'spec.json').write_text(json.dumps(job,indent=2))
                jobs.append(job)
    plan=dict(jobs=jobs,scope='Fresh traffic seeds on an already-inspected area; finite-horizon diagnostics, not calibrated network acceptance')
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    print('Conflict validation:',folder,'cases',len(jobs),flush=True)
    with (folder/'prepare.log').open('w') as log:
        subprocess.run([sys.executable,'prepare_brutal_routes.py',str(folder/'plan.json'),'old_airport_road'],
                       cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'path_geometry_worker.py',ROOT/'brutal_part_b_worker.py']
    inputs += [Path(j[k]) for j in jobs for k in ('routes','model')]
    inputs += [Path(j['scenario_manifest']).parent/name for j in jobs
               for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    plan['sha256']=hashes
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        c=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],
                    treatment=job['request_treatment'],return_code=code,software_passed=bool(data and data['software_passed']),
                    collisions=c.get('collisions'),completed=c.get('completed'),scheduled=c.get('scheduled'))
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),'/',len(jobs),row['seed'],row['load'],row['treatment'],row['return_code'],row['collisions'],row['completed'],flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
