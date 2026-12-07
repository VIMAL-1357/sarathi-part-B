"""Repeatable saved-policy collision check, recording every simulation step."""
import argparse
import json
from pathlib import Path
import sys
from collections import deque

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
import traci
from stable_baselines3 import PPO
from saarathi.local_env import SharedLocalEnv
from saarathi.controllers import MaxPressure
from saarathi.pcu import lane_queue_pcu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='models/local_shared_verified.zip')
    ap.add_argument('--seed', type=int, default=9101)
    ap.add_argument('--seconds', type=int, default=700)
    ap.add_argument('--legacy-pressure', action='store_true', help='Use previous whole-lane scoring for matched comparison')
    ap.add_argument('--output', type=Path, default=Path('experiments/results/local_policy_check.json'))
    args = ap.parse_args()
    if args.legacy_pressure:
        def legacy_pressure(self, green, t=0.):
            return sum(lane_queue_pcu(i) - lane_queue_pcu(o)
                       for i, o in self.shell.served_links(green))
        MaxPressure._pressure = legacy_pressure
    e = SharedLocalEnv(hours=(8, 9))
    events, seen = [], set()
    original = e.corridor._sim_step
    history = deque(maxlen=12)
    totals = {'completed_trips': 0, 'departed_trips': 0, 'completed_time_loss_s': 0.0}
    losses = {}

    def monitored_step():
        original()
        totals['completed_trips'] += traci.simulation.getArrivedNumber()
        totals['departed_trips'] += traci.simulation.getDepartedNumber()
        for v in traci.simulation.getArrivedIDList():
            totals['completed_time_loss_s'] += losses.pop(v, 0.)
        for v in traci.vehicle.getIDList():
            losses[v] = traci.vehicle.getTimeLoss(v)
        vehicles = {v: {'road': traci.vehicle.getRoadID(v),
                         'lane': traci.vehicle.getLaneID(v),
                         'position': traci.vehicle.getLanePosition(v),
                         'route': traci.vehicle.getRoute(v)}
                    for v in traci.vehicle.getIDList()}
        signals = {tls: traci.trafficlight.getRedYellowGreenState(tls)
                   for tls in e.corridor.tls_ids}
        history.append({'time': e.corridor.t, 'signals': signals, 'vehicles': vehicles})
        for c in traci.simulation.getCollisions():
            key = (c.collider, c.victim, c.lane)
            if key not in seen:
                seen.add(key)
                events.append({'time': e.corridor.t, 'collider': c.collider,
                               'victim': c.victim, 'lane': c.lane,
                               'history': [{**h, 'vehicles': {v: h['vehicles'].get(v)
                                   for v in (c.collider, c.victim)}} for h in history]})

    e.corridor._sim_step = monitored_step
    try:
        model = PPO.load(args.model)
        obs, _ = e.reset(seed=args.seed)
        while e.corridor.t < args.seconds:
            action, _ = model.predict(obs, deterministic=True)
            obs, _, terminated, truncated, _ = e.step(action)
            assert e.observation_space.contains(obs)
            if terminated or truncated:
                break
        result = {'seed': args.seed, 'seconds': e.corridor.t, 'events': events,
                  'pressure': 'legacy' if args.legacy_pressure else 'movement',
                  **totals, 'mean_completed_time_loss_s': totals['completed_time_loss_s'] / max(1, totals['completed_trips']),
                  'running': traci.vehicle.getIDCount(),
                  'waiting_to_insert': traci.simulation.getPendingVehicles(),
                  'clearance_extension_s': {tls: s.clearance_extension_s
                                            for tls, s in e.corridor.shells.items()}}
    finally:
        e.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
