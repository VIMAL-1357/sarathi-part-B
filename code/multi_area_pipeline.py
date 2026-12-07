"""Reproducible sequential multi-area PPO training with a held-out area.

Separate subprocesses isolate scenario-global configuration. A smoke run tests
the pipeline only; sequential transfer can forget earlier areas and is not a
claim of balanced multi-area training or improved control.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import hashlib
from collections import deque
import uuid
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
TRAIN = ('old_airport_road', 'trinity', 'silk_board')
TEST = 'domlur'


def worker(args):
    if args.engine == 'libsumo':
        os.environ['LIBSUMO_AS_TRACI'] = 'quiet'
    else:
        os.environ.pop('LIBSUMO_AS_TRACI', None)
    os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios' / args.area / 'corridor.yaml')
    os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', '')
    sys.path.insert(0, str(ROOT / 'src'))
    from stable_baselines3 import PPO
    import traci
    if args.engine == 'libsumo' and not traci.isLibsumo():
        raise RuntimeError('Requested libsumo backend was not loaded')
    from saarathi.local_env import SharedLocalEnv, FocusLocalTrainingEnv
    from saarathi.config import SCENARIO
    # Earlier launcher names contain decimal demand suffixes. SB3 treats an
    # existing suffix as a complete filename rather than appending .zip.
    if args.input and not args.input.exists() and args.input.suffix == '.zip':
        legacy = args.input.with_suffix('')
        if legacy.exists():
            args.input = legacy
    if args.mode == 'train' and args.area == TEST:
        raise ValueError('Held-out area cannot be used for training')
    env = (FocusLocalTrainingEnv(hours=(8, 9), episode_seconds=380, seed_base=args.seed * 1000)
           if args.mode == 'train' else SharedLocalEnv(hours=(8, 9), demand_scale=args.demand,
                demand_cutoff_s=args.cutoff, drain_seconds=args.drain, route_file=args.routes,
                classic_lanes=args.classic_lanes,
                tripinfo_file=args.report.with_name(args.report.stem + '_tripinfo.xml')))
    try:
        if args.mode == 'train':
            from saarathi.config import DECISION_INTERVAL_S
            minimum_steps = len(SCENARIO.junction_ids) * int((380 - 60) / DECISION_INTERVAL_S)
            if not args.smoke and args.steps < minimum_steps:
                raise ValueError(f'Need at least {minimum_steps} steps to visit every junction in {args.area}')
            model = (PPO.load(args.input, env=env) if args.input else PPO('MlpPolicy', env,
                n_steps=32 if args.smoke else 512, batch_size=16 if args.smoke else 128,
                ent_coef=0.01, seed=args.seed, device='cpu'))
            from stable_baselines3.common.callbacks import BaseCallback
            class ProgressCallback(BaseCallback):
                def _on_step(self):
                    if self.n_calls == 1 or self.n_calls % 64 == 0:
                        args.report.with_name(args.report.stem + '_live.json').write_text(json.dumps(
                            dict(area=args.area, seed=args.seed, steps_in_stage=self.n_calls,
                                 model_timesteps=self.num_timesteps, visits=env.visits,
                                 simulation_time_s=env.corridor.t), indent=2))
                    return True
            model.learn(total_timesteps=args.steps, reset_num_timesteps=False, callback=ProgressCallback())
            if not args.smoke and set(env.visits) != set(SCENARIO.junction_ids):
                raise RuntimeError('Training did not visit every configured junction')
            model.save(Path(str(args.output) + '.zip'))
            result = dict(area=args.area, mode='train', seed=args.seed, steps=args.steps,
                          visits=env.visits, checkpoint=str(args.output))
        else:
            import traci
            model = PPO.load(args.input) if args.controller == 'ppo' else None
            stats = dict(completed=0, loss=0., teleports=0, emergency_stops=0, loaded=0)
            losses, collisions = {}, set()
            collision_details = []
            history = deque(maxlen=12)
            trace_roads = set()
            def vehicle_snapshot(v):
                return dict(road=traci.vehicle.getRoadID(v), lane=traci.vehicle.getLaneID(v),
                    position=traci.vehicle.getLanePosition(v), lateral=traci.vehicle.getLateralLanePosition(v),
                    speed=traci.vehicle.getSpeed(v), type=traci.vehicle.getTypeID(v),
                    route=traci.vehicle.getRoute(v), xy=traci.vehicle.getPosition(v),
                    angle=traci.vehicle.getAngle(v), length=traci.vehicle.getLength(v),
                    width=traci.vehicle.getWidth(v), speed_factor=traci.vehicle.getSpeedFactor(v))
            if args.trace_node:
                import sumolib
                trace_net = sumolib.net.readNet(str(SCENARIO.path.parent / 'corridor.net.xml'))
                trace_roads = {e.getID() for name in args.trace_node
                               for node in (trace_net.getNode(name),)
                               for e in node.getIncoming() + node.getOutgoing()}
            original = env.corridor._sim_step
            original_start = env.corridor._start_sumo
            def monitored_start(seed):
                original_start(seed)
                stats['loaded'] += traci.simulation.getLoadedNumber()
            env.corridor._start_sumo = monitored_start
            local_wait = None
            if args.local_wait_node:
                from junction_wait_diagnostic import JunctionWaitDiagnostic
                local_wait = JunctionWaitDiagnostic(SCENARIO.path.parent / 'corridor.net.xml', args.local_wait_node)
            def monitored():
                original()
                stats['loaded'] += traci.simulation.getLoadedNumber()
                if local_wait:
                    local_wait.step()
                stats['teleports'] += traci.simulation.getStartingTeleportNumber()
                stats['emergency_stops'] += traci.simulation.getEmergencyStoppingVehiclesNumber()
                if args.trace_node:
                    snapshots = {}
                    for v in traci.vehicle.getIDList():
                        road = traci.vehicle.getRoadID(v)
                        if road in trace_roads or any(road.startswith(':' + node + '_') for node in args.trace_node):
                            snapshots[v] = vehicle_snapshot(v)
                    history.append((env.corridor.t, snapshots))
                stats['completed'] += traci.simulation.getArrivedNumber()
                for v in traci.simulation.getArrivedIDList():
                    stats['loss'] += losses.pop(v, 0.)
                for v in traci.vehicle.getIDList():
                    losses[v] = traci.vehicle.getTimeLoss(v)
                for c in traci.simulation.getCollisions():
                    if (c.collider, c.victim, c.lane) not in collisions:
                        live = set(traci.vehicle.getIDList())
                        collision_poses = {v:vehicle_snapshot(v) for v in (c.collider, c.victim) if v in live}
                        if history and history[-1][0] == env.corridor.t:
                            history[-1][1].update(collision_poses)
                        collision_details.append(dict(time=env.corridor.t, collider=c.collider,
                            victim=c.victim, lane=c.lane,
                            collision_poses=collision_poses,
                            history=[dict(time=t, vehicles={v:s.get(v) for v in (c.collider,c.victim)}) for t,s in history],
                            signals={tls: traci.trafficlight.getRedYellowGreenState(tls)
                                     for tls in env.corridor.tls_ids}))
                    collisions.add((c.collider, c.victim, c.lane))
                if int(env.corridor.t) % 60 == 0:
                    args.report.with_name(args.report.stem + '_live.json').write_text(json.dumps(
                        dict(area=args.area, eval_seed=args.eval_seed, simulation_time_s=env.corridor.t,
                             completed=stats['completed'], running=traci.vehicle.getIDCount(),
                             collision_events=len(collisions), teleports=stats['teleports']), indent=2))
            env.corridor._sim_step = monitored
            obs, _ = env.reset(seed=args.eval_seed)
            routes_hash = hashlib.sha256((args.routes or SCENARIO.path.parent / 'routes.rou.xml').read_bytes()).hexdigest()
            actions, total = [0, 0], 0.
            while env.corridor.t < (100 if args.smoke else env.corridor.sim_seconds if args.cutoff else 700):
                action = (model.predict(obs, deterministic=True)[0] if model is not None
                          else 0 if args.controller == 'maxp' else 1)
                actions[int(action)] += 1
                obs, reward, done, truncated, _ = env.step(action)
                total += reward
                if done or truncated:
                    break
            result = dict(area=args.area, mode=('diagnostic_driving_model_check' if args.classic_lanes or args.local_wait_node else
                          'held_out_runtime_check' if args.area == TEST else 'forgetting_runtime_check'), seed=args.seed,
                          seconds=env.corridor.t, choices=actions, reward=total,
                          controller=args.controller, eval_seed=args.eval_seed, demand=args.demand,
                          classic_lanes=args.classic_lanes,
                          engine=args.engine, simulator_version=traci.getVersion(),
                          local_wait_node=args.local_wait_node,
                          local_wait_diagnostic=local_wait.summary() if local_wait else None,
                          trace_nodes=args.trace_node or [],
                          routes_sha256=routes_hash, completed=stats['completed'],
                          completed_delay_s=stats['loss']/max(1, stats['completed']),
                          running=traci.vehicle.getIDCount(),
                          insertion_backlog=len(traci.simulation.getPendingVehicles()),
                          collision_events=len(collisions),
                          teleports=stats['teleports'], emergency_stops=stats['emergency_stops'],
                          residual_vehicles=[dict(id=v, road=traci.vehicle.getRoadID(v),
                              speed=traci.vehicle.getSpeed(v), waiting_s=traci.vehicle.getWaitingTime(v))
                              for v in traci.vehicle.getIDList()],
                          shell_clearance={tls:dict(extended_s=s.clearance_extension_s,
                              stage=s._stage, clearing=sorted(s.clearing_vehicles))
                              for tls,s in env.corridor.shells.items()},
                          collision_details=collision_details, demand_cutoff_s=args.cutoff,
                          drain_seconds=args.drain, fully_drained=traci.simulation.getMinExpectedNumber()==0,
                          limitation='Completed delay is conditional on arrival; unfinished and never-inserted trips remain censored')
            env.close()
            trips = ET.parse(args.report.with_name(args.report.stem + '_tripinfo.xml')).getroot().findall('tripinfo')
            finished = [trip for trip in trips if float(trip.get('arrival')) >= 0]
            result['arrival_events'] = stats['completed']
            result['completed'] = len(finished)
            result['completed_delay_s'] = sum(float(t.get('timeLoss')) for t in finished) / max(1, len(finished))
            result['scheduled_vehicles'] = len(trips) + result['insertion_backlog']
            result['loaded_event_count'] = stats['loaded']
            result['scheduled_count_consistent'] = stats['loaded'] == result['scheduled_vehicles']
            result['all_trip_delay_censored'] = not result['fully_drained']
            result['delay_source'] = 'SUMO tripinfo, including final-step time loss'
        result['communication_paths'] = len(SCENARIO.network.get('communication_paths', []))
        args.report.write_text(json.dumps(result, indent=2))
    finally:
        env.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--smoke', action='store_true')
    ap.add_argument('--steps', type=int, default=100000, help='Steps per area per training seed')
    ap.add_argument('--mode', choices=('train', 'eval'))
    ap.add_argument('--area')
    ap.add_argument('--seed', type=int)
    ap.add_argument('--input', type=Path)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--report', type=Path)
    ap.add_argument('--controller', choices=('ppo', 'maxp', 'message_maxp'), default='ppo')
    ap.add_argument('--engine', choices=('socket', 'libsumo'), default='socket')
    ap.add_argument('--eval-seed', type=int, default=9001)
    ap.add_argument('--demand', type=float, default=1.)
    ap.add_argument('--cutoff', type=float)
    ap.add_argument('--drain', type=float, default=0.)
    ap.add_argument('--trace-node', nargs='+', help='Capture vehicle history around one or more junctions')
    ap.add_argument('--local-wait-node', help='Experimental localized driver-type swap; diagnostic evaluation only')
    ap.add_argument('--classic-lanes', action='store_true', help='Diagnostic driving-model ablation; original geometry and vehicle types retained')
    ap.add_argument('--routes', type=Path, help='Use an existing route file unchanged for paired network experiments')
    ap.add_argument('--run-name', help='New output directory name; historical results are never overwritten')
    args = ap.parse_args()
    if args.classic_lanes and args.mode != 'eval':
        ap.error('--classic-lanes is limited to explicit diagnostic evaluation')
    if args.local_wait_node and args.mode != 'eval':
        ap.error('--local-wait-node is limited to explicit diagnostic evaluation')
    if args.mode:
        worker(args)
        return
    name = args.run_name or ('smoke_' if args.smoke else 'training_') + uuid.uuid4().hex[:8]
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        ap.error('run name must contain only letters, numbers, underscores and hyphens')
    folder = ROOT / 'experiments/results/multi_area' / name
    if (folder / 'plan.json').exists():
        raise ValueError('Run directory already contains a plan; choose a new run name')
    folder.mkdir(parents=True, exist_ok=True)
    plan = dict(training_areas=TRAIN, held_out_area=TEST, seeds=[11, 22, 33], engine=args.engine,
                demand_cutoff_s=args.cutoff, drain_seconds=args.drain,
                steps_per_area=32 if args.smoke else args.steps, smoke=args.smoke,
                method='Sequential transfer through three areas; fixed 16-feature local policy',
                gaps=['Topology-derived paths need traffic-volume validation',
                      'Silk Board has one signal', 'Fixed-horizon pilot lacks cutoff/drain protocol'])
    (folder / 'plan.json').write_text(json.dumps(plan, indent=2))
    records = []
    for seed in plan['seeds']:
        checkpoint = None
        tasks = []
        for area in TRAIN:
            tasks += [('train', area, 'ppo', 'stage', 9001, 1.),
                      ('eval', area, 'ppo', 'reference', 9001, 1.)]
        tasks += [('eval', a, 'ppo', 'final', 9001, 1.) for a in TRAIN]
        tasks += [('eval', TEST, c, 'heldout', s, d)
                  for s in ([9001] if args.smoke else range(9001, 9006))
                  for d in ([1.] if args.smoke else (0.6, 1.))
                  for c in ('maxp', 'message_maxp', 'ppo')]
        for mode, area, controller, tag, eval_seed, demand in tasks:
            stem = folder / f's{seed}_{mode}_{area}_{controller}_{tag}_e{eval_seed}_d{demand}'
            command = [sys.executable, __file__, '--mode', mode, '--area', area,
                '--seed', str(seed), '--steps', str(plan['steps_per_area']),
                '--output', str(stem), '--report', str(Path(str(stem) + '.json')),
                '--controller', controller, '--eval-seed', str(eval_seed), '--demand', str(demand)]
            command += ['--engine', args.engine]
            if checkpoint:
                command += ['--input', str(checkpoint)]
            if args.smoke:
                command += ['--smoke']
            if mode == 'eval' and args.cutoff is not None:
                command += ['--cutoff', str(args.cutoff), '--drain', str(args.drain)]
            process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            Path(str(stem) + '.log').write_text(process.stdout + process.stderr)
            row = (json.loads(Path(str(stem) + '.json').read_text()) if not process.returncode else
                   dict(seed=seed, area=area, mode=mode, status='failed', log=str(stem.with_suffix('.log'))))
            records.append(row)
            (folder / 'progress.json').write_text(json.dumps(records, indent=2))
            print('RESULT', json.dumps(row), flush=True)
            if process.returncode:
                break
            if mode == 'train':
                checkpoint = Path(str(stem) + '.zip')


if __name__ == '__main__':
    main()
