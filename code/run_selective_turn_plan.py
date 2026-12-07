"""Compare selective protected phasing with existing matched nominal/load controls."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
from selective_turn_plan import split_turn

ROOT=Path(__file__).resolve().parent
TLS='GS_cluster_11155831177_11228965364_11228965365_11228965373'


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    base=ROOT/'scenarios/old_airport_road'
    source_hash={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.iterdir() if p.is_file()}
    scenario=folder/'scenario'
    scenario.mkdir()
    for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
        shutil.copy2(base/name,scenario/name)
    treatment=split_turn(scenario/'corridor.net.xml',TLS,5)
    templates=[]
    original=read(ROOT/'experiments/results/path_geometry/6b71a52db835/plan.json')['jobs']
    templates += [j for j in original if j['request_treatment']=='sham']
    fresh=read(ROOT/'experiments/results/conflict_validation/e35aa7bdc67b/plan.json')['jobs']
    drain=read(ROOT/'experiments/results/conflict_drain/f47b168627a4/plan.json')['jobs']
    templates += [j for j in fresh if j['request_treatment']=='sham' and j['load']>1]
    templates += [j for j in drain if j['request_treatment']=='sham']
    jobs=[]
    for original in templates:
        case=folder/f'{len(jobs):03d}_s{original["seed"]}_d{original["load"]}'
        case.mkdir()
        job=dict(original,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),
                 reference_spec=original['spec_file'],spec_file=str(case/'spec.json'),phase_treatment='selective_protected_turn')
        (case/'spec.json').write_text(json.dumps(job,indent=2))
        jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'path_geometry_worker.py',ROOT/'selective_turn_plan.py']+list(scenario.iterdir())
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,treatment=treatment,sha256=hashes,source_sha256=source_hash),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=read(case/'result.json') if (case/'result.json').exists() else None
        cycle=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],return_code=code,
                    software_passed=bool(data and data['software_passed']),collisions=cycle.get('collisions'),
                    completed=cycle.get('completed'),fully_drained=cycle.get('fully_drained'))
    rows=[]
    print('Selective turn:',folder,'cases',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in {**hashes,**source_hash}.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
