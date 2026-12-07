"""Isolated Part B runtime stress worker; outputs software and physics verdicts separately."""
import argparse
import copy
import ctypes
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def memory():
    if os.name != 'nt':
        return {}
    class Counters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in
            ('peak_rss', 'rss', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    counter = Counters()
    counter.cb = ctypes.sizeof(counter)
    call = ctypes.windll.psapi.GetProcessMemoryInfo
    call.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    if not call(kernel.GetCurrentProcess(), ctypes.byref(counter), counter.cb):
        return {}
    return dict(rss_mb=counter.rss/1024**2, peak_rss_mb=counter.peak_rss/1024**2)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('spec', type=Path)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    out = args.spec.parent
    os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios' / spec['area'] / 'corridor.yaml')
    os.environ['LIBSUMO_AS_TRACI'] = 'quiet'
    sys.path.insert(0, str(ROOT / 'src'))
    import traci
    import numpy as np
    from stable_baselines3 import PPO
    from saarathi.local_env import SharedLocalEnv
    from saarathi.controllers import NeighborMessage
    from saarathi.config import STEP_LENGTH_S, MIN_GREEN_S, MAX_GREEN_S, YELLOW_S, ALL_RED_S
    from saarathi.pcu import lane_queue_pcu
    if not traci.isLibsumo():
        raise RuntimeError('Stress worker requires the pinned libsumo backend')
    started, cpu = time.perf_counter(), time.process_time()
    report = dict(spec=spec, software_passed=False, cycles=[], error=None)
    env = SharedLocalEnv(hours=(8,9), route_file=spec['routes'], demand_cutoff_s=spec['cutoff'],
                         drain_seconds=spec['horizon']-spec['cutoff'],
                         ambulance_priority=spec.get('priority', False))
    model = None
    stats = {}
    base_step, base_start = env.corridor._sim_step, env.corridor._start_sumo
    rng = random.Random(spec['seed'])
    def monitored_start(seed):
        base_start(seed)
        stats['loaded'] += traci.simulation.getLoadedNumber()

    def monitored():
        before = {tls:(s.current_green, s.time_in_green, s._stage) for tls,s in env.corridor.shells.items()}
        tick = time.perf_counter()
        base_step()
        stats['sim_step_ms'].append((time.perf_counter()-tick)*1000)
        stats['loaded'] += traci.simulation.getLoadedNumber()
        stats['teleports'] += traci.simulation.getStartingTeleportNumber()
        stats['emergency_stops'] += traci.simulation.getEmergencyStoppingVehiclesNumber()
        for event in traci.simulation.getCollisions():
            stats['collisions'].add((event.collider, event.victim, event.lane))
        for tls,shell in env.corridor.shells.items():
            old, elapsed, stage = before[tls]
            cached_stage, age = stats['stage_age'].get(tls, (stage, 0.))
            age = age if cached_stage == stage else 0.
            if shell.current_green != old:
                if elapsed < MIN_GREEN_S or stage != 'allred' or shell.clearing_vehicles:
                    raise AssertionError(f'{tls}: illegal green transition')
                stats['green_changes'] += 1
            if shell.time_in_green > MAX_GREEN_S + STEP_LENGTH_S + 1e-9:
                raise AssertionError(f'{tls}: maximum green exceeded')
            if stage != shell._stage and stage in ('yellow', 'allred'):
                required = YELLOW_S if stage == 'yellow' else ALL_RED_S
                if age + STEP_LENGTH_S + 1e-9 < required:
                    raise AssertionError(f'{tls}: shortened {stage}')
            stats['stage_age'][tls] = (shell._stage, age+STEP_LENGTH_S if stage == shell._stage else 0.)
            expected = ('r'*shell.n_links if shell._stage == 'allred' else
                        ''.join('y' if c in 'Gg' else 'r' for c in shell.phases[shell.current_green].state)
                        if shell._stage == 'yellow' else shell.phases[shell.current_green].state)
            if traci.trafficlight.getRedYellowGreenState(tls) != expected:
                raise AssertionError(f'{tls}: signal state bypassed shell')
            fault = spec.get('message_fault')
            batch = env.corridor.message_batches[tls]
            if fault == 'drop':
                batch = []
            elif fault == 'stale':
                batch = [copy.copy(m) for m in batch]
                for message in batch:
                    message.age_s = getattr(message, 'ttl_s', 60.) + 100.
            elif fault == 'duplicate':
                batch = batch * 20
            elif fault == 'storm':
                incoming, outgoing = shell.served_links(shell.greens[0])[0]
                batch = [NeighborMessage(1., 0., edge=traci.lane.getEdgeID(incoming),
                                         outgoing_edge=traci.lane.getEdgeID(outgoing))] * 1000
            if fault:
                env.corridor.message_batches[tls] = batch
                env.corridor.messages[tls] = min(batch, key=lambda m:m.eta_s) if batch else None
            stats['message_samples'] += len(batch)
        obs = env.corridor._obs()
        if not env.corridor.observation_space.contains(obs) or not np.isfinite(obs).all():
            raise AssertionError('Nonfinite or out-of-space corridor observation')
        queue = sum(lane_queue_pcu(l) for l in set(l for lanes in env.corridor.lanes.values() for l in lanes))
        stats['peak_queue_pcu'] = max(stats['peak_queue_pcu'], queue)
        stats['queues'].append(dict(time_s=env.corridor.t, queue_pcu=queue))
        stats['ticks'] += 1

    env.corridor._sim_step, env.corridor._start_sumo = monitored, monitored_start
    try:
        if spec['controller'] == 'ppo':
            model = PPO.load(spec['model'])
            if model.observation_space != env.observation_space or model.action_space != env.action_space:
                raise ValueError('Checkpoint space mismatch')
        for cycle in range(spec.get('cycles',1)):
            stats = dict(loaded=0, teleports=0, emergency_stops=0, collisions=set(), sim_step_ms=[],
                         peak_queue_pcu=0., queues=[], stage_age={}, green_changes=0, ticks=0, message_samples=0)
            env.corridor.tripinfo_file = out / f'trips_{cycle}.xml'
            obs, _ = env.reset(seed=spec['seed']+cycle)
            latencies = []
            if not env.observation_space.contains(obs):
                raise AssertionError('Reset observation outside space')
            while env.corridor.t < spec['horizon'] and traci.simulation.getMinExpectedNumber():
                tick = time.perf_counter()
                if spec['controller'] in ('hold_phase', 'switch_storm'):
                    for shell in env.corridor.shells.values():
                        target = shell.current_green if spec['controller'] == 'hold_phase' else shell.greens[(shell.greens.index(shell.current_green)+1)%len(shell.greens)]
                        shell.request(target)
                    env.corridor._sim_step()
                else:
                    action = int(model.predict(obs, deterministic=True)[0]) if model else (
                        rng.randrange(2) if spec['controller'] == 'random' else 0 if spec['controller']=='maxp' else 1)
                    obs, reward, terminated, truncated, _ = env.step(action)
                    if not env.observation_space.contains(obs) or not math.isfinite(float(reward)):
                        raise AssertionError('Invalid local observation/reward')
                    if terminated or truncated:
                        latencies.append((time.perf_counter()-tick)*1000)
                        break
                latencies.append((time.perf_counter()-tick)*1000)
            seconds = env.corridor.t
            pending = len(traci.simulation.getPendingVehicles())
            running = traci.vehicle.getIDCount()
            unfinished = traci.simulation.getMinExpectedNumber()
            extensions = sum(s.clearance_extension_s for s in env.corridor.shells.values())
            requests = len(env.corridor.priority.requests)
            env.close()
            env.close()  # explicitly exercise idempotent cleanup
            trips = ET.parse(env.corridor.tripinfo_file).getroot().findall('tripinfo')
            completed = [t for t in trips if float(t.get('arrival')) >= 0]
            accounted = len(trips)+pending
            if accounted != stats['loaded']:
                raise AssertionError(f'Accounting mismatch: loaded {stats["loaded"]}, accounted {accounted}')
            percentile = lambda values: float(np.percentile(values, 95)) if values else 0.
            report['cycles'].append(dict(cycle=cycle, seconds=seconds, scheduled=accounted,
                completed=len(completed), running=running, pending=pending, fully_drained=unfinished==0,
                collisions=len(stats['collisions']), teleports=stats['teleports'], emergency_stops=stats['emergency_stops'],
                completed_delay_s=statistics.mean(float(t.get('timeLoss')) for t in completed) if completed else None,
                peak_queue_pcu=stats['peak_queue_pcu'], clearance_extension_s=extensions,
                priority_request_samples=requests, green_changes=stats['green_changes'], monitored_ticks=stats['ticks'],
                message_samples=stats['message_samples'], decision_p95_ms=percentile(latencies),
                sim_step_p95_ms=percentile(stats['sim_step_ms']), memory=memory(),
                emergency_trips=[dict(t.attrib) for t in trips if t.get('id','').startswith('emergency_')],
                regular_loss={t.get('id'):float(t.get('timeLoss')) for t in trips if not t.get('id','').startswith('emergency_')},
                regular_unfinished=sum(float(t.get('arrival')) < 0 for t in trips if not t.get('id','').startswith('emergency_')),
                queues=stats['queues']))
        report['software_passed'] = True
    except Exception as error:
        report['error'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        if type(error).__name__ in spec.get('expected_errors', []) and not stats.get('ticks',0):
            report['software_passed'] = True
            report['expected_rejection'] = True
    finally:
        env.close()
    report.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu, memory=memory())
    report['simulation_passed'] = report['software_passed'] and bool(report['cycles']) and all(
        r['fully_drained'] and not r['collisions'] and not r['teleports'] for r in report['cycles'])
    (out / 'result.json').write_text(json.dumps(report, indent=2))
    print(spec['id'], 'software:', report['software_passed'], 'simulation:', report['simulation_passed'])
    if not report['software_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
