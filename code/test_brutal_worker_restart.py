"""Terminate only an owned in-process SUMO worker, then verify a clean deterministic restart."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from summarize_brutal_part_b import signature

ROOT = Path(__file__).resolve().parent


def main():
    campaign = Path(sys.argv[1]).resolve()
    plan = json.loads((campaign/'plan.json').read_text())
    source = next(j for j in plan['jobs'] if j['category']=='lifecycle' and j['area']=='silk_board')
    folder = campaign/'restart_check'
    if folder.exists():
        raise FileExistsError('Preserve the existing restart evidence')
    folder.mkdir()
    spec = json.loads(Path(source['spec_file']).read_text())
    spec['id'] = 'owned_worker_restart'
    (folder/'spec.json').write_text(json.dumps(spec,indent=2))
    # Use the actual interpreter directly: Windows venv launchers may spawn a
    # redirector child, which would make terminating just its PID insufficient.
    interpreter = sys._base_executable
    env = dict(os.environ, PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),
               PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''),
               OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    command = [interpreter,str(ROOT/'brutal_part_b_worker.py'),str(folder/'spec.json')]
    with (folder/'interrupted.log').open('w') as log:
        worker = subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        deadline = time.monotonic()+60
        while worker.poll() is None and not (folder/'trips_1.xml').exists() and time.monotonic()<deadline:
            time.sleep(.01)
        exercised = worker.poll() is None and (folder/'trips_1.xml').exists()
        if worker.poll() is None:
            worker.terminate()  # only this Popen-owned interpreter, no external SUMO server
        returncode = worker.wait(timeout=10)
    if not exercised:
        raise RuntimeError('Could not exercise interruption after simulator startup')
    restart = subprocess.run(command,cwd=ROOT,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=600)
    (folder/'restart.log').write_text(restart.stdout+restart.stderr,encoding='utf-8')
    restarted = json.loads((folder/'result.json').read_text())
    baseline = json.loads((Path(source['spec_file']).parent/'result.json').read_text())
    matched = [signature(c) for c in baseline['cycles']]==[signature(c) for c in restarted['cycles']]
    report = dict(interruption_after_start_exercised=exercised, interrupted_return_code=returncode,
                  at_least_one_cycle_finished_before_interruption=exercised,
                  restart_return_code=restart.returncode,restart_software_passed=restarted['software_passed'],
                  recovered_cycles=len(restarted['cycles']), outcomes_match_clean_run=matched,
                  scope='Clean restart from immutable inputs, not continuation of an interrupted simulation state')
    (folder/'restart_report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if restart.returncode or not restarted['software_passed'] or not matched:
        raise SystemExit(1)


if __name__=='__main__':
    main()
