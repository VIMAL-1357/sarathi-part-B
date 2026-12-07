"""ABBA comparison of per-shell reads versus one shared physical-tick snapshot."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parent


def worker(path):
    spec=json.loads(path.read_text())
    os.environ['LIBSUMO_AS_TRACI']='quiet'
    os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios'/spec['area']/'corridor.yaml')
    sys.path.insert(0,str(ROOT/'src'))
    from saarathi.env import SaarathiHubEnv
    if spec['scan_mode']=='per_shell':
        # Same optimized shell code, only snapshot sharing disabled. No cache
        # survives a tick in either mode. This isolates the scan strategy.
        SaarathiHubEnv._clearance_vehicle_roads=lambda self:None
    sys.argv=[sys.argv[0],str(path)]
    from brutal_part_b_worker import main
    main()


def main():
    folder=ROOT/'experiments/results/clearance_abba'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    template=next(j for j in json.loads((ROOT/'experiments/results/brutal_part_b/7d5ab1606c26/plan.json').read_text())['jobs']
                  if j['category']=='load' and j['area']=='trinity' and j['controller']=='ppo' and j['load']==8 and j['seed']==4101)
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    results=[]
    for i,mode in enumerate(('per_shell','shared','shared','per_shell')):
        case=folder/f'{i}_{mode}'
        case.mkdir()
        spec=dict(template,id=case.name,horizon=600,scan_mode=mode)
        path=case/'spec.json'
        path.write_text(json.dumps(spec,indent=2))
        with (case/'run.log').open('w') as log:
            proc=subprocess.run([sys._base_executable,__file__,'--worker',str(path)],cwd=ROOT,env=env,
                                stdout=log,stderr=subprocess.STDOUT,timeout=600)
        result=json.loads((case/'result.json').read_text())
        results.append(result)
        print(mode,proc.returncode,result['wall_seconds'],result['cpu_seconds'],flush=True)
        if proc.returncode or not result['software_passed']:
            raise RuntimeError('Benchmark worker failed; preserve incomplete evidence')
    keys=('scheduled','completed','running','pending','collisions','teleports','completed_delay_s',
          'clearance_extension_s','green_changes','queues','regular_loss','emergency_trips')
    match=all(all(r['cycles'][0][k]==results[0]['cycles'][0][k] for k in keys) for r in results)
    timings={mode:dict(wall_s=[r['wall_seconds'] for r in results if r['spec']['scan_mode']==mode],
                       cpu_s=[r['cpu_seconds'] for r in results if r['spec']['scan_mode']==mode]) for mode in ('per_shell','shared')}
    report=dict(order=['per_shell','shared','shared','per_shell'],outcomes_match=match,timings=timings,
        median_wall_speedup=statistics.median(timings['per_shell']['wall_s'])/statistics.median(timings['shared']['wall_s']),
        median_cpu_speedup=statistics.median(timings['per_shell']['cpu_s'])/statistics.median(timings['shared']['cpu_s']),
        limit='Four same-host, instrumented 600-second episodes; direct-read control uses the same tuple-prefix shell implementation. Not a production SLA.')
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    print('ABBA:',folder/'summary.json',flush=True)
    if not match:
        raise SystemExit(1)


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        worker(Path(sys.argv[2]).resolve())
    else:
        main()
