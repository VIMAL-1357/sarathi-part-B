"""Reproduce the ISRO regression with exact continuations, then test isolated turn greens."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib,json,os,shutil,subprocess,sys,uuid
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from saarathi.signal_plan import split_turn
TLS='cluster_4703745979_6884057005'
def read(p):return json.loads(Path(p).read_text())
def main():
    diagnostic=Path((ROOT/'experiments/results/isro_correction/latest.txt').read_text());capture=diagnostic/'capture/capture.json';base=read(capture.parent/'spec.json')
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def control(t):
        p=diagnostic/f'control_{t}/spec.json';p.parent.mkdir();item=dict(base,capture=str(capture),snapshot_time=t,variant='control',spec_file=str(p));p.write_text(json.dumps(item,indent=2))
        with (p.parent/'run.log').open('w') as log:r=subprocess.run([sys._base_executable,'merge_collision_worker.py','continue',str(p)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
        out=read(p.parent/'replay.json');return dict(time=t,return_code=r.returncode,initial_matches=out['initial_state_matches'],trajectory_matches=out['trajectory_matches'],target_collision_ticks=len(out['target_collisions']))
    with ThreadPoolExecutor(max_workers=2) as pool:controls=list(pool.map(control,[674,682]))
    (diagnostic/'controls.json').write_text(json.dumps(controls,indent=2));print('Controls:',controls,flush=True)
    if not all(r['return_code']==0 and r['initial_matches'] and r['trajectory_matches'] and r['target_collision_ticks']==2 for r in controls):raise RuntimeError('Unmatched ISRO continuation control')
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12];folder.mkdir()
    manifests={};generation={}
    for kind,source in [('isro',ROOT/'scenarios/old_airport_road'),('single_isro',ROOT/'experiments/results/path_geometry/b463888f1199/scenario')]:
        scenario=folder/'scenarios'/kind;scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):shutil.copy2(source/name,scenario/name)
        generation[kind]=split_turn(scenario/'corridor.net.xml',TLS,8)
        data=yaml.safe_load((scenario/'corridor.yaml').read_text());data['network'].setdefault('protected_permissive_links',[]).append(dict(tls=TLS,link_index=8));data['safety']['demand_aware_rotation']=False
        (scenario/'corridor.yaml').write_text(yaml.safe_dump(data,sort_keys=False));manifests[kind]=str(scenario/'corridor.yaml')
    templates=[j for j in read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs'] if j['plan_treatment']=='current' and j['seed'] in (4107,4108) and j['load'] in (1,4,8)]
    prior=read(ROOT/'experiments/results/path_geometry/b463888f1199/plan.json')['jobs'];old=next(j for j in prior if j['seed']==4102);templates.append(read(old['reference_spec']))
    prior={(j['seed'],j['load']):j['spec_file'] for j in prior if j['geometry_treatment']=='single_turn'}
    jobs=[]
    for template in templates:
        kinds=['isro','single_isro']
        if template['seed']==4108 and template['load'] in (1,4):kinds.append('control')
        for kind in kinds:
            case=folder/f'{len(jobs):03d}_{kind}_s{template["seed"]}_d{template["load"]}';case.mkdir()
            item=dict(template,id=case.name,reference_spec=template['spec_file'],single_path_reference=prior.get((template['seed'],template['load'])),spec_file=str(case/'spec.json'),isro_treatment=kind)
            item.pop('scenario_manifest',None)
            if kind!='control':item['scenario_manifest']=manifests[kind]
            (case/'spec.json').write_text(json.dumps(item,indent=2));jobs.append(item)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list((folder/'scenarios').glob('*/*'))+[ROOT/'path_geometry_worker.py']+list((ROOT/'scenarios/old_airport_road').glob('*.*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,diagnostic=str(diagnostic),generation=generation),indent=2))
    (diagnostic/'validation_directory.txt').write_text(str(folder));print('ISRO validation:',folder,'cases',len(jobs),flush=True)
    def run(j):
        case=Path(j['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:r=subprocess.run([sys._base_executable,'path_geometry_worker.py' if j.get('scenario_manifest') else 'brutal_part_b_worker.py',j['spec_file']],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600);code=r.returncode
            except subprocess.TimeoutExpired:code=-1
        result=read(case/'result.json') if (case/'result.json').exists() else {};c=result.get('cycles',[{}])[0]
        return dict(id=j['id'],return_code=code,software_passed=result.get('software_passed'),collisions=c.get('collisions'),completed=c.get('completed'),fully_drained=c.get('fully_drained'))
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result();rows.append(row);(folder/'progress.json').write_text(json.dumps(rows,indent=2));print(len(rows),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2));print('Completed:',folder,flush=True)
if __name__=='__main__':main()
