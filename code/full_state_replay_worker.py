"""Capture SUMO RNG/state plus actual controller commands; replay without rebuilding policy state."""
import copy
import json
import os
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parent
mode= sys.argv[1]
spec_path=Path(sys.argv[2]).resolve()
spec=json.loads(spec_path.read_text())
os.environ['LIBSUMO_AS_TRACI']='quiet'
manifest=Path(spec.get('scenario_manifest',ROOT/'scenarios'/spec['area']/'corridor.yaml')).resolve()
if spec.get('scenario_manifest') and not manifest.is_relative_to(ROOT/'experiments/results/path_geometry'):
    raise ValueError('Replay diagnostic manifest must be an owned experiment copy')
os.environ['SAARATHI_SCENARIO']=str(manifest)
sys.path.insert(0,str(ROOT/'src'))
import traci
from replay_checks import numeric_close


def frame():
    vehicles={v:dict(road=traci.vehicle.getRoadID(v),lane=traci.vehicle.getLaneID(v),
        position=traci.vehicle.getLanePosition(v),lateral=traci.vehicle.getLateralLanePosition(v),
        speed=traci.vehicle.getSpeed(v),xy=traci.vehicle.getPosition(v),angle=traci.vehicle.getAngle(v),
        type=traci.vehicle.getTypeID(v),route_index=traci.vehicle.getRouteIndex(v))
        for v in traci.vehicle.getIDList()}
    return dict(time_s=traci.simulation.getTime(),vehicles=vehicles,
        signals={t:traci.trafficlight.getRedYellowGreenState(t) for t in traci.trafficlight.getIDList()},
        remaining=traci.simulation.getMinExpectedNumber(),pending=sorted(traci.simulation.getPendingVehicles()),
        collisions=[dict(collider=c.collider,victim=c.victim,lane=c.lane,type=c.type)
                    for c in traci.simulation.getCollisions()])


def capture():
    from saarathi.env import SaarathiHubEnv
    commands,frames,snapshots=[],[],[]
    original_start=traci.start
    def start(args,*a,**kw):
        return original_start(list(args)+['--save-state.rng','true','--save-state.precision','17'],*a,**kw)
    traci.start=start
    for name in ('setRedYellowGreenState','setPhase','setPhaseDuration','setProgram'):
        original=getattr(traci.trafficlight,name)
        def logged(*args,_name=name,_original=original,**kwargs):
            result=_original(*args,**kwargs)
            commands.append(dict(time_s=traci.simulation.getTime(),method=_name,args=list(args),kwargs=kwargs))
            return result
        setattr(traci.trafficlight,name,logged)
    base=SaarathiHubEnv._sim_step
    earliest=min(spec['save_times'])
    end=spec['replay_end']
    def observed(self):
        base(self)
        if earliest<=self.t<=end:
            current=frame()
            current['command_index']=len(commands)
            frames.append(current)
            if self.t in spec['save_times']:
                state=spec_path.parent/f'state_{int(self.t)}.xml.gz'
                traci.simulation.saveState(str(state))
                snapshots.append(dict(time_s=self.t,path=str(state),command_index=len(commands),frame=current))
    SaarathiHubEnv._sim_step=observed
    # The unmodified stress worker consumes one positional specification.
    sys.argv=[sys.argv[0],str(spec_path)]
    try:
        from brutal_part_b_worker import main
        main()
    finally:
        (spec_path.parent/'capture.json').write_text(json.dumps(dict(snapshots=snapshots,frames=frames,commands=commands,
            state_precision=17,rng_saved=True,
            scope='SUMO physical/RNG state plus recorded external traffic-light commands. Policy decisions are replayed, not regenerated.'),indent=2))


def replay():
    archive=json.loads(Path(spec['capture']).read_text())
    snapshot=next(s for s in archive['snapshots'] if s['time_s']==spec['snapshot_time'])
    scenario=manifest.parent
    binary=shutil.which('sumo',path=str(Path(sys.executable).parent)) or shutil.which('sumo')
    frames=[]
    traci.start([binary,'-c',str(scenario/'corridor.sumocfg'),'--route-files',spec['routes'],
        '--seed',str(spec['seed']),'--load-state',snapshot['path'],'--save-state.rng','true',
        '--save-state.precision','17','--no-warnings'])
    try:
        # Temporary "online" all-red/yellow overrides may not be reconstructed
        # from the network program by SUMO's state loader.
        for tls,state in snapshot['frame']['signals'].items():
            if traci.trafficlight.getRedYellowGreenState(tls)!=state:
                traci.trafficlight.setRedYellowGreenState(tls,state)
        initial=frame()
        initial_match=numeric_close(initial,{k:v for k,v in snapshot['frame'].items() if k!='command_index'})
        removed=[]
        if spec['variant']=='remove_active_surroundings':
            for vehicle in traci.vehicle.getIDList():
                if vehicle not in spec['pair']:
                    traci.vehicle.remove(vehicle)
                    removed.append(vehicle)
        commands=archive['commands'][snapshot['command_index']:]
        index=0
        expected={f['time_s']:f for f in archive['frames']}
        while traci.simulation.getTime()<spec['replay_end']:
            current=traci.simulation.getTime()
            while index<len(commands) and commands[index]['time_s']<=current:
                command=commands[index]
                getattr(traci.trafficlight,command['method'])(*command['args'],**command['kwargs'])
                index+=1
            traci.simulationStep()
            end_index=expected[traci.simulation.getTime()]['command_index']-snapshot['command_index']
            while index<end_index:
                command=commands[index]
                getattr(traci.trafficlight,command['method'])(*command['args'],**command['kwargs'])
                index+=1
            frames.append(frame())
    finally:
        traci.close()
    expected={f['time_s']:f for f in archive['frames']}
    differences=[]
    for actual in frames:
        reference={k:v for k,v in expected[actual['time_s']].items() if k!='command_index'}
        fields=[key for key in reference if not numeric_close(actual.get(key),reference[key])]
        if fields:
            changed_vehicles=[v for v in set(actual['vehicles'])|set(reference['vehicles'])
                              if not numeric_close(actual['vehicles'].get(v),reference['vehicles'].get(v))]
            differences.append(dict(time_s=actual['time_s'],fields=fields,changed_vehicles=sorted(changed_vehicles)[:20]))
    collisions=[dict(time_s=f['time_s'],**c) for f in frames for c in f['collisions']]
    target=[c for c in collisions if {c['collider'],c['victim']}==set(spec['pair'])]
    report=dict(variant=spec['variant'],snapshot_time=spec['snapshot_time'],initial_state_matches=initial_match,
        initial_frame=initial,
        trajectory_matches=not differences,differences=differences,removed_active_count=len(removed),
        collisions=collisions,target_collisions=target,frames=frames,
        limit='Recorded signal commands bypass policy recomputation. Removal changes surrounding traffic and RNG draw order; future scheduled vehicles are retained.')
    (spec_path.parent/'replay.json').write_text(json.dumps(report,indent=2))
    print('Replay',spec['variant'],spec['snapshot_time'],'initial',initial_match,'trajectory',not differences,'target',len(target),flush=True)
    if spec['variant']=='control' and (not initial_match or differences):
        raise SystemExit(1)


def continue_from_origin():
    """Preserve private driver state by avoiding a save/load boundary."""
    from stable_baselines3 import PPO
    from saarathi.local_env import SharedLocalEnv
    archive=json.loads(Path(spec['capture']).read_text())
    snapshot=next(s for s in archive['snapshots'] if s['time_s']==spec['snapshot_time'])
    env=SharedLocalEnv(hours=(8,9),route_file=spec['routes'],demand_cutoff_s=spec['cutoff'],
        drain_seconds=spec['horizon']-spec['cutoff'],ambulance_priority=spec.get('priority',False),
        tripinfo_file=spec_path.parent/'trips.xml')
    model=PPO.load(spec['model'])
    class BoundaryReached(Exception):
        pass
    base=env.corridor._sim_step
    def stop_at_boundary():
        base()
        if env.corridor.t==spec['snapshot_time']:
            raise BoundaryReached()
    env.corridor._sim_step=stop_at_boundary
    frames,removed=[],[]
    treatment_audit=[]
    try:
        obs,_=env.reset(seed=spec['seed'])
        try:
            while True:
                obs,_,done,truncated,_=env.step(model.predict(obs,deterministic=True)[0])
                if done or truncated:
                    raise RuntimeError('Origin run ended before replay boundary')
        except BoundaryReached:
            pass
        initial=frame()
        reference={k:v for k,v in snapshot['frame'].items() if k!='command_index'}
        initial_match=numeric_close(initial,reference)
        if spec.get('treatment'):
            from lateral_treatments import apply
            treatment_audit=apply(traci,spec['pair'],spec['treatment'])
        if spec['variant']=='remove_active_surroundings':
            for vehicle in traci.vehicle.getIDList():
                if vehicle not in spec['pair']:
                    traci.vehicle.remove(vehicle)
                    removed.append(vehicle)
        commands=archive['commands'][snapshot['command_index']:]
        expected={f['time_s']:f for f in archive['frames']}
        index=0
        while traci.simulation.getTime()<spec['replay_end']:
            while index<len(commands) and commands[index]['time_s']<=traci.simulation.getTime():
                command=commands[index]
                getattr(traci.trafficlight,command['method'])(*command['args'],**command['kwargs'])
                index+=1
            traci.simulationStep()
            end_index=expected[traci.simulation.getTime()]['command_index']-snapshot['command_index']
            while index<end_index:
                command=commands[index]
                getattr(traci.trafficlight,command['method'])(*command['args'],**command['kwargs'])
                index+=1
            frames.append(frame())
    finally:
        env.close()
    differences=[]
    for actual in frames:
        reference={k:v for k,v in expected[actual['time_s']].items() if k!='command_index'}
        fields=[k for k in reference if not numeric_close(actual.get(k),reference[k])]
        if fields:
            differences.append(dict(time_s=actual['time_s'],fields=fields))
    collisions=[dict(time_s=f['time_s'],**c) for f in frames for c in f['collisions']]
    target=[c for c in collisions if {c['collider'],c['victim']}==set(spec['pair'])]
    report=dict(method='in_process_continuation_from_origin',variant=spec['variant'],snapshot_time=spec['snapshot_time'],
        treatment=spec.get('treatment'),treatment_audit=treatment_audit,
        initial_state_matches=initial_match,trajectory_matches=not differences,differences=differences,
        removed_active_count=len(removed),collisions=collisions,target_collisions=target,frames=frames,
        limit='Same-seed origin run preserves private driver state. Recorded signal commands used after boundary; removal variants change context and RNG consumption; future scheduled vehicles retained.')
    (spec_path.parent/'replay.json').write_text(json.dumps(report,indent=2))
    print('Continuation',spec['area'],spec['variant'],spec['snapshot_time'],'initial',initial_match,
          'trajectory',not differences,'target',len(target),flush=True)
    if not initial_match or (spec['variant']=='control' and differences):
        raise SystemExit(1)


if __name__=='__main__':
    if mode=='capture':
        capture()
    elif mode=='replay':
        replay()
    elif mode=='continue':
        continue_from_origin()
    else:
        raise ValueError(mode)
