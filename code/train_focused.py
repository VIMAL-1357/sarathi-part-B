"""Audit and train event-focused PPO with undiscounted episode queue cost.

gamma=1 and gae_lambda=1 remove per-event discounting: integrated queue cost
already accounts for elapsed simulation time. This is an episodic objective,
not a discounted fixed-five-second objective.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from stable_baselines3 import PPO
from saarathi.local_env import FocusLocalTrainingEnv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--steps', type=int, default=0, help='0 audits without training')
    ap.add_argument('--seconds', type=int, default=325)
    ap.add_argument('--output', type=Path, default=Path('experiments/results/focused_audit.json'))
    args = ap.parse_args()
    env = FocusLocalTrainingEnv(hours=(8, 9), episode_seconds=args.seconds,
                                decision_focused=True, seed_base=16000)
    rows = []
    try:
        for _ in range(3):
            obs, info = env.reset(seed=101)
            tls = info['junction']
            actionable = 0
            transitions = 0
            elapsed = 0.
            while True:
                actionable += int(env.decision_ready())
                obs, reward, done, truncated, info = env.step(0)
                assert env.observation_space.contains(obs)
                elapsed += info['elapsed_s']
                transitions += 1
                if done or truncated:
                    break
            rows.append(dict(junction=tls, actionable=actionable,
                             transitions=transitions, elapsed_s=elapsed))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(rows, indent=2))
        print('AUDIT', json.dumps(rows), flush=True)
        if args.steps:
            if not any(row['actionable'] for row in rows):
                raise RuntimeError('No actionable disagreements observed; training not started')
            model = PPO('MlpPolicy', env, gamma=1., gae_lambda=1.,
                        n_steps=16, batch_size=8, ent_coef=0.01, seed=42, verbose=1)
            model.learn(total_timesteps=args.steps)
            model.save('models/local_focused_episodic_smoke')
            print('SAVED models/local_focused_episodic_smoke.zip', flush=True)
    finally:
        env.close()


if __name__ == '__main__':
    main()
