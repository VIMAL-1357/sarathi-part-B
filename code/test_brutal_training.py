"""Short PPO training/checkpoint integration check, separate from research training."""
import json
import os
from pathlib import Path
import sys
import uuid

ROOT=Path(__file__).resolve().parent
os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios/corridor4/corridor.yaml')
os.environ['LIBSUMO_AS_TRACI']='quiet'
sys.path.insert(0,str(ROOT/'src'))
import numpy as np
import torch
from stable_baselines3 import PPO
from stable_baselines3.common.env_checker import check_env
from saarathi.demand import generate
from saarathi.local_env import FocusLocalTrainingEnv, SharedLocalEnv


def main():
    torch.set_num_threads(1)
    folder=ROOT/'experiments/results/brutal_training'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    routes=generate(out=folder/'demand.xml',seed=4901,scale=1,cutoff_s=120)
    env=FocusLocalTrainingEnv(hours=(8,9),route_file=routes,demand_cutoff_s=120,
                              drain_seconds=60,episode_seconds=160)
    try:
        check_env(env,warn=True)
        model=PPO('MlpPolicy',env,seed=4901,n_steps=32,batch_size=16,n_epochs=2,verbose=0)
        model.learn(total_timesteps=256)
        assert all(torch.isfinite(p).all() for p in model.policy.parameters())
        model.save(folder/'smoke_policy')
        reloaded=PPO.load(folder/'smoke_policy.zip')
        obs,_=env.reset(seed=4902)
        assert np.array_equal(model.predict(obs,deterministic=True)[0],reloaded.predict(obs,deterministic=True)[0])
        visits=dict(env.visits)
        updates=model._n_updates
    finally:
        env.close()
    shared=SharedLocalEnv(hours=(8,9),route_file=routes,demand_cutoff_s=120,drain_seconds=60)
    try:
        check_env(shared,warn=True)
        obs,_=shared.reset(seed=4902)
        for _ in range(64):
            obs,reward,done,truncated,_=shared.step(reloaded.predict(obs,deterministic=True)[0])
            assert shared.observation_space.contains(obs) and np.isfinite(reward)
            if done or truncated:
                obs,_=shared.reset(seed=4902)
    finally:
        shared.close()
    report=dict(passed=True,timesteps=256,optimizer_updates=updates,focus_junction_visits=visits,
                finite_parameters=True,checkpoint_roundtrip=True,shared_evaluation_decisions=64,
                gym_checks=['FocusLocalTrainingEnv','SharedLocalEnv'],
                limit='Short integration check; does not establish convergence, model quality or collision-free traffic')
    (folder/'report.json').write_text(json.dumps(report,indent=2))
    print(folder/'report.json',flush=True)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
