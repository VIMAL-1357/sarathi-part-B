"""Run a bounded, repeatable Part B stress/load/soak/fault campaign."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from run_final_part_b import write_json

ROOT = Path(__file__).resolve().parent
AREAS = ('old_airport_road','trinity','domlur','silk_board')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--supplemental', action='store_true', help='Third PPO checkpoint at severe loads plus random rule-choice storms')
    parser.add_argument('--resume', type=Path)
    args = parser.parse_args()
    folder = args.resume.resolve() if args.resume else ROOT / 'experiments/results/brutal_part_b' / uuid.uuid4().hex[:12]
    environment = dict(os.environ, OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
        PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),
        PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    if args.resume:
        plan = json.loads((folder / 'plan.json').read_text())
        for name, digest in plan['sha256'].items():
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Input changed: {name}')
    else:
        folder.mkdir(parents=True)
        (folder / 'models').mkdir()
        models = {}
        for seed in (11,22,33):
            source = ROOT / f'experiments/results/multi_area/training/s{seed}_train_silk_board_ppo_stage_e9001_d1.0.zip'
            target = folder / 'models' / f's{seed}.zip'
            shutil.copy2(source,target)
            models[seed] = str(target)
        jobs = []
        def add(area, load, seed, controller, category, cutoff=300, horizon=900, pattern='normal', model_override=None, **extra):
            name = f'{len(jobs):03d}_{category}_{area}'
            case = folder / name
            case.mkdir()
            routes = folder / 'routes' / f'{area}_d{load}_s{seed}_c{cutoff}_{pattern}.xml'
            job = dict(id=name, area=area, load=load, seed=seed, controller=controller, category=category,
                       cutoff=cutoff, horizon=horizon, pattern=pattern, routes=str(routes),
                       model=model_override or models[(11,22,33)[seed%3]], **extra)
            write_json(case / 'spec.json', job)
            job['spec_file'] = str(case / 'spec.json')
            jobs.append(job)
        if args.smoke:
            add('domlur',0,4001,'maxp','zero')
            for area in AREAS:
                add(area,1,4001,'ppo','smoke')
            add('corridor4',0,4001,'switch_storm','blocker',pattern='blocker')
            add('corridor4',1,4001,'ppo','ambulance',pattern='mixed',priority=True)
            add('old_airport_road',1,4001,'ppo','message',message_fault='storm',horizon=400)
            add('silk_board',.25,4001,'maxp','lifecycle',cutoff=120,horizon=180,cycles=3)
        elif args.supplemental:
            for area in AREAS:
                for load in (4,8):
                    add(area,load,4103,'ppo','third_model_overload')
                add(area,1,4801,'random','random_rule_storm')
        else:
            for area in AREAS:
                for load in (0,.25,1,2,4,8):
                    for seed in (4101,4102):
                        for controller in ('maxp','message_maxp','ppo'):
                            add(area,load,seed,controller,'load')
                add(area,1,4201,'ppo','burst',pattern='burst')
                add(area,2,4201,'ppo','soak',cutoff=1800,horizon=3600)
                add(area,.25,4301,'maxp','lifecycle',cutoff=120,horizon=180,cycles=30)
                for controller in ('hold_phase','switch_storm'):
                    add(area,1,4301,controller,'adversarial_controller')
            add('old_airport_road',2,4401,'maxp','message_fallback_control')
            for fault in ('drop','stale','duplicate','storm'):
                add('old_airport_road',2,4401,'message_maxp' if fault in ('drop','stale') else 'ppo',
                    'message',message_fault=fault)
            for pattern in ('opposing','convoy','mixed'):
                for load in (0,1,3):
                    for seed in (4501,4502):
                        for enabled in (False,True):
                            add('corridor4',load,seed,'ppo','ambulance',cutoff=300,horizon=1800,
                                pattern=pattern,priority=enabled)
            add('corridor4',0,4501,'switch_storm','blocker',pattern='blocker')
            for category in ('perf_sequential','perf_parallel'):
                for _ in range(4):
                    add('old_airport_road',1,4601,'maxp',category,horizon=600)
            corrupt = folder / 'models' / 'corrupt.zip'
            corrupt.write_bytes(b'not a model archive')
            add('corridor4',0,4701,'ppo','negative_checkpoint',model_override=str(corrupt),
                expected_errors=['ValueError','BadZipFile','UnpicklingError'])
            add('corridor4',0,4701,'ppo','negative_checkpoint',model_override=str(ROOT/'models/local_shared_verified.zip'),
                expected_errors=['ValueError'])
        plan = dict(smoke=args.smoke, supplemental=args.supplemental, jobs=jobs, expected_jobs=len(jobs), workers=3,
                    load_multipliers=[0,.25,1,2,4,8], scope='Bounded software/traffic stress coverage; not exhaustive or real-world safety certification')
        write_json(folder / 'plan.json', plan)
        for area in sorted({j['area'] for j in jobs}):
            process = subprocess.run([sys.executable, 'prepare_brutal_routes.py', str(folder / 'plan.json'), area],
                                     cwd=ROOT,env=environment,capture_output=True,encoding='utf-8',errors='replace')
            (folder / f'prepare_{area}.log').write_text(process.stdout+process.stderr,encoding='utf-8')
            if process.returncode:
                raise RuntimeError(f'Route preparation failed for {area}: {process.stderr[-1000:]}')
            print(process.stdout.strip(),flush=True)
        inputs = [ROOT / name for name in ('brutal_part_b_worker.py','prepare_brutal_routes.py',
                  'src/saarathi/env.py','src/saarathi/controllers.py','src/saarathi/local_env.py',
                  'src/saarathi/messages.py','src/saarathi/emergency.py','src/saarathi/demand.py')]
        inputs.append(ROOT / 'src/saarathi/recovery.py')
        for area in sorted({j['area'] for j in jobs}):
            inputs += [ROOT / 'scenarios' / area / name for name in ('corridor.net.xml','corridor.yaml','corridor.sumocfg','vtypes.add.xml')]
        inputs += list((folder / 'models').glob('*.zip')) + list((folder / 'routes').glob('*.xml'))
        plan['sha256'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
        write_json(folder / 'plan.json',plan)
    progress_path = folder / 'progress.json'
    records = {r['id']:r for r in json.loads(progress_path.read_text())} if progress_path.exists() else {}
    def execute(job):
        start = time.perf_counter()
        try:
            result = subprocess.run([sys._base_executable,'brutal_part_b_worker.py',job['spec_file']],cwd=ROOT,
                                    env=environment,capture_output=True,encoding='utf-8',errors='replace',timeout=600)
            code, log = result.returncode, result.stdout+result.stderr
        except subprocess.TimeoutExpired as error:
            decode = lambda value: value.decode('utf-8',errors='replace') if isinstance(value,bytes) else value or ''
            code,log = -1,decode(error.stdout)+decode(error.stderr)+'\nWorker exceeded 600-second wall-clock bound'
        case = Path(job['spec_file']).parent
        (case / 'run.log').write_text(log,encoding='utf-8')
        data = json.loads((case / 'result.json').read_text()) if (case / 'result.json').exists() else None
        return dict(id=job['id'],category=job['category'],area=job['area'],load=job['load'],
                    seed=job['seed'],controller=job['controller'],spec_file=job['spec_file'],
                    return_code=code,worker_finished=data is not None,software_passed=bool(data and data['software_passed']),
                    simulation_passed=bool(data and data['simulation_passed']),wall_seconds=time.perf_counter()-start)
    batches = [('main',[j for j in plan['jobs'] if not j['category'].startswith('perf_')],3),
               ('perf_sequential',[j for j in plan['jobs'] if j['category']=='perf_sequential'],1),
               ('perf_parallel',[j for j in plan['jobs'] if j['category']=='perf_parallel'],3)]
    timings = {}
    for name,jobs,workers in batches:
        pending = [j for j in jobs if not records.get(j['id'],{}).get('worker_finished')]
        begin = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in as_completed([pool.submit(execute,j) for j in pending]):
                row = future.result()
                records[row['id']] = row
                write_json(progress_path,list(records.values()))
                print(len(records),'/',len(plan['jobs']),row['id'],'software',row['software_passed'],flush=True)
        timings[name] = dict(new_jobs=len(pending),workers=workers,wall_seconds=time.perf_counter()-begin)
    changed = [name for name,digest in plan['sha256'].items() if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest]
    write_json(folder / 'execution.json',dict(batch_timings=timings,changed_inputs=changed))
    subprocess.run([sys.executable,'summarize_brutal_part_b.py',str(folder)],cwd=ROOT,check=True)
    print('Campaign:',folder,flush=True)
    if changed or any(not r['software_passed'] for r in records.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
