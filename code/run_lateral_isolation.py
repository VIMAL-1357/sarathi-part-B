"""One-factor pair treatments, two exact boundaries, and API shams."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from lateral_treatments import TREATMENTS

ROOT=Path(__file__).resolve().parent
REFERENCE=ROOT/'experiments/results/full_state_replay/11021bc2bdc1'


def main():
    folder=ROOT/'experiments/results/lateral_isolation'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    jobs=[]
    for area,times in [('old_airport_road',(308,312)),('trinity',(202,206))]:
        for time in times:
            original=json.loads((REFERENCE/area/f'{time}_continuation_control/spec.json').read_text())
            for treatment in TREATMENTS:
                case=folder/f'{len(jobs):03d}_{area}_{time}_{treatment}'
                case.mkdir()
                spec=dict(original,treatment=treatment,variant='control' if treatment=='control' else 'lateral_experiment')
                path=case/'spec.json'
                path.write_text(json.dumps(spec,indent=2))
                jobs.append(dict(spec_file=str(path),area=area,time=time,treatment=treatment))
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[ROOT/'lateral_treatments.py',ROOT/'full_state_replay_worker.py']
    inputs += [ROOT/'scenarios'/area/name for area in ('old_airport_road','trinity')
               for name in ('corridor.net.xml','corridor.yaml','vtypes.add.xml')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (folder/'plan.json').write_text(json.dumps(dict(jobs=jobs,sha256=hashes),indent=2))
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    def execute(job):
        case=Path(job['spec_file']).parent
        with (case/'run.log').open('w') as log:
            try:
                p=subprocess.run([sys._base_executable,'full_state_replay_worker.py','continue',job['spec_file']],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=180)
                code=p.returncode
            except subprocess.TimeoutExpired:
                code=-1
        report=json.loads((case/'replay.json').read_text()) if (case/'replay.json').exists() else None
        return dict(job,return_code=code,initial_matches=bool(report and report['initial_state_matches']),
            trajectory_matches=report.get('trajectory_matches') if report else None,
            target_collision_ticks=len(report['target_collisions']) if report else None,
            collision_pairs=len({(c['collider'],c['victim']) for c in report['collisions']}) if report else None)
    records=[]
    print('Isolation:',folder,'jobs:',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(execute,j) for j in jobs]):
            row=future.result()
            records.append(row)
            (folder/'progress.json').write_text(json.dumps(records,indent=2))
            print(len(records),'/',len(jobs),row['area'],row['time'],row['treatment'],row['return_code'],row['target_collision_ticks'],flush=True)
    changed=[name for name,digest in hashes.items() if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    (folder/'execution.json').write_text(json.dumps(dict(changed_inputs=changed),indent=2))
    print('Finished:',folder,flush=True)


if __name__=='__main__':
    main()
