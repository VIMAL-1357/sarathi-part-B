"""Check shell-owned rotation against the archived environment-owned implementation."""
import hashlib,json,os,subprocess,sys,uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    source=ROOT/'experiments/results/path_geometry/e964f6d6e2fa'
    folder=ROOT/'experiments/results/path_geometry'/uuid.uuid4().hex[:12]
    folder.mkdir()
    jobs=[]
    for job in json.loads((source/'plan.json').read_text())['jobs']:
        if (job['rotation_treatment'],job['seed'],job['load']) not in [('legacy_control',4107,1),('wind_rotation',4107,1),('wind_rotation',4108,4)]:continue
        case=folder/job['id'];case.mkdir()
        item=dict(job,reference_spec=job['spec_file'],spec_file=str(case/'spec.json'))
        (case/'spec.json').write_text(json.dumps(item,indent=2));jobs.append(item)
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src/saarathi').glob('*.py')}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            result=subprocess.run([sys._base_executable,'path_geometry_worker.py' if job.get('scenario_manifest') else 'brutal_part_b_worker.py',job['spec_file']],env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        actual=json.loads((case/'result.json').read_text());old=json.loads((Path(job['reference_spec']).parent/'result.json').read_text())
        fields=['completed','collisions','fully_drained','teleports','completed_delay_s','peak_queue_pcu']
        a,b=actual['cycles'][0],old['cycles'][0]
        return dict(id=job['id'],return_code=result.returncode,software_passed=actual['software_passed'],comparison={k:dict(actual=a.get(k),reference=b.get(k)) for k in fields},matches=all(a.get(k)==b.get(k) for k in fields))
    print(folder,flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(run,jobs))
    output=dict(rows=rows,changed_inputs=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h])
    (folder/'execution.json').write_text(json.dumps(output,indent=2));print(json.dumps(output),flush=True)
if __name__=='__main__':main()
