"""Target rule-disagreement transitions with integrated elapsed-time episode cost."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
path=Path(sys.argv[1]).resolve()
spec=json.loads(path.read_text())
os.environ['LIBSUMO_AS_TRACI']='quiet'
os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios/old_airport_road/corridor.yaml')
sys.path.insert(0,str(ROOT/'src'))
import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from saarathi.local_env import FocusLocalTrainingEnv


def main():
    torch.set_num_threads(1)
    env=FocusLocalTrainingEnv(hours=(8,9),episode_seconds=380,route_file=spec['routes'],demand_cutoff_s=300,
        drain_seconds=80,seed_base=spec['seed']*1000,decision_focused=True,tripinfo_file=path.parent/'training.xml')
    stats=dict(decisions=0,actionable_starts=0,elapsed_s=0.)
    class Observe(BaseCallback):
        def _on_step(self):
            stats['decisions']+=1
            for info in self.locals.get('infos',[]):
                stats['actionable_starts']+=int(info.get('actionable_at_start',False))
                stats['elapsed_s']+=float(info.get('elapsed_s',0))
            if self.n_calls==1 or self.n_calls%32==0:
                (path.parent/f'progress_{self.n_calls:06d}.json').write_text(json.dumps(dict(stats,visits=env.visits),indent=2))
            return True
    try:
        initial=PPO.load(spec['input_model'])
        model=PPO('MlpPolicy',env,n_steps=32,batch_size=16,n_epochs=10,gamma=1.,gae_lambda=1.,
                  ent_coef=.01,seed=spec['seed'],device='cpu',verbose=0)
        model.policy.load_state_dict(initial.policy.state_dict())
        model.learn(total_timesteps=spec['steps'],callback=Observe())
        if not all(torch.isfinite(p).all() for p in model.policy.parameters()):
            raise AssertionError('Nonfinite parameters')
        visits=dict(env.visits)
        model.save(spec['output_model'])
        loaded=PPO.load(spec['output_model'])
        obs,_=env.reset(seed=spec['seed']*1000+999)
        if model.predict(obs,deterministic=True)[0]!=loaded.predict(obs,deterministic=True)[0]:
            raise AssertionError('Checkpoint prediction mismatch')
        report=dict(passed=True,seed=spec['seed'],steps=int(model.num_timesteps),statistics=stats,visits=visits,
            checkpoint=spec['output_model'],sha256=hashlib.sha256(Path(spec['output_model']).read_bytes()).hexdigest(),
            limit='Decision-focused pilot on eligible message-linked junctions only. Episodic objective/optimizer differs from conventional fine-tuning; no balanced-area or convergence claim')
        (path.parent/'report.json').write_text(json.dumps(report,indent=2))
        print(report,flush=True)
    finally:
        env.close()


if __name__=='__main__':
    main()
