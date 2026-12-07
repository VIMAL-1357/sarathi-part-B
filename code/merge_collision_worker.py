"""Add vehicle geometry to new collision captures without modifying legacy replay frames."""
import sys
import json
import full_state_replay_worker as worker
from saarathi.env import SaarathiHubEnv
events=[]
step=SaarathiHubEnv._sim_step
def observed_step(self):
    step(self)
    events.extend(dict(time_s=self.t,collider=c.collider,victim=c.victim,lane=c.lane,type=c.type)
                  for c in worker.traci.simulation.getCollisions())
SaarathiHubEnv._sim_step=observed_step
base=worker.frame
def frame():
    result=base()
    for v,state in result['vehicles'].items():
        state.update(length=worker.traci.vehicle.getLength(v),width=worker.traci.vehicle.getWidth(v),
            route=list(worker.traci.vehicle.getRoute(v)),lane_position_lat=worker.traci.vehicle.getLateralLanePosition(v))
    return result
worker.frame=frame
if worker.mode=='capture':
    try:worker.capture()
    finally:(worker.spec_path.parent/'collision_events.json').write_text(json.dumps(events,indent=2))
elif worker.mode=='continue':worker.continue_from_origin()
else:raise ValueError(worker.mode)
