"""Test separate service for ISRO's remaining single-lane diverging movements."""
import json,os,shutil,subprocess,sys,uuid,hashlib,xml.etree.ElementTree as E
from pathlib import Path
R=Path(__file__).resolve().parent
f=R/'experiments/results/path_geometry'/uuid.uuid4().hex[:12];s=f/'scenario';s.mkdir(parents=True)
source=R/'experiments/results/path_geometry/eb009b9988ab/scenarios/isro'
for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):shutil.copy2(source/name,s/name)
t=E.parse(s/'corridor.net.xml');logic=t.getroot().find("tlLogic[@id='cluster_4703745979_6884057005']");cycle=sum(float(p.get('duration')) for p in logic.findall('phase'))
for p in list(logic):logic.remove(p)
states=['GGGrrrGGr','rrrrrrrrG','rrrGrrrrr','rrrrGrrrr','rrrrrGrrr'];weights=[60,10,10,30,10];available=cycle-5*5
for state,w in zip(states,weights):
 E.SubElement(logic,'phase',state=state,duration=str(available*w/sum(weights)))
 E.SubElement(logic,'phase',state=''.join('y' if c=='G' else 'r' for c in state),duration='3')
 E.SubElement(logic,'phase',state='r'*9,duration='2')
t.write(s/'corridor.net.xml',encoding='utf-8',xml_declaration=True)
plan=json.loads((R/'experiments/results/hotspot_validation/2576ef4034b7/plan.json').read_text());jobs=[]
for j in plan['jobs']:
 if j['plan_treatment']=='current' and (j['seed'],j['load']) in [(4107,1),(4107,4),(4108,4)]:
  p=f/j['id']/'spec.json';p.parent.mkdir();item=dict(j,reference_spec=j['spec_file'],scenario_manifest=str(s/'corridor.yaml'),spec_file=str(p));p.write_text(json.dumps(item,indent=2));jobs.append(item)
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in list((R/'src/saarathi').glob('*.py'))+list(s.glob('*.*'))}
(f/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,scope='Experimental serialization of links 3,4,5; default unchanged'),indent=2));print(f,flush=True)
env=dict(os.environ,PYTHONPATH=str(R/'.venv/Lib/site-packages'),PATH=str(R/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''));rows=[]
for j in jobs:
 p=Path(j['spec_file']).parent
 with (p/'run.log').open('w') as log:run=subprocess.run([sys._base_executable,'path_geometry_worker.py',j['spec_file']],cwd=R,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
 a=json.loads((p/'result.json').read_text());b=json.loads((Path(j['reference_spec']).parent/'result.json').read_text());events=json.loads((p/'geometry_events.json').read_text())['events'];target={(e['collider'],e['victim'],e['lane']) for e in events if 'cluster_4703745979_6884057005' in e['lane']}
 row=dict(id=j['id'],return_code=run.returncode,software_passed=a['software_passed'],isro_records=len(target),metrics={k:[b['cycles'][0][k],a['cycles'][0][k]] for k in ['collisions','completed','teleports','fully_drained']});rows.append(row);print(row,flush=True);(f/'progress.json').write_text(json.dumps(rows,indent=2))
(f/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
