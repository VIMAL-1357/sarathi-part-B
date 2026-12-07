"""Audit saved PPO rule choices and differences between both rule targets."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from stable_baselines3 import PPO
from saarathi.local_env import SharedLocalEnv
from saarathi.config import MIN_GREEN_S
import traci
from saarathi.controllers import MessageAwareMaxPressure


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=int, default=700)
    ap.add_argument('--message-window', type=float, default=5.)
    ap.add_argument('--arrival-horizon', type=float)
    ap.add_argument('--message-weight', type=float, default=1.)
    ap.add_argument('--controller', choices=('ppo', 'message_maxp', 'maxp'), default='ppo')
    ap.add_argument('--model', default='models/local_rule_context_v2_smoke.zip')
    ap.add_argument('--seed', type=int, default=101)
    ap.add_argument('--demand', type=float, default=0.6)
    ap.add_argument('--output', type=Path, default=Path('experiments/results/policy_diagnostics.json'))
    args = ap.parse_args()
    if args.arrival_horizon is not None and args.arrival_horizon <= 0:
        ap.error('arrival horizon must be positive')
    if args.message_weight < 0:
        ap.error('message weight must be nonnegative')
    MessageAwareMaxPressure.ARRIVAL_HORIZON_S = args.arrival_horizon
    MessageAwareMaxPressure.MESSAGE_WEIGHT = args.message_weight
    model = PPO.load(args.model) if args.controller == 'ppo' else None
    env = SharedLocalEnv(hours=(8, 9), demand_scale=args.demand, message_window_s=args.message_window)
    stats = {'completed': 0, 'time_loss': 0.}
    message_stats = {'samples': 0, 'eta_sum_s': 0., 'pcu_sum': 0., 'eta_under_10': 0, 'eta_under_30': 0}
    collisions, losses = set(), {}
    original_step = env.corridor._sim_step
    def monitored_step():
        original_step()
        for batch in env.corridor.message_batches.values():
            for message in batch:
                message_stats['samples'] += 1
                message_stats['eta_sum_s'] += message.eta_s
                message_stats['pcu_sum'] += message.released_pcu
                message_stats['eta_under_10'] += int(message.eta_s <= 10)
                message_stats['eta_under_30'] += int(message.eta_s <= 30)
        stats['completed'] += traci.simulation.getArrivedNumber()
        for v in traci.simulation.getArrivedIDList():
            stats['time_loss'] += losses.pop(v, 0.)
        for v in traci.vehicle.getIDList():
            losses[v] = traci.vehicle.getTimeLoss(v)
        for c in traci.simulation.getCollisions():
            collisions.add((c.collider, c.victim, c.lane))
    env.corridor._sim_step = monitored_step
    choices = [0, 0]
    records = []
    try:
        obs, _ = env.reset(seed=args.seed)
        while env.corridor.t < args.seconds:
            action = (model.predict(obs, deterministic=True)[0] if model is not None
                      else 1 if args.controller == 'message_maxp' else 0)
            choices[int(action)] += 1
            obs, _, done, truncated, info = env.step(action)
            records.extend(info.get('rule_diagnostics', []))
            if done or truncated:
                break
        running = traci.vehicle.getIDCount()
        backlog = len(traci.simulation.getPendingVehicles())
    finally:
        env.close()
    result = dict(seed=args.seed, demand=args.demand, seconds=args.seconds,
                  controller=args.controller,
                  arrival_horizon_s=args.arrival_horizon, message_weight=args.message_weight,
                  message_samples=message_stats,
                  message_window_s=args.message_window, completed=stats['completed'],
                  completed_delay_s=stats['time_loss'] / max(1, stats['completed']),
                  collisions=len(collisions), running=running, insertion_backlog=backlog,
                  legal_disagreements=sum(r['local_target'] != r['message_target']
                      and not r['blocked_by_transition'] and r['time_in_green'] >= MIN_GREEN_S
                      and not r['forced_rotation'] for r in records),
                  choices=choices, junction_decisions=len(records),
                  different_targets=sum(r['local_target'] != r['message_target'] for r in records),
                  transition_blocked=sum(r['blocked_by_transition'] for r in records),
                  records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'records'}))


if __name__ == '__main__':
    main()
