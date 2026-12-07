"""Target collision, CPU, capacity and drain findings without changing frozen core."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from run_final_part_b import write_json

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'experiments/results/brutal_part_b/7d5ab1606c26'


def main():
    folder=ROOT/'experiments/results/targeted_part_b'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    source=json.loads((SOURCE/'plan.json').read_text())
    summaries=json.loads((SOURCE/'summary.json').read_text())
    jobs=[]
    def add(original,category,**changes):
        job=dict(original)
        job.pop('spec_file',None)
        job.update(changes)
        job.update(id=f'{len(jobs):03d}_{category}_{job["area"]}',category=category,
                   source_case=original['id'],source_spec=original.get('spec_file'))
        case=folder/job['id']
        case.mkdir()
        write_json(case/'spec.json',job)
        jobs.append(dict(job,spec_file=str(case/'spec.json')))
    # Reproduce every nominal PPO collision case, not only the worst seed.
    for job in source['jobs']:
        result_path=Path(job['spec_file']).parent/'result.json'
        result=json.loads(result_path.read_text()) if result_path.exists() else None
        if job['category']=='load' and job['controller']=='ppo' and job['load']==1 and result:
            if result['cycles'][0]['collisions']:
                add(job,'collision_trace',trace=True)
            if not result['cycles'][0]['fully_drained']:
                add(job,'extended_drain',horizon=1800)
    for area in ('trinity','domlur'):
        for load in (1,8):
            job=next(j for j in source['jobs'] if j['category']=='load' and j['area']==area
                     and j['load']==load and j['seed']==4101 and j['controller']=='ppo')
            add(job,'profile',profile=True)
    for area in ('old_airport_road','trinity','domlur','silk_board'):
        for seed in (4101,4102):
            template=next(j for j in source['jobs'] if j['category']=='load' and j['area']==area
                          and j['seed']==seed and j['controller']=='ppo')
            for load in (1.5,3,6):
                routes=folder/'routes'/f'{area}_s{seed}_d{load}.xml'
                add(template,'capacity',load=load,routes=str(routes))
    censored={(r['pattern'],r['load'],r['seed']) for r in summaries['ambulance_pairs'] if r['ordinary_cost_censored']}
    for job in source['jobs']:
        if job['category']=='ambulance' and (job['pattern'],job['load'],job['seed']) in censored:
            add(job,'ambulance_drain',horizon=3600)
    plan=dict(jobs=jobs,expected_jobs=len(jobs),source=str(SOURCE),
              note='Original demands/checkpoints retained except explicitly new capacity multipliers; longer finite drains may still censor')
    write_json(folder/'plan.json',plan)
    environment=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
                     PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    capacity=dict(jobs=[j for j in jobs if j['category']=='capacity'])
    write_json(folder/'capacity_plan.json',capacity)
    print('Campaign:',folder,'jobs:',len(jobs),flush=True)
    for area in ('old_airport_road','trinity','domlur','silk_board'):
        with (folder/f'prepare_{area}.log').open('w') as log:
            subprocess.run([sys.executable,'prepare_brutal_routes.py',str(folder/'capacity_plan.json'),area],
                           cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    inputs=[ROOT/'targeted_part_b_worker.py',ROOT/'brutal_part_b_worker.py']+list((ROOT/'src/saarathi').glob('*.py'))
    inputs += [Path(j[k]) for j in jobs for k in ('routes','model')]
    inputs += [ROOT/'scenarios'/area/name for area in {j['area'] for j in jobs}
               for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml','corridor.sumocfg')]
    plan['sha256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    write_json(folder/'plan.json',plan)
    records=[]
    def run(job):
        start=time.perf_counter()
        case=Path(job['spec_file']).parent
        # A file avoids PIPE buffer effects and preserves output on timeout.
        with (case/'run.log').open('w') as log:
            try:
                result=subprocess.run([sys._base_executable,'targeted_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=result.returncode
            except subprocess.TimeoutExpired:
                code=-1
        artifact=json.loads((case/'result.json').read_text()) if (case/'result.json').exists() else {}
        return dict(id=job['id'],category=job['category'],return_code=code,wall_seconds=time.perf_counter()-start,
                    software_passed=bool(artifact.get('software_passed')),attempt_passed=code==0 and bool(artifact.get('software_passed')),
                    spec_file=job['spec_file'])
    # Profile in isolation from this campaign's other workers; remaining cases use three workers.
    for selected,workers in [([j for j in jobs if j['category']=='profile'],1),
                             ([j for j in jobs if j['category']!='profile'],3)]:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in as_completed([pool.submit(run,j) for j in selected]):
                row=future.result()
                records.append(row)
                write_json(folder/'progress.json',records)
                print(len(records),'/',len(jobs),row['id'],'pass',row['attempt_passed'],flush=True)
    changed=[name for name,digest in plan['sha256'].items() if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    write_json(folder/'execution.json',dict(changed_inputs=changed))
    subprocess.run([sys.executable,'summarize_targeted_part_b.py',str(folder)],cwd=ROOT,check=True)
    if changed or any(not r['attempt_passed'] for r in records):
        raise SystemExit(1)


if __name__=='__main__':
    main()
