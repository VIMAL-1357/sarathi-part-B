"""Earlier local application: two seeds, matched live-policy full episodes."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent
NODES=dict(old_airport_road='cluster_11155831177_11228965364_11228965365_11228965373',
           trinity='cluster_10560858054_11707460716_1698055324_2694706126')


def main():
    folder=ROOT/'experiments/results/local_lateral'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    source=json.loads((ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json').read_text())
    jobs=[]
    for area,node in NODES.items():
        for seed in (4101,4102):
            template=next(j for j in source['jobs'] if j['category']=='load' and j['area']==area and j['seed']==seed and j['load']==1 and j['controller']=='ppo')
            for treatment in ('control','sham_lc','sham_mode','pushy_zero','sublane_zero','assertive_one','no_sublane_changes'):
                case=folder/f'{len(jobs):03d}_{area}_{seed}_{treatment}'
                case.mkdir()
                spec=dict(template,id=case.name,treatment=treatment,node=node,horizon=1800,
                          original_spec=template['spec_file'])
                path=case/'spec.json'
                spec['spec_file']=str(path)
                path.write_text(json.dumps(spec,indent=2))
                jobs.append(spec)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'lateral_treatments.py',ROOT/'local_lateral_worker.py',ROOT/'brutal_part_b_worker.py']
    inputs += [ROOT/'scenarios'/area/name for area in NODES for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def execute(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,'local_lateral_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        result=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        c=result['cycles'][0] if result and result['cycles'] else None
        return dict(id=job['id'],spec_file=job['spec_file'],area=job['area'],seed=job['seed'],treatment=job['treatment'],
            return_code=code,software_passed=bool(result and result['software_passed']),
            collisions=c['collisions'] if c else None,fully_drained=c['fully_drained'] if c else None)
    print('Local lateral:',folder,'cases',len(jobs),flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(execute,j) for j in jobs]):
            row=future.result()
            records.append(row)
            (folder/'progress.json').write_text(json.dumps(records,indent=2))
            print(len(records),'/',len(jobs),row['area'],row['seed'],row['treatment'],row['return_code'],row['collisions'],row['fully_drained'],flush=True)
    changed=[name for name,digest in hashes.items() if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=changed),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
