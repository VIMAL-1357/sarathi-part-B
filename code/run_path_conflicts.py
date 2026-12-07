"""Copied-network counterfactual for a missing straight/turn conflict relation."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
NODE='cluster_11155831177_11228965364_11228965365_11228965373'


def add_bit(text,index):
    if set(text)-{'0','1'} or not 0<=index<len(text):
        raise ValueError('Invalid request bitset/index')
    return format(int(text,2)|(1<<index),f'0{len(text)}b')


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    source=ROOT/'scenarios/old_airport_road'
    originals={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()}
    reference=json.loads((ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json').read_text())
    jobs=[]
    for treatment in ('sham','foes_only','foes_entry_yield'):
        scenario=folder/'scenarios'/treatment
        scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
            shutil.copy2(source/name,scenario/name)
        tree=ET.parse(scenario/'corridor.net.xml')
        junction=next(j for j in tree.getroot().findall('junction') if j.get('id')==NODE)
        requests={int(r.get('index')):r for r in junction.findall('request')}
        if treatment!='sham':
            requests[4].set('foes',add_bit(requests[4].get('foes'),5))
            requests[5].set('foes',add_bit(requests[5].get('foes'),4))
            requests[5].set('response',add_bit(requests[5].get('response'),4))
        if treatment=='foes_entry_yield':
            requests[5].set('cont','0')
        tree.write(scenario/'corridor.net.xml',encoding='utf-8',xml_declaration=True)
        for seed in (4101,4102):
            original=next(j for j in reference['jobs'] if j['category']=='load' and j['area']=='old_airport_road'
                          and j['load']==1 and j['seed']==seed and j['controller']=='ppo')
            case=folder/f'{len(jobs):03d}_{treatment}_s{seed}'
            case.mkdir()
            job=dict(original,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),horizon=1800,
                     request_treatment=treatment,original_spec=original['spec_file'],spec_file=str(case/'spec.json'))
            (case/'spec.json').write_text(json.dumps(job,indent=2))
            jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'path_geometry_worker.py']+list((folder/'scenarios').glob('*/*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,source_sha256=originals,
        limit='Manual request-matrix counterfactual in copies; not a production/netconvert correction or calibrated geometry claim'),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'path_geometry_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        data=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        cycle=data['cycles'][0] if data and data['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],treatment=job['request_treatment'],
                    return_code=code,software_passed=bool(data and data['software_passed']),
                    collisions=cycle.get('collisions'),fully_drained=cycle.get('fully_drained'))
    print('Path-conflict diagnostic:',folder,flush=True)
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in {**hashes,**originals}.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
