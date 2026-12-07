"""Sham and signed 0.25-m path perturbations with matched full-episode checks."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from path_geometry_diagnostic import offset_path

ROOT=Path(__file__).resolve().parent
LANE=':cluster_11155831177_11228965364_11228965365_11228965373_5_0'


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    base=ROOT/'scenarios/old_airport_road'
    source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.iterdir() if p.is_file()}
    reference=json.loads((ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json').read_text())
    jobs=[]
    for offset in (0.,-.25,.25):
        scenario=folder/'scenarios'/f'offset_{offset}'
        scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
            shutil.copy2(base/name,scenario/name)
        tree=ET.parse(scenario/'corridor.net.xml')
        lane=next(l for l in tree.getroot().iter('lane') if l.get('id')==LANE)
        points=[tuple(map(float,p.split(','))) for p in lane.get('shape').split()]
        if offset:
            shifted=offset_path(points,offset)
            lane.set('shape',' '.join(f'{x:.12f},{y:.12f}' for x,y in shifted))
            lane.set('length',str(sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(shifted,shifted[1:]))))
        # Sham rewrites XML only; its physical trajectories must match.
        tree.write(scenario/'corridor.net.xml',encoding='utf-8',xml_declaration=True)
        for seed in (4101,4102):
            original=next(j for j in reference['jobs'] if j['category']=='load' and j['area']=='old_airport_road'
                          and j['load']==1 and j['seed']==seed and j['controller']=='ppo')
            case=folder/f'{len(jobs):03d}_s{seed}_offset{offset}'
            case.mkdir()
            job=dict(original,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),horizon=1800,
                     offset_m=offset,lane=LANE,original_spec=original['spec_file'],spec_file=str(case/'spec.json'))
            (case/'spec.json').write_text(json.dumps(job,indent=2))
            jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'path_geometry_worker.py',ROOT/'path_geometry_diagnostic.py']
    inputs += list((folder/'scenarios').glob('*/*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,source_sha256=source_hashes,
        limit='Uncalibrated geometry sensitivity test. Only one internal lane shape/length changes; endpoints, connections and foe tables stay fixed.'),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def execute(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        report=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        cycle=report['cycles'][0] if report and report['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],offset_m=job['offset_m'],return_code=code,
                    software_passed=bool(report and report['software_passed']),collisions=cycle.get('collisions'))
    print('Path geometry:',folder,'cases',len(jobs),flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(execute,j) for j in jobs]):
            row=future.result()
            records.append(row)
            (folder/'progress.json').write_text(json.dumps(records,indent=2))
            print(len(records),row,flush=True)
    changed=[name for name,digest in {**hashes,**source_hashes}.items() if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=changed),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
