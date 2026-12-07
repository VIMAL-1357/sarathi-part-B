"""Controlled SUMO path tracking check; no demand or signal performance claims."""
from pathlib import Path
import json
import sys
import shutil
import tempfile
import yaml
import sumolib
import traci

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from saarathi.messages import PathReleaseMessages


def main():
    folder = Path('scenarios/old_airport_road').resolve()
    paths = yaml.safe_load((folder / 'corridor.yaml').read_text())['network']['communication_paths']
    net = sumolib.net.readNet(str(folder / 'corridor.net.xml'))
    path = paths[0]
    first, last = net.getEdge(path['edges'][0]), net.getEdge(path['edges'][-1])
    incoming = next(e for e in first.getIncoming() if e.allows('passenger')
                    and any(c.getFromLane().allows('passenger') and c.getToLane().allows('passenger')
                            for c in e.getOutgoing()[first]))
    outgoing = next(e for e in last.getOutgoing() if e.allows('passenger'))
    with tempfile.TemporaryDirectory() as temp:
        empty = Path(temp) / 'empty.rou.xml'
        empty.write_text('<routes/>')
        binary = shutil.which('sumo', path=str(Path(sys.executable).parent))
        traci.start([binary, '-n', str(folder / 'corridor.net.xml'),
                     '--route-files', str(empty), '--no-step-log', '--seed', '101'])
        samples = []
        try:
            traci.route.add('path_check', [incoming.getID(), *path['edges'], outgoing.getID()])
            traci.vehicle.add('probe', 'path_check')
            manager = PathReleaseMessages(paths, net)
            # Only one vehicle exists. Open all links to isolate path tracking
            # from controller timing; this is not a valid traffic-control plan.
            for tls in (path['from'], path['to']):
                traci.trafficlight.setRedYellowGreenState(tls, 'G' * len(traci.trafficlight.getRedYellowGreenState(tls)))
            for _ in range(300):
                traci.simulationStep()
                t = traci.simulation.getTime()
                manager.step(t)
                messages = manager.for_signal(path['to'], t)
                if messages:
                    samples.append(dict(time=t, road=traci.vehicle.getRoadID('probe'),
                                        eta_s=messages[0].eta_s, age_s=messages[0].age_s))
            assert samples, 'No releases detected'
            assert len({s['road'] for s in samples}) > 1, 'Probe was not tracked across edges'
            assert not manager.tracked, 'Probe was not removed after leaving path'
            result = dict(samples=len(samples), tracked_edges=len({s['road'] for s in samples}),
                          first=samples[0], last=samples[-1], expired_or_arrived_cleanup=True)
            print(json.dumps(result))
        finally:
            traci.close()


if __name__ == '__main__':
    main()
