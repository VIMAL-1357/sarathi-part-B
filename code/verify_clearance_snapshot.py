"""Compare a clearance-scan optimization against immutable pre-change runs."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import pstats
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26'


def read(path):
    return json.loads(Path(path).read_text())


def main():
    diagnostic=Path(sys.argv[1]).resolve()
    folder=ROOT/'experiments/results/clearance_snapshot'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    jobs=[]
    for original in read(SOURCE/'plan.json')['jobs']:
        selected=(original['category']=='load' and original['controller']=='ppo' and original['load'] in (1,8))
        selected |= original['category']=='ambulance' and original['pattern']=='mixed' and original['load']==3
        if not selected:
            continue
        job=dict(original,id=f'{len(jobs):03d}_regression',source_spec=original['spec_file'])
        case=folder/job['id']
        case.mkdir()
        job['spec_file']=str(case/'spec.json')
        Path(job['spec_file']).write_text(json.dumps(job,indent=2))
        jobs.append(job)
    for original in read(diagnostic/'plan.json')['jobs']:
        if original['category']=='profile' and original['load']==8:
            job=dict(original,id=f'{len(jobs):03d}_profile',profile_reference=original['spec_file'])
            case=folder/job['id']
            case.mkdir()
            job['spec_file']=str(case/'spec.json')
            Path(job['spec_file']).write_text(json.dumps(job,indent=2))
            jobs.append(job)
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src/saarathi').glob('*.py')}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes,reference=str(SOURCE),diagnostic=str(diagnostic)),indent=2))
    environment=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    records=[]
    def execute(job):
        case=Path(job['spec_file']).parent
        start=time.perf_counter()
        with (case/'run.log').open('w') as log:
            try:
                proc=subprocess.run([sys._base_executable,'targeted_part_b_worker.py' if job.get('profile') else 'brutal_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=proc.returncode
            except subprocess.TimeoutExpired:
                code=-1
        result=read(case/'result.json') if (case/'result.json').exists() else None
        reference=read(Path(job.get('profile_reference',job['source_spec'])).parent/'result.json')
        keys=('scheduled','completed','running','pending','fully_drained','collisions','teleports',
              'completed_delay_s','clearance_extension_s','green_changes','regular_loss','emergency_trips','queues')
        mismatches=[key for key in keys if not result or not result['cycles']
                    or result['cycles'][0][key]!=reference['cycles'][0][key]]
        return dict(id=job['id'],area=job['area'],load=job['load'],seed=job['seed'],priority=job.get('priority'),
                    return_code=code,software_passed=bool(result and result['software_passed']),
                    mismatches=mismatches,passed=code==0 and bool(result and result['software_passed']) and not mismatches,
                    wall_seconds=time.perf_counter()-start,spec_file=job['spec_file'])
    print('Verification:',folder,'cases',len(jobs),flush=True)
    for selected,workers in [([j for j in jobs if j.get('profile')],1),([j for j in jobs if not j.get('profile')],3)]:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in as_completed([pool.submit(execute,j) for j in selected]):
                row=future.result()
                records.append(row)
                (folder/'progress.json').write_text(json.dumps(records,indent=2))
                print(len(records),'/',len(jobs),row['id'],row['passed'],row['mismatches'],flush=True)
    comparisons=[]
    for job in jobs:
        if not job.get('profile'):
            continue
        old=read(Path(job['profile_reference']).parent/'profile.json')
        new=read(Path(job['spec_file']).parent/'profile.json')
        def road_calls(path):
            return sum(value[1] for function,value in pstats.Stats(str(path)).stats.items()
                       if 'libsumo.vehicle_getRoadID' in function[2])
        comparisons.append(dict(area=job['area'],before_shell_wall_s=old['components']['shell_step']['wall_s'],
            after_shell_wall_s=new['components']['shell_step']['wall_s'],
            new_snapshot_wall_s=new['components'].get('clearance_snapshot',{}).get('wall_s'),
            before_instrumented_wall_s=old['wall_s'],after_instrumented_wall_s=new['wall_s'],
            before_native_road_calls=road_calls(Path(job['profile_reference']).parent/'profile.pstats'),
            after_native_road_calls=road_calls(Path(job['spec_file']).parent/'profile.pstats')))
    changed=[name for name,digest in hashes.items() if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    summary=dict(expected=len(jobs),completed=len(records),passed=all(r['passed'] for r in records) and not changed,
                 changed_inputs=changed,records=records,profiles=comparisons,
                 limit='Two instrumented serial profile samples are not a production latency guarantee; physical safety failures remain')
    (folder/'summary.json').write_text(json.dumps(summary,indent=2))
    print('Verification summary:',folder/'summary.json',flush=True)
    if not summary['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
