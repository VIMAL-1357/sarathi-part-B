"""Bounded three-seed continuation on the accepted default; no automatic model promotion."""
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
    env=FocusLocalTrainingEnv(hours=(8,9),episode_seconds=380,route_file=spec['routes'],
        demand_cutoff_s=300,drain_seconds=80,seed_base=spec['seed']*1000,
        tripinfo_file=path.parent/'training_trips.xml')
    progress=dict(decisions=0,actionable_starts=0,rule_disagreements=0,rule_comparisons=0)
    class Observe(BaseCallback):
        def _on_step(self):
            progress['decisions']+=1
            for info in self.locals.get('infos',[]):
                progress['actionable_starts']+=int(info.get('actionable_at_start',False))
                for rule in info.get('rule_diagnostics',[]):
                    progress['rule_comparisons']+=1
                    progress['rule_disagreements']+=int(rule['local_target']!=rule['message_target'])
            if self.n_calls==1 or self.n_calls%128==0:
                (path.parent/f'progress_{self.n_calls:06d}.json').write_text(json.dumps(dict(progress,visits=env.visits,time_s=env.corridor.t),indent=2))
            return True
    try:
        model=PPO.load(spec['input_model'],env=env,device='cpu')
        model.set_random_seed(spec['seed'])
        before=int(model.num_timesteps)
        model.learn(total_timesteps=spec['steps'],reset_num_timesteps=False,callback=Observe())
        if set(env.visits)!=set(env.corridor.tls_ids):
            raise AssertionError('Fine-tuning did not visit every junction')
        if not all(torch.isfinite(p).all() for p in model.policy.parameters()):
            raise AssertionError('Nonfinite learned parameters')
        visits=dict(env.visits)
        model.save(spec['output_model'])
        reloaded=PPO.load(spec['output_model'])
        obs,_=env.reset(seed=spec['seed']*1000+900)
        if model.predict(obs,deterministic=True)[0]!=reloaded.predict(obs,deterministic=True)[0]:
            raise AssertionError('Checkpoint roundtrip changed deterministic prediction')
        report=dict(passed=True,seed=spec['seed'],requested_steps=spec['steps'],actual_steps=int(model.num_timesteps)-before,
            visits=visits,training_diagnostics=progress,checkpoint=spec['output_model'],
            checkpoint_sha256=hashlib.sha256(Path(spec['output_model']).read_bytes()).hexdigest(),
            limit='Short Old Airport Road-only fine-tuning pilot from prior multi-area policies; not convergence or a balanced multi-area retraining claim')
        (path.parent/'report.json').write_text(json.dumps(report,indent=2))
        print(report,flush=True)
    finally:
        env.close()


if __name__=='__main__':
    main()
