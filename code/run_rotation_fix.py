"""Test demand-aware rotation alone and with the two hotspot protections."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import yaml

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    validation=read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs']
    manifests={}
    combined=next(j['scenario_manifest'] for j in validation if j['plan_treatment']=='combined')
    for name,source in [('wind',ROOT/'scenarios/old_airport_road'),('combined',Path(combined).parent)]:
        scenario=folder/'scenarios'/name
        scenario.mkdir(parents=True)
        for filename in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
            shutil.copy2(source/filename,scenario/filename)
        data=yaml.safe_load((scenario/'corridor.yaml').read_text())
        data['safety']['demand_aware_rotation']=True
        (scenario/'corridor.yaml').write_text(yaml.safe_dump(data,sort_keys=False))
        manifests[name]=str(scenario/'corridor.yaml')
    jobs=[]
    def add(template,treatment,manifest=None):
        case=folder/f'{len(jobs):03d}_{treatment}_s{template["seed"]}_d{template["load"]}'
        case.mkdir()
        job=dict(template,id=case.name,rotation_treatment=treatment,reference_spec=template['spec_file'],spec_file=str(case/'spec.json'))
        if manifest:
            job['scenario_manifest']=manifest
        else:
            job.pop('scenario_manifest',None)
        (case/'spec.json').write_text(json.dumps(job,indent=2))
        jobs.append(job)
    for template in validation:
        if template['plan_treatment']=='current':
            add(template,'wind_rotation',manifests['wind'])
            if template['seed']==4107 and template['load'] in (1,4):
                add(template,'legacy_control')
        else:
            add(template,'combined_rotation',manifests['combined'])
    legacy=read(ROOT/'experiments/results/path_geometry/d957aa2c512b/plan.json')['jobs']
    nominal=next(j for j in legacy if j['seed']==4102 and j['load']==1)
    add(nominal,'wind_rotation',manifests['wind'])
    combined_nominal=next(j for j in read(ROOT/'experiments/results/path_geometry/ef1cb820ecb8/plan.json')['jobs']
                          if j['plan_treatment']=='combined' and j['load']==1)
    add(combined_nominal,'combined_rotation',manifests['combined'])
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list((folder/'scenarios').glob('*/*'))
    inputs += [ROOT/'brutal_part_b_worker.py',ROOT/'path_geometry_worker.py']
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'path_geometry_worker.py' if job.get('scenario_manifest') else 'brutal_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=read(case/'result.json') if (case/'result.json').exists() else None
        cycle=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],treatment=job['rotation_treatment'],return_code=code,
            software_passed=bool(data and data['software_passed']),completed=cycle.get('completed'),collisions=cycle.get('collisions'),fully_drained=cycle.get('fully_drained'))
    rows=[]
    print('Rotation correction:',folder,'cases',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
