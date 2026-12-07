"""Test native SUMO turn-aware alignment from origin, retaining filtering."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from copy import deepcopy
import hashlib,json,os,shutil,subprocess,sys,uuid,xml.etree.ElementTree as ET
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scenarios')]
from saarathi.scenario import load_scenario
import build_corridor

def read(p):return json.loads(Path(p).read_text())
def main():
    diagnostic=Path((ROOT/'experiments/results/isro_correction/latest.txt').read_text())
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12];folder.mkdir();manifests={}
    for kind,source,distance in [('wind_alignment_60',ROOT/'scenarios/old_airport_road',60),('single_alignment_60',ROOT/'experiments/results/path_geometry/b463888f1199/scenario',60),('alignment_sham',ROOT/'scenarios/old_airport_road',0)]:
        scenario=folder/'scenarios'/kind;scenario.mkdir(parents=True)
        for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml','routes.rou.xml'):shutil.copy2(source/name,scenario/name)
        data=yaml.safe_load((scenario/'corridor.yaml').read_text());profile=deepcopy(data['behaviour']['profiles'][data['behaviour']['active']]);profile.setdefault('all',{})['lc_turn_alignment_distance_m']=distance
        data['behaviour']['active']=kind;data['behaviour']['profiles'][kind]=profile
        (scenario/'corridor.yaml').write_text(yaml.safe_dump(data,sort_keys=False));build_corridor.SCENARIO=load_scenario(scenario/'corridor.yaml')
        rendered=build_corridor.vehicle_types_xml()
        before=ET.parse(source/'vtypes.add.xml').getroot();after=ET.fromstring(rendered)
        for v in before.findall('vType'):
            actual=after.find(f"vType[@id='{v.get('id')}']");attributes=dict(actual.attrib);value=attributes.pop('lcTurnAlignmentDistance')
            if float(value)!=distance or attributes!=v.attrib:raise AssertionError('Unexpected nonalignment vehicle-type change: '+v.get('id'))
        if ET.tostring(before.find('vTypeDistribution'))!=ET.tostring(after.find('vTypeDistribution')):
            # Whitespace tails are not part of the distribution's meaning.
            if before.find('vTypeDistribution').attrib!=after.find('vTypeDistribution').attrib:raise AssertionError('Class distribution changed')
        (scenario/'vtypes.add.xml').write_text(rendered);manifests[kind]=str(scenario/'corridor.yaml')
    templates=[j for j in read(ROOT/'experiments/results/hotspot_validation/2576ef4034b7/plan.json')['jobs'] if j['plan_treatment']=='current' and j['seed'] in (4107,4108) and j['load'] in (1,4,8)]
    prior=read(ROOT/'experiments/results/path_geometry/b463888f1199/plan.json')['jobs'];old=next(j for j in prior if j['seed']==4102);templates.append(read(old['reference_spec']))
    previous={(j['seed'],j['load']):j['spec_file'] for j in prior if j['geometry_treatment']=='single_turn'};jobs=[]
    for template in templates:
        kinds=['wind_alignment_60','single_alignment_60']
        if (template['seed'],template['load']) in [(4107,1),(4108,4)]:kinds.append('alignment_sham')
        for kind in kinds:
            case=folder/f'{len(jobs):03d}_{kind}_s{template["seed"]}_d{template["load"]}';case.mkdir()
            item=dict(template,id=case.name,reference_spec=template['spec_file'],single_path_reference=previous.get((template['seed'],template['load'])),spec_file=str(case/'spec.json'),alignment_treatment=kind,scenario_manifest=manifests[kind]);(case/'spec.json').write_text(json.dumps(item,indent=2));jobs.append(item)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+list((folder/'scenarios').glob('*/*'))+[ROOT/'scenarios/build_corridor.py',ROOT/'path_geometry_worker.py']+list((ROOT/'scenarios/old_airport_road').glob('*.*'))
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs};(folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,scope='Native lcTurnAlignmentDistance=60 metres; explicit zero sham controls. Filtering and all other driver attributes retained.'),indent=2));(diagnostic/'alignment_validation_directory.txt').write_text(str(folder))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(j):
        case=Path(j['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:r=subprocess.run([sys._base_executable,'path_geometry_worker.py',j['spec_file']],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600);code=r.returncode
            except subprocess.TimeoutExpired:code=-1
        result=read(case/'result.json') if (case/'result.json').exists() else {};c=result.get('cycles',[{}])[0]
        return dict(id=j['id'],return_code=code,software_passed=result.get('software_passed'),collisions=c.get('collisions'),completed=c.get('completed'),fully_drained=c.get('fully_drained'))
    rows=[];print('Alignment validation:',folder,'cases',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run,j) for j in jobs]):
            row=future.result();rows.append(row);(folder/'progress.json').write_text(json.dumps(rows,indent=2));print(len(rows),row,flush=True)
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]),indent=2));print('Completed:',folder,flush=True)
if __name__=='__main__':main()
