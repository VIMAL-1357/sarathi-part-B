"""Resumable common-protocol Part B stress evaluation, with frozen checkpoints.

No experimental geometry or driver manipulation is used. Physical failures are
retained as outcomes; subprocess or accounting failures are operational errors.
"""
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

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2))
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--workers', type=int, default=3, choices=(1, 2, 3))
    args = parser.parse_args()
    base = ROOT / 'experiments/results/final_part_b'
    folder = args.resume.resolve() if args.resume else base / uuid.uuid4().hex[:12]
    if not folder.is_relative_to(base.resolve()):
        parser.error('Resume path must be inside experiments/results/final_part_b')
    environment = dict(os.environ, OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    if args.resume:
        manifest = json.loads((folder / 'plan.json').read_text())
        for path, expected in manifest['input_sha256'].items():
            if sha(ROOT / path) != expected:
                raise ValueError(f'Input changed; resume rejected: {path}')
    else:
        folder.mkdir(parents=True)
        (folder / 'models').mkdir()
        models = {}
        for seed in (11, 22, 33):
            original = ROOT / f'experiments/results/multi_area/training/s{seed}_train_silk_board_ppo_stage_e9001_d1.0.zip'
            snapshot = folder / 'models' / f's{seed}.zip'
            shutil.copy2(original, snapshot)
            models[seed] = snapshot
        os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios/domlur/corridor.yaml')
        os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', '')
        sys.path.insert(0, str(ROOT / 'src'))
        from saarathi import demand
        jobs, routes = [], []
        for traffic_seed in range(10001, 10011):
            for load in (0.6, 1.0):
                case = folder / f'e{traffic_seed}_d{load}'
                case.mkdir()
                route = demand.generate(hours=(8, 9), seed=traffic_seed, scale=load,
                                        cutoff_s=700, out=case / 'shared.rou.xml')
                routes.append(route)
                for controller, training_seed in [('maxp', None), ('message_maxp', None), *[('ppo', s) for s in models]]:
                    name = controller + (f'_s{training_seed}' if training_seed else '')
                    jobs.append(dict(id=f'e{traffic_seed}_d{load}_{name}', traffic_seed=traffic_seed,
                                     demand=load, controller=controller, training_seed=training_seed,
                                     model=str(models[training_seed]) if training_seed else None,
                                     routes=str(route), report=str(case / f'{name}.json')))
                print('Prepared routes:', traffic_seed, load, flush=True)
        paths = [ROOT / name for name in ('multi_area_pipeline.py', 'src/saarathi/env.py',
                 'src/saarathi/local_env.py', 'src/saarathi/controllers.py', 'src/saarathi/messages.py',
                 'src/saarathi/demand.py', 'src/saarathi/pcu.py', 'scenarios/domlur/corridor.net.xml',
                 'scenarios/domlur/corridor.yaml', 'scenarios/domlur/corridor.sumocfg', 'scenarios/domlur/vtypes.add.xml')]
        manifest = dict(protocol='common warm-up 60s; demand cutoff 700s; drain up to 600s',
                        area='domlur', engine='libsumo', traffic_seeds=list(range(10001,10011)),
                        loads=[.6,1.], training_seeds=[11,22,33], expected_jobs=len(jobs), jobs=jobs,
                        input_sha256={str(p.relative_to(ROOT)):sha(p) for p in [*paths, *models.values(), *routes]},
                        scope='Frozen policies untrained on Domlur; area previously inspected diagnostically. This is not a new pristine unseen-area experiment.',
                        stress_policy='Retain collisions, teleports, pending and unfinished trips; no all-trip delay claim from censored outcomes')
        write_json(folder / 'plan.json', manifest)
    progress_path = folder / 'progress.json'
    previous = json.loads(progress_path.read_text()) if progress_path.exists() else []
    records = {r['id']:r for r in previous}

    def execute(job):
        start = time.perf_counter()
        report = Path(job['report'])
        old = records.get(job['id'])
        prior = list(old.get('prior_attempts', [])) if old else []
        if old:
            archive = report.parent / 'attempts' / (job['id'] + '_' + uuid.uuid4().hex[:8])
            archive.mkdir(parents=True)
            for path in (report, report.with_suffix('.log'), report.with_name(report.stem + '_tripinfo.xml')):
                if path.exists():
                    shutil.copy2(path, archive / path.name)
            prior.append(dict(status=old['status'], return_code=old.get('return_code'),
                              error=old.get('error'), archived_files=str(archive)))
        command = [sys.executable, 'multi_area_pipeline.py', '--mode', 'eval', '--area', 'domlur',
                   '--engine', 'libsumo', '--controller', job['controller'], '--seed', str(job['training_seed'] or 0),
                   '--eval-seed', str(job['traffic_seed']), '--demand', str(job['demand']),
                   '--cutoff', '700', '--drain', '600', '--routes', job['routes'], '--report', job['report']]
        if job['model']:
            command += ['--input', job['model']]
        process = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True,
                                 encoding='utf-8', errors='replace')
        report.with_suffix('.log').write_text(process.stdout + process.stderr, encoding='utf-8')
        row = dict(**job, status='failed', return_code=process.returncode, wall_seconds=time.perf_counter()-start,
                   prior_attempts=prior)
        if process.returncode == 0:
            result = json.loads(report.read_text())
            row['result'] = result
            row['status'] = ('complete' if result['scheduled_count_consistent']
                             and result['routes_sha256'] == sha(Path(job['routes'])) else 'accounting_failed')
        return row

    pending = [j for j in manifest['jobs'] if records.get(j['id'], {}).get('status') != 'complete']
    print('Run folder:', folder, 'pending jobs:', len(pending), flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(execute, job):job for job in pending}
        for future in as_completed(futures):
            job = futures[future]
            try:
                row = future.result()
            except Exception as error:
                row = dict(**job, status='failed', error=str(error))
            records[job['id']] = row
            write_json(progress_path, list(records.values()))
            print('Progress:', len(records), '/', manifest['expected_jobs'], job['id'], row['status'], flush=True)
    changed = [name for name, expected in manifest['input_sha256'].items() if sha(ROOT / name) != expected]
    if changed:
        raise ValueError(f'Inputs changed during evaluation: {changed}')
    subprocess.run([sys.executable, 'summarize_final_part_b.py', str(folder)], cwd=ROOT, check=True)
    if any(r['status'] != 'complete' for r in records.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
