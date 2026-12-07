"""Three decision-focused seeds and matched evaluation using the accepted default."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/decision_pilot'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    previous=read(ROOT/'experiments/results/stable_plan_pilot/5c2d2ca9b28e/plan.json')
    train=[]
    for original in previous['training']:
        case=folder/f'train_s{original["seed"]}'
        case.mkdir()
        job=dict(original,steps=256,output_model=str(case/'focused.zip'),spec_file=str(case/'spec.json'))
        (case/'spec.json').write_text(json.dumps(job,indent=2))
        train.append(job)
    cohorts=[j for j in previous['jobs'] if j['model_label']=='maxp']
    jobs=[]
    for cohort in cohorts:
        for training in train:
            case=folder/f'{len(jobs):03d}_focused{training["seed"]}_s{cohort["seed"]}_d{cohort["load"]}'
            case.mkdir()
            job=dict(cohort,id=case.name,controller='ppo',model=training['output_model'],
                     model_label=f'focused_s{training["seed"]}',spec_file=str(case/'spec.json'))
            (case/'spec.json').write_text(json.dumps(job,indent=2))
            jobs.append(job)
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'train_decision_pilot.py',ROOT/'brutal_part_b_worker.py']
    inputs += [ROOT/'scenarios/old_airport_road'/name for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    inputs += [Path(t[k]) for t in train for k in ('input_model','routes')]+[Path(j['routes']) for j in jobs]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in set(inputs)}
    (folder/'plan.json').write_text(json.dumps(dict(training=train,jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def run(job,stage):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                process=subprocess.run([sys._base_executable,'train_decision_pilot.py' if stage=='train' else 'brutal_part_b_worker.py',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=900 if stage=='train' else 600)
                code=process.returncode
            except subprocess.TimeoutExpired:
                code=-1
        output=case/('report.json' if stage=='train' else 'result.json')
        result=read(output) if output.exists() else {}
        return dict(stage=stage,spec_file=job['spec_file'],return_code=code,
                    passed=code==0 and bool(result.get('passed' if stage=='train' else 'software_passed')))
    rows=[]
    print('Decision-focused pilot:',folder,flush=True)
    for stage,items in [('train',train),('evaluate',jobs)]:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for future in as_completed([pool.submit(run,item,stage) for item in items]):
                row=future.result()
                rows.append(row)
                (folder/'progress.json').write_text(json.dumps(rows,indent=2))
                print(len(rows),row,flush=True)
        if any(not r['passed'] for r in rows):
            break
    changed=[p for p,h in hashes.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=changed),indent=2))
    print('Completed:',folder,flush=True)
    if changed or any(not r['passed'] for r in rows):
        raise SystemExit(1)


if __name__=='__main__':
    main()
