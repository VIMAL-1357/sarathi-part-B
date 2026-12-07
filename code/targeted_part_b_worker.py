"""Read-only profiling/collision observer around the unchanged stress worker."""
from collections import defaultdict, deque
import cProfile
import json
import os
from pathlib import Path
import pstats
import sys
import time

ROOT=Path(__file__).resolve().parent
path=Path(sys.argv[1]).resolve()
spec=json.loads(path.read_text())
os.environ['LIBSUMO_AS_TRACI']='quiet'
os.environ['SAARATHI_SCENARIO']=str(ROOT/'scenarios'/spec['area']/'corridor.yaml')
sys.path.insert(0,str(ROOT/'src'))
import traci
from stable_baselines3 import PPO
from saarathi.env import SaarathiHubEnv
from saarathi.local_env import SharedLocalEnv
from saarathi.controllers import SafetyShell, MaxPressure
from saarathi.messages import ReleaseMessages

timings=defaultdict(lambda:dict(calls=0,wall_s=0.,cpu_s=0.))


def measure(owner,name,label):
    original=getattr(owner,name)
    def wrapped(*args,**kwargs):
        wall,cpu=time.perf_counter(),time.process_time()
        try:
            return original(*args,**kwargs)
        finally:
            row=timings[label]
            row['calls']+=1
            row['wall_s']+=time.perf_counter()-wall
            row['cpu_s']+=time.process_time()-cpu
    setattr(owner,name,wrapped)


if spec.get('profile'):
    for owner,name,label in [(traci,'simulationStep','SUMO_native_step'),(PPO,'predict','PPO_predict'),
            (SafetyShell,'step','shell_step'),(ReleaseMessages,'step','release_message_step'),
            (MaxPressure,'_pressure','local_pressure'),(SaarathiHubEnv,'_obs','corridor_observation'),
            (SharedLocalEnv,'_obs','local_observation')]:
        measure(owner,name,label)
    if hasattr(SaarathiHubEnv,'_clearance_vehicle_roads'):
        measure(SaarathiHubEnv,'_clearance_vehicle_roads','clearance_snapshot')

history,events,seen=deque(maxlen=21),[],set()
base=SaarathiHubEnv._sim_step


def observe(self):
    # Snapshot before and after physical simulation: shell updates happen
    # after simulationStep in the production environment.
    before={tls:dict(state=traci.trafficlight.getRedYellowGreenState(tls),
                    stage=s._stage,green=s.current_green,elapsed=s.time_in_green)
            for tls,s in self.shells.items()} if spec.get('trace') else None
    base(self)
    if int(self.t)%60==0:
        value=dict(time_s=self.t,running=traci.vehicle.getIDCount(),remaining=traci.simulation.getMinExpectedNumber())
        (path.parent/f'progress_{int(self.t):06d}.json').write_text(json.dumps(value))
    if not spec.get('trace'):
        return
    vehicles={v:dict(road=traci.vehicle.getRoadID(v),lane=traci.vehicle.getLaneID(v),
                    position=traci.vehicle.getLanePosition(v),speed=traci.vehicle.getSpeed(v),
                    xy=traci.vehicle.getPosition(v),angle=traci.vehicle.getAngle(v),
                    length=traci.vehicle.getLength(v),width=traci.vehicle.getWidth(v))
              for v in traci.vehicle.getIDList()}
    after={tls:dict(state=traci.trafficlight.getRedYellowGreenState(tls),stage=s._stage,
                   green=s.current_green,elapsed=s.time_in_green,clearing=sorted(s.clearing_vehicles))
           for tls,s in self.shells.items()}
    history.append(dict(time_s=self.t,signals_before=before,signals_after=after,vehicles=vehicles))
    for collision in traci.simulation.getCollisions():
        key=(collision.collider,collision.victim,collision.lane)
        if key in seen:
            continue
        seen.add(key)
        pair=key[:2]
        events.append(dict(time_s=self.t,collider=pair[0],victim=pair[1],lane=key[2],
            type=collision.type,history=[dict(time_s=h['time_s'],signals_before=h['signals_before'],
            signals_after=h['signals_after'],vehicles={v:h['vehicles'].get(v) for v in pair}) for h in history]))


SaarathiHubEnv._sim_step=observe

if __name__=='__main__':
    profiler=cProfile.Profile() if spec.get('profile') else None
    started=time.perf_counter()
    try:
        if profiler:
            profiler.enable()
        from brutal_part_b_worker import main
        main()
    finally:
        if profiler:
            profiler.disable()
            profiler.dump_stats(str(path.parent/'profile.pstats'))
            stats=pstats.Stats(profiler)
            functions=[dict(file=f[0],line=f[1],function=f[2],calls=v[1],exclusive_s=v[2],cumulative_s=v[3])
                       for f,v in stats.stats.items()]
            (path.parent/'profile.json').write_text(json.dumps(dict(components=dict(timings),
                top_exclusive=sorted(functions,key=lambda r:r['exclusive_s'],reverse=True)[:30],
                top_cumulative=sorted(functions,key=lambda r:r['cumulative_s'],reverse=True)[:30],
                wall_s=time.perf_counter()-started,
                note='Instrumented diagnostic; component timings overlap and must not be added; cProfile adds overhead'),indent=2))
        if spec.get('trace'):
            (path.parent/'collisions.json').write_text(json.dumps(dict(events=events,
                note='Exact saved demand/controller inputs; pair-only 21-tick history. Traces identify mechanism candidates, not field validation.'),indent=2))
