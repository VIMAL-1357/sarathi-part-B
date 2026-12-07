"""Reduced-pair sensitivity probes; these are not full-traffic replays."""
import copy
import json
import math
import os
from pathlib import Path
import shutil
import sys
import uuid
import xml.etree.ElementTree as ET

os.environ['LIBSUMO_AS_TRACI']='quiet'
import traci

ROOT=Path(__file__).resolve().parent


def main():
    source=Path(sys.argv[1]).resolve()
    folder=ROOT/'experiments/results/current_pair_probes'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    reports=[]
    for case_id in ('001_collision_trace_old_airport_road','003_collision_trace_trinity'):
        case=source/case_id
        spec=json.loads((case/'spec.json').read_text())
        event=json.loads((case/'collisions.json').read_text())['events'][0]
        routes_root=ET.parse(spec['routes']).getroot()
        scenario=ROOT/'scenarios'/spec['area']
        binary=shutil.which('sumo',path=str(Path(sys.executable).parent)) or shutil.which('sumo')
        for lead in (4,8):
            snapshots=[h for h in event['history'] if h['time_s']<=event['time_s']-lead
                       and all(s and not s['road'].startswith(':') for s in h['vehicles'].values())]
            if not snapshots:
                reports.append(dict(case=case_id,lead=lead,exercised=False,reason='No external-road pair snapshot'))
                continue
            snapshot=snapshots[-1]
            for dt in (1.,.1):
                out=folder/f'{spec["area"]}_lead{lead}_dt{dt}'
                out.mkdir()
                route=ET.Element('routes')
                for i,(vehicle,state) in enumerate(snapshot['vehicles'].items()):
                    original=next(v for v in routes_root.findall('vehicle') if v.get('id')==vehicle)
                    edges=original.find('route').get('edges').split()
                    edges=edges[edges.index(state['road']):]
                    element=ET.SubElement(route,'vehicle',id=vehicle,type=original.get('type'),depart='0',
                                          departLane=state['lane'].rsplit('_',1)[1],departPos=str(i*30),departSpeed='0')
                    ET.SubElement(element,'route',edges=' '.join(edges))
                ET.ElementTree(route).write(out/'routes.xml')
                events,frames=[],[]
                traci.start([binary,'-c',str(scenario/'corridor.sumocfg'),'--route-files',str(out/'routes.xml'),
                             '--seed',str(spec['seed']),'--step-length',str(dt),'--no-step-log'])
                try:
                    traci.simulationStep()
                    if set(traci.vehicle.getIDList())!=set(snapshot['vehicles']):
                        raise RuntimeError('Both probe vehicles must insert before initializing poses')
                    for vehicle,state in snapshot['vehicles'].items():
                        traci.vehicle.moveToXY(vehicle,state['road'],int(state['lane'].rsplit('_',1)[1]),
                            state['xy'][0],state['xy'][1],angle=state['angle'],keepRoute=2)
                        traci.vehicle.setPreviousSpeed(vehicle,state['speed'])
                    initialized={v:dict(xy=traci.vehicle.getPosition(v),speed=traci.vehicle.getSpeed(v)) for v in traci.vehicle.getIDList()}
                    start=traci.simulation.getTime()
                    while traci.simulation.getTime()-start<20 and traci.simulation.getMinExpectedNumber():
                        source_time=snapshot['time_s']+traci.simulation.getTime()-start
                        available=[h for h in event['history'] if h['time_s']<=source_time]
                        frame=available[-1] if available else snapshot
                        for tls,state in frame['signals_after'].items():
                            traci.trafficlight.setRedYellowGreenState(tls,state['state'])
                        traci.simulationStep()
                        elapsed=traci.simulation.getTime()-start
                        for c in traci.simulation.getCollisions():
                            events.append(dict(elapsed_s=elapsed,collider=c.collider,victim=c.victim,lane=c.lane))
                        frames.append(dict(elapsed_s=elapsed,vehicles={v:dict(lane=traci.vehicle.getLaneID(v),
                            position=traci.vehicle.getLanePosition(v),xy=traci.vehicle.getPosition(v),speed=traci.vehicle.getSpeed(v))
                            for v in traci.vehicle.getIDList()}))
                finally:
                    traci.close()
                report=dict(case=case_id,area=spec['area'],lead=lead,dt=dt,exercised=True,
                    source_collision_time_s=event['time_s'],snapshot_time_s=snapshot['time_s'],
                    initialized=initialized,collision_pairs=len({(e['collider'],e['victim'],e['lane']) for e in events}),
                    events=events,frames=frames)
                (out/'result.json').write_text(json.dumps(report,indent=2))
                reports.append({k:v for k,v in report.items() if k not in ('frames','events','initialized')})
    (folder/'summary.json').write_text(json.dumps(dict(reports=reports,
        limitation='Surrounding traffic and exact random driving state removed; poses and initial speed imposed once. Signals replay recorded states then hold the final recorded state. Step-size sensitivity is not a calibrated fix.'),indent=2))
    print('Pair probes:',folder/'summary.json',flush=True)
    print(reports,flush=True)


if __name__=='__main__':
    main()
