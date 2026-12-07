"""Compare physics resolution with equal 60-second warmup and logical policy interval."""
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
import yaml

ROOT=Path(__file__).resolve().parent


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    reference=json.loads((ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json').read_text())
    jobs=[]
    production={}
    for area in ('old_airport_road','trinity'):
        source=ROOT/'scenarios'/area
        production.update({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()})
        for dt in (1.,.5,.2):
            scenario=folder/'scenarios'/f'{area}_dt{dt}'
            scenario.mkdir(parents=True)
            for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
                shutil.copy2(source/name,scenario/name)
            manifest=yaml.safe_load((scenario/'corridor.yaml').read_text())
            manifest['simulation']['step_length_s']=dt
            (scenario/'corridor.yaml').write_text(yaml.safe_dump(manifest,sort_keys=False))
            cfg=ET.parse(scenario/'corridor.sumocfg')
            cfg.getroot().find('processing/step-length').set('value',str(dt))
            cfg.write(scenario/'corridor.sumocfg',encoding='utf-8',xml_declaration=True)
            for seed in (4101,4102):
                original=next(j for j in reference['jobs'] if j['category']=='load' and j['area']==area and j['seed']==seed
                              and j['load']==1 and j['controller']=='ppo')
                case=folder/f'{len(jobs):03d}_{area}_dt{dt}_s{seed}'
                case.mkdir()
                job=dict(original,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),horizon=1800,step_s=dt,
                         reference_spec=original['spec_file'],spec_file=str(case/'spec.json'))
                (case/'spec.json').write_text(json.dumps(job,indent=2))
                jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'path_geometry_worker.py',ROOT/'brutal_part_b_worker.py']
    inputs += list((folder/'scenarios').glob('*/*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,source_sha256=production,
        scope='Physics-step sensitivity. Driving profiles, geometry and signal programs unchanged. Fixed 60-second warmup and 5-second policy interval.'),indent=2))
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
        report=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else None
        cycle=report['cycles'][0] if report and report['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],area=job['area'],seed=job['seed'],step_s=job['step_s'],return_code=code,
                    software_passed=bool(report and report['software_passed']),collisions=cycle.get('collisions'),
                    completed=cycle.get('completed'),fully_drained=cycle.get('fully_drained'))
    rows=[]
    print('Time resolution:',folder,'cases',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result()
            rows.append(row)
            (folder/'progress.json').write_text(json.dumps(rows,indent=2))
            print(len(rows),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in {**hashes,**production}.items()
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Completed:',folder,flush=True)


if __name__=='__main__':
    main()
