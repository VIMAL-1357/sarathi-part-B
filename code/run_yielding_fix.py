"""Yielding/clearance corrections with filtering retained and detection unchanged."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import copy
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


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    validation=read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs']
    template=next(j for j in validation if j['plan_treatment']=='combined')
    source=Path(template['scenario_manifest']).parent
    selected=[j for j in validation if j['plan_treatment']=='combined' and (j['seed'],j['load']) in ((4107,4),(4108,1))]
    selected += [j for j in read(ROOT/'experiments/results/path_geometry/ef1cb820ecb8/plan.json')['jobs'] if j['plan_treatment']=='combined' and j['load']==1]
    jobs=[]
    for treatment in ('extra_gap','wait_buffer','cautious_filtering'):
        scenario=folder/'scenarios'/treatment
        scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):
            shutil.copy2(source/name,scenario/name)
        manifest=yaml.safe_load((scenario/'corridor.yaml').read_text())
        manifest['safety']['demand_aware_rotation']=False
        profile=copy.deepcopy(manifest['behaviour']['profiles'][manifest['behaviour']['active']])
        profile.setdefault('all',{})['jm_extra_gap_m']=2.
        if treatment in ('wait_buffer','cautious_filtering'):
            profile['all']['jm_advance']=0
        types=ET.parse(scenario/'vtypes.add.xml')
        for vehicle in types.getroot().findall('vType'):
            vehicle.set('jmExtraGap','2')
            if treatment in ('wait_buffer','cautious_filtering'):
                vehicle.set('jmAdvance','0')
            if treatment=='cautious_filtering':
                vehicle.set('jmTimegapMinor','1.5')
                vehicle.set('impatience','off')
                vehicle.set('lcPushy','0')
                vehicle.set('lcAssertive','1')
                vehicle.set('minGapLat',str(max(float(vehicle.get('minGapLat','.35')),.35)))
                profile.setdefault(vehicle.get('id'),{}).update(jm_timegap_minor_s=1.5,impatience='off',lc_pushy=0.,lc_assertive=1.,
                    min_lateral_gap_m=max(float(vehicle.get('minGapLat')),.35))
        types.write(scenario/'vtypes.add.xml',encoding='utf-8',xml_declaration=True)
        manifest['behaviour']['profiles'][treatment]=profile
        manifest['behaviour']['active']=treatment
        (scenario/'corridor.yaml').write_text(yaml.safe_dump(manifest,sort_keys=False))
        for original in selected:
            case=folder/f'{len(jobs):03d}_{treatment}_s{original["seed"]}_d{original["load"]}'
            case.mkdir()
            job=dict(original,id=case.name,scenario_manifest=str(scenario/'corridor.yaml'),
                     yield_treatment=treatment,reference_spec=original['spec_file'],spec_file=str(case/'spec.json'))
            (case/'spec.json').write_text(json.dumps(job,indent=2))
            jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list((folder/'scenarios').glob('*/*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,
        limits='Filtering resolution, class mix, geometry and collision detection retained. Provisional driver-model corrections; not field calibration.'),indent=2))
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
        report=read(case/'result.json') if (case/'result.json').exists() else None
        c=report['cycles'][0] if report and report['cycles'] else {}
        return dict(id=job['id'],spec_file=job['spec_file'],seed=job['seed'],load=job['load'],treatment=job['yield_treatment'],return_code=code,
            software_passed=bool(report and report['software_passed']),collisions=c.get('collisions'),completed=c.get('completed'),fully_drained=c.get('fully_drained'))
    rows=[]
    print('Yield correction:',folder,'cases',len(jobs),flush=True)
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
