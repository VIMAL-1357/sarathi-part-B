"""One-at-a-time and combined protected-turn plans for reproduced hotspots."""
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
TARGETS=dict(doddanekundi=('GS_cluster_12134224862_12134224863_3806514512_3806514513',2),
             yamlur=('GS_cluster_10034231484_10034231485_10034231486_10034231487',8))


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    source=ROOT/'scenarios/old_airport_road'
    reference=read(ROOT/'experiments/results/path_geometry/d957aa2c512b/plan.json')['jobs']
    templates=[j for j in reference if (j['seed'],j['load']) in ((4102,1),(4105,4))]
    jobs=[]
    changes={}
    for treatment,targets in [('doddanekundi',['doddanekundi']),('yamlur',['yamlur']),('combined',['doddanekundi','yamlur'])]:
        scenario=folder/'scenarios'/treatment
        scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
            shutil.copy2(source/name,scenario/name)
        changes[treatment]=[split_turn(scenario/'corridor.net.xml',*TARGETS[target]) for target in targets]
        for template in templates:
            case=folder/f'{len(jobs):03d}_{treatment}_s{template["seed"]}_d{template["load"]}'
            case.mkdir()
            job=dict(template,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),
                     reference_spec=template['spec_file'],plan_treatment=treatment,spec_file=str(case/'spec.json'))
            (case/'spec.json').write_text(json.dumps(job,indent=2))
            jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list((folder/'scenarios').glob('*/*'))
    inputs += [source/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,changes=changes,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                process=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=process.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=read(case/'result.json') if (case/'result.json').exists() else None
        cycle=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],treatment=job['plan_treatment'],
            return_code=code,software_passed=bool(data and data['software_passed']),collisions=cycle.get('collisions'),
            completed=cycle.get('completed'),fully_drained=cycle.get('fully_drained'))
    rows=[]
    print('Hotspot plans:',folder,flush=True)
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
