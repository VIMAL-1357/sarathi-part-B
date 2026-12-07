"""Paired saved local PPO + priority evaluation on immutable ambulance routes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
import traci
from stable_baselines3 import PPO
from saarathi.local_env import SharedLocalEnv
from saarathi.pcu import lane_queue_pcu
from saarathi.recovery import queue_recovery
from summarize_ambulance_routes import assess


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('routes', type=Path)
    parser.add_argument('--model', type=Path, default=ROOT / 'models/local_rule_context_v2_1024.zip')
    parser.add_argument('--seed', type=int, default=207)
    parser.add_argument('--seconds', type=int, default=1800)
    args = parser.parse_args()
    if args.seconds < 300:
        parser.error('seconds must be at least the 300-second demand cutoff')
    routes = args.routes.resolve()
    routes_hash = hashlib.sha256(routes.read_bytes()).hexdigest()
    folder = ROOT / 'experiments/results/ppo_ambulance' / uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    model = PPO.load(args.model)
    rows = []
    for enabled in (False, True):
        tripinfo = folder / ('on.xml' if enabled else 'off.xml')
        env = SharedLocalEnv(route_file=routes, hours=(8, 9), demand_cutoff_s=300,
                             drain_seconds=args.seconds - 300, ambulance_priority=enabled,
                             tripinfo_file=tripinfo)
        counts, collisions, queues, teleports = [0, 0], set(), [], [0]
        original = env.corridor._sim_step

        def monitored():
            original()
            for collision in traci.simulation.getCollisions():
                collisions.add((collision.collider, collision.victim, collision.lane.startswith(':')))
            teleports[0] += traci.simulation.getStartingTeleportNumber()
            queues.append(dict(time_s=env.corridor.t,
                               queue_pcu=sum(lane_queue_pcu(lane) for lanes in env.corridor.lanes.values() for lane in lanes)))

        env.corridor._sim_step = monitored
        try:
            if model.observation_space != env.observation_space or model.action_space != env.action_space:
                raise ValueError('Checkpoint spaces do not match the current local environment')
            obs, _ = env.reset(seed=args.seed)
            while env.corridor.t < args.seconds:
                action, _ = model.predict(obs, deterministic=True)
                counts[int(action)] += 1
                obs, _, terminated, truncated, _ = env.step(action)
                if not env.observation_space.contains(obs):
                    raise ValueError('Observation escaped the declared space')
                if terminated or truncated:
                    break
            metrics = dict(collisions=sum(not junction for _, _, junction in collisions),
                           junction_collisions=sum(junction for _, _, junction in collisions),
                           teleports=teleports[0], unfinished_vehicles=traci.simulation.getMinExpectedNumber(),
                           queue_series=queues, priority_requests=env.corridor.priority.requests,
                           simulation_seconds=env.corridor.t, choices=counts)
        finally:
            env.close()
        trips = ET.parse(tripinfo).getroot().findall('tripinfo')
        ambulance = next((dict(t.attrib) for t in trips if t.get('id') == 'ambulance_probe'), None)
        rows.append(dict(priority=enabled, metrics=metrics, ambulance=ambulance,
                         regular_loss={t.get('id'): float(t.get('timeLoss')) for t in trips if t.get('id') != 'ambulance_probe'},
                         regular_unfinished=sum(float(t.get('arrival')) < 0 for t in trips if t.get('id') != 'ambulance_probe')))
        if hashlib.sha256(routes.read_bytes()).hexdigest() != routes_hash:
            raise ValueError('Paired routes changed during evaluation')
        print('priority', enabled, {k:v for k,v in metrics.items() if k not in ('queue_series', 'priority_requests')}, flush=True)
    duration = lambda row: float(row['ambulance']['duration']) if row['ambulance'] and float(row['ambulance']['arrival']) >= 0 else None
    common = set(rows[0]['regular_loss']) & set(rows[1]['regular_loss'])
    arrival = float(rows[1]['ambulance']['arrival']) if rows[1]['ambulance'] else -1
    recovery = queue_recovery(rows[0]['metrics']['queue_series'], rows[1]['metrics']['queue_series'],
                              arrival, args.seconds, reference_drained=rows[0]['metrics']['unfinished_vehicles'] == 0,
                              treatment_drained=rows[1]['metrics']['unfinished_vehicles'] == 0)
    result = dict(controller='ppo', seed=args.seed, routes_sha256=routes_hash, source_routes=str(routes),
                  model=str(args.model.resolve()), model_sha256=hashlib.sha256(args.model.read_bytes()).hexdigest(),
                  code_sha256={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                               for name in ('src/saarathi/env.py', 'src/saarathi/emergency.py', 'src/saarathi/controllers.py')},
                  ambulance_time_off_s=duration(rows[0]), ambulance_time_on_s=duration(rows[1]),
                  regular_common_trips=len(common),
                  extra_time_loss_s=sum(rows[1]['regular_loss'][v] - rows[0]['regular_loss'][v] for v in common),
                  recovery_s=recovery, recovery_censored=recovery is None,
                  limitation='Single saved PPO checkpoint on a synthetic route; no training benefit or general safety claim', runs=rows)
    result.update(assess(result))
    (folder / 'results.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k:v for k,v in result.items() if k != 'runs'}), flush=True)
    print('Report:', folder / 'results.json')


if __name__ == '__main__':
    main()
