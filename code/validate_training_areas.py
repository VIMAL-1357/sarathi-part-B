"""Four-area preflight; one subprocess per scenario avoids config leakage."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def worker(area, live):
    manifest = ROOT / 'scenarios' / area / 'corridor.yaml'
    os.environ['SAARATHI_SCENARIO'] = str(manifest)
    os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', '')
    sys.path.insert(0, str(ROOT / 'src'))
    from saarathi.scenario import load_scenario
    scenario = load_scenario(manifest)
    net = ET.parse(manifest.parent / 'corridor.net.xml').getroot()
    programs = {logic.get('id'): logic for logic in net.findall('tlLogic')}
    missing = set(scenario.junction_ids) - set(programs)
    if missing:
        raise ValueError(f'Missing signal programs: {sorted(missing)}')
    from saarathi.local_env import SharedLocalEnv
    env = SharedLocalEnv(hours=(8, 9), demand_scale=0.6)
    result = dict(area=area, status='ok', signals=len(scenario.junction_ids),
                  observation_shape=env.observation_space.shape,
                  communication_links=len(scenario.corridor_links),
                  communication_paths=len(scenario.network.get('communication_paths', [])),
                  runtime_checked=live)
    try:
        if live:
            obs, _ = env.reset(seed=101)
            assert env.observation_space.contains(obs)
            for action in (0, 1):
                for _ in range(len(env.corridor.tls_ids)):
                    obs, _, terminated, truncated, _ = env.step(action)
                    assert env.observation_space.contains(obs)
                    if terminated or truncated:
                        raise ValueError('Episode ended before both rule choices were checked')
            result['checked_actions'] = [0, 1]
            result['checked_junctions_per_action'] = len(env.corridor.tls_ids)
            result['simulated_seconds'] = env.corridor.t
    finally:
        env.close()
    print('AREA_RESULT', json.dumps(result))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--area')
    ap.add_argument('--live', action='store_true')
    args = ap.parse_args()
    if args.area:
        worker(args.area, args.live)
        return
    out = ROOT / 'experiments/results/area_validation'
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for area in ('old_airport_road', 'silk_board', 'trinity', 'domlur'):
        command = [sys.executable, __file__, '--area', area]
        if args.live:
            command.append('--live')
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (out / f'{area}.log').write_text(process.stdout + process.stderr)
        lines = [line for line in process.stdout.splitlines() if line.startswith('AREA_RESULT ')]
        row = (json.loads(lines[-1][len('AREA_RESULT '):]) if process.returncode == 0 and lines
               else dict(area=area, status='failed', error=process.stderr[-2000:]))
        rows.append(row)
        (out / 'results.json').write_text(json.dumps(rows, indent=2))
        print(json.dumps(row), flush=True)
    if any(row['status'] != 'ok' for row in rows):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
