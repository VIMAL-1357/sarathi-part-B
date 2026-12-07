"""Matched local-rule/PPO pilot; all controllers share the same environment."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
import traci
from stable_baselines3 import PPO
from saarathi.local_env import SharedLocalEnv


def episode(controller, model, seed, scale, seconds):
    env = SharedLocalEnv(hours=(8, 9), demand_scale=scale)
    stats = {'completed': 0, 'departed': 0, 'time_loss': 0., 'collisions': set()}
    losses = {}
    original = env.corridor._sim_step

    def tracked():
        original()
        stats['completed'] += traci.simulation.getArrivedNumber()
        stats['departed'] += traci.simulation.getDepartedNumber()
        for v in traci.simulation.getArrivedIDList():
            stats['time_loss'] += losses.pop(v, 0.)
        for v in traci.vehicle.getIDList():
            losses[v] = traci.vehicle.getTimeLoss(v)
        for c in traci.simulation.getCollisions():
            stats['collisions'].add((c.collider, c.victim, c.lane))

    env.corridor._sim_step = tracked
    try:
        obs, _ = env.reset(seed=seed)
        while env.corridor.t < seconds:
            action = (model.predict(obs, deterministic=True)[0] if controller == 'ppo'
                      else 0 if controller == 'maxp' else 1)
            obs, _, done, truncated, _ = env.step(action)
            if done or truncated:
                break
        return dict(controller=controller, seed=seed, demand=scale,
                    seconds=env.corridor.t, completed=stats['completed'],
                    collisions=len(stats['collisions']), departed=stats['departed'],
                    completed_delay_s=stats['time_loss'] / max(1, stats['completed']),
                    running=traci.vehicle.getIDCount(),
                    insertion_backlog=len(traci.simulation.getPendingVehicles()), status='ok')
    finally:
        env.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=int, default=700)
    ap.add_argument('--model', default='models/local_protected_movement_256.zip')
    ap.add_argument('--output', type=Path, default=Path('experiments/results/part_b_pilot.json'))
    args = ap.parse_args()
    model = PPO.load(args.model)
    rows = []
    for scale in (0.6, 1.0):
        for seed in range(101, 106):
            for controller in ('maxp', 'message_maxp', 'ppo'):
                try:
                    row = episode(controller, model, seed, scale, args.seconds)
                except Exception as exc:
                    row = dict(controller=controller, seed=seed, demand=scale,
                               status='failed', error=str(exc))
                rows.append(row)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(rows, indent=2))
                print('RESULT', json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
