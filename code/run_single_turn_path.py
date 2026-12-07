"""Compare a single turn path with unchanged production geometry and traffic."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib,json,os,shutil,subprocess,sys,uuid
from pathlib import Path
from single_turn_path import single_turn_path
ROOT=Path(__file__).resolve().parent
def read(p):return json.loads(Path(p).read_text())
def main():
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12];scenario=folder/'scenario';scenario.mkdir(parents=True)
    for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):shutil.copy2(ROOT/'scenarios/old_airport_road'/name,scenario/name)
    single_turn_path(ROOT/'scenarios/old_airport_road/corridor.net.xml',scenario/'corridor.net.xml')
    templates=[j for j in read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs'] if j['plan_treatment']=='current' and ((j['seed']==4107 and j['load']==1) or (j['seed']==4108 and j['load'] in (1,4,8)))]
    old=next(j for j in read(ROOT/'experiments/results/path_geometry/e964f6d6e2fa/plan.json')['jobs'] if j['rotation_treatment']=='wind_rotation' and j['seed']==4102 and j['load']==1)
    old=read(old['reference_spec']);templates.append(old)
    jobs=[]
    for template in templates:
        for variant in (['single_turn','control'] if template['seed']==4108 and template['load'] in (1,4) else ['single_turn']):
            case=folder/f'{len(jobs):03d}_{variant}_s{template["seed"]}_d{template["load"]}';case.mkdir()
            item=dict(template,id=case.name,reference_spec=template['spec_file'],spec_file=str(case/'spec.json'),geometry_treatment=variant)
            item.pop('scenario_manifest',None)
            if variant=='single_turn':item['scenario_manifest']=str(scenario/'corridor.yaml')
            (case/'spec.json').write_text(json.dumps(item,indent=2));jobs.append(item)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list(scenario.glob('*.*'))+[ROOT/'single_turn_path.py',ROOT/'path_geometry_worker.py']
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,scope='Remove duplicate fan-out from one incoming lane at unsignalized node 10588579709; no driver or collision detection changes.'),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(j):
        case=Path(j['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:r=subprocess.run([sys._base_executable,'path_geometry_worker.py' if j.get('scenario_manifest') else 'brutal_part_b_worker.py',j['spec_file']],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600);code=r.returncode
            except subprocess.TimeoutExpired:code=-1
        result=read(case/'result.json') if (case/'result.json').exists() else {};c=result.get('cycles',[{}])[0]
        return dict(id=j['id'],return_code=code,software_passed=result.get('software_passed'),collisions=c.get('collisions'),completed=c.get('completed'),fully_drained=c.get('fully_drained'))
    print(folder,flush=True);rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result();rows.append(row);(folder/'progress.json').write_text(json.dumps(rows,indent=2));print(row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2))
    print('Finished',folder,flush=True)
if __name__=='__main__':main()
