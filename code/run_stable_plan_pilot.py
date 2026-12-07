"""Three fine-tuning seeds, both rule baselines, 1x/4x/8x traffic and ambulance checks."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/stable_plan_pilot'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    original_models=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/models'
    data=read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs']
    cohorts=[j for j in data if j['plan_treatment']=='current' and j['load'] in (1,4,8)]
    training_route=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/routes/old_airport_road_d1_s4101_c300_normal.xml'
    train=[]
    for seed in (11,22,33):
        case=folder/f'train_s{seed}'
        case.mkdir()
        spec=dict(seed=seed,steps=1024,routes=str(training_route),input_model=str(original_models/f's{seed}.zip'),
                  output_model=str(case/'finetuned.zip'))
        (case/'spec.json').write_text(json.dumps(spec,indent=2))
        train.append(dict(spec,spec_file=str(case/'spec.json')))
    jobs=[]
    def add(template,label,controller,model=None,**extra):
        case=folder/f'{len(jobs):03d}_{label}_s{template["seed"]}_d{template["load"]}'
        case.mkdir()
        spec=dict(template,id=case.name,controller=controller,model=model or template['model'],
                  spec_file=str(case/'spec.json'),model_label=label,**extra)
        spec.pop('scenario_manifest',None)
        (case/'spec.json').write_text(json.dumps(spec,indent=2))
        jobs.append(spec)
    for cohort in cohorts:
        for controller in ('maxp','message_maxp'):
            add(cohort,controller,controller)
        for training in train:
            add(cohort,f'finetuned_s{training["seed"]}','ppo',training['output_model'])
    # Three route-specific emergency tests. The checkpoint choice is fixed
    # before seeing evaluation outcomes, not chosen as the best trial seed.
    turns=[('wind_tunnel','1194673414','1203468965#0'),
           ('doddanekundi','1259593805#0','1091238150#1'),
           ('yamlur','546327978#0','1205171869#0')]
    cohort=next(j for j in cohorts if j['seed']==4107 and j['load']==1)
    source=ET.parse(cohort['routes']).getroot()
    route_pool=[v.find('route').get('edges').split() for v in source.findall('vehicle')]
    # Search the second fixed traffic seed too; route definitions alone are
    # reused, while ordinary demand always remains the immutable 4107 input.
    second=next(j for j in cohorts if j['seed']==4108 and j['load']==1)
    route_pool += [v.find('route').get('edges').split() for v in ET.parse(second['routes']).getroot().findall('vehicle')]
    donor_plan=read(ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json')['jobs']
    donor_paths={j['routes'] for j in donor_plan if j['area']=='old_airport_road' and j['load']==1 and j['category']=='load'}
    for donor in donor_paths:
        route_pool += [v.find('route').get('edges').split() for v in ET.parse(donor).getroot().findall('vehicle')]
    for name,incoming,outgoing in turns:
        edges=next((route for route in route_pool if any(a==incoming and b==outgoing for a,b in zip(route,route[1:]))),None)
        if edges is None:
            raise ValueError('No immutable route traverses '+name)
        index=next(i for i,(a,b) in enumerate(zip(edges,edges[1:])) if a==incoming and b==outgoing)
        root=ET.fromstring(ET.tostring(source))
        root.insert(0,ET.Element('vType',id='pilot_emergency',vClass='emergency',length='5',width='2',minGap='2',accel='2',decel='4.5',maxSpeed='20'))
        ambulance=ET.SubElement(root,'vehicle',id='emergency_'+name,type='pilot_emergency',depart='120',departLane='best')
        ET.SubElement(ambulance,'route',edges=' '.join(edges[index:index+4]))
        # SUMO route files require departure order.
        vehicles=sorted(root.findall('vehicle'),key=lambda v:float(v.get('depart')))
        for vehicle in root.findall('vehicle'):
            root.remove(vehicle)
        root.extend(vehicles)
        route_path=folder/f'ambulance_{name}.xml'
        ET.ElementTree(root).write(route_path,encoding='utf-8',xml_declaration=True)
        for label,model in [('frozen_s11',str(original_models/'s11.zip')),('finetuned_s11',train[0]['output_model'])]:
            for priority in (False,True):
                add(cohort,'ambulance_'+name+'_'+label+'_'+str(priority),'ppo',model,
                    routes=str(route_path),priority=priority,ambulance_route=name,horizon=1800,category='ambulance_pilot')
    plan=dict(training=train,jobs=jobs,
        scope='Bounded fine-tuning on accepted Wind Tunnel-only plan; candidate two-hotspot expansion is not used',
        evaluation_note='No-AI baselines and three fine-tuned policies use identical cohorts. Frozen references exist in hotspot_validation; this is not a convergence claim.')
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'finetune_stable_plan.py',ROOT/'brutal_part_b_worker.py']
    inputs += [ROOT/'scenarios/old_airport_road'/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    inputs += [Path(j['routes']) for j in jobs]+[training_route]+[original_models/f's{s}.zip' for s in (11,22,33)]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    plan['sha256']=hashes
    (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(item,script,stage):
        case=Path(item['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,script,item['spec_file']],cwd=ROOT,env=env,
                    stdout=log,stderr=subprocess.STDOUT,timeout=900 if stage=='train' else 600)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        output=case/('report.json' if stage=='train' else 'result.json')
        report=read(output) if output.exists() else {}
        return dict(stage=stage,spec_file=item['spec_file'],return_code=code,
                    passed=code==0 and bool(report.get('passed' if stage=='train' else 'software_passed')))
    records=[]
    print('Stable-plan pilot:',folder,'training',len(train),'evaluation',len(jobs),flush=True)
    for stage,items,script in [('train',train,'finetune_stable_plan.py'),('evaluate',jobs,'brutal_part_b_worker.py')]:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for future in as_completed([pool.submit(run,item,script,stage) for item in items]):
                row=future.result()
                records.append(row)
                (folder/'progress.json').write_text(json.dumps(records,indent=2))
                print(len(records),row,flush=True)
        if any(not row['passed'] for row in records):
            print('Stage failures retained; dependent evaluation will not run',flush=True)
            break
    changed=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=changed),indent=2))
    print('Completed:',folder,flush=True)
    if changed or any(not r['passed'] for r in records):
        raise SystemExit(1)


if __name__=='__main__':
    main()
