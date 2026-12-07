"""New-seed/load checks for the Trinity-only sublane-preference candidate."""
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
    folder=ROOT/'experiments/results/lateral_holdout'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    reference=json.loads((ROOT/'experiments/results/local_lateral/50a64d30c70b/plan.json').read_text())
    template=next(j for j in reference['jobs'] if j['area']=='trinity' and j['treatment']=='control')
    models=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/models'
    jobs=[]
    for seed in (4103,4104):
        for load in (1,4,8):
            route=folder/'routes'/f'trinity_s{seed}_d{load}.xml'
            for treatment in ('control','sublane_zero'):
                case=folder/f'{len(jobs):03d}_s{seed}_d{load}_{treatment}'
                case.mkdir()
                job=dict(template,id=case.name,seed=seed,load=load,treatment=treatment,horizon=900,
                    model=str(models/f's{(11,22,33)[seed%3]}.zip'),routes=str(route),spec_file=str(case/'spec.json'))
                (case/'spec.json').write_text(json.dumps(job,indent=2))
                jobs.append(job)
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    plan=dict(jobs=jobs,scope='New traffic seeds, same previously inspected area; not a pristine unseen-area evaluation')
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    print('Holdout stress:',folder,'cases',len(jobs),flush=True)
    with (folder/'prepare.log').open('w') as log:
        subprocess.run([sys.executable,'prepare_brutal_routes.py',str(folder/'plan.json'),'trinity'],
                       cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'lateral_treatments.py',ROOT/'local_lateral_worker.py']
    inputs += [Path(j[k]) for j in jobs for k in ('routes','model')]
    inputs += [ROOT/'scenarios/trinity'/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    plan['sha256']=hashes
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    def execute(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,'local_lateral_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        result=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        cycle=result['cycles'][0] if result and result['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],treatment=job['treatment'],
                    return_code=code,software_passed=bool(result and result['software_passed']),
                    collisions=cycle.get('collisions'),completed=cycle.get('completed'),scheduled=cycle.get('scheduled'))
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(execute,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),'/',len(jobs),row['seed'],row['load'],row['treatment'],row['return_code'],row['collisions'],row['completed'],flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
