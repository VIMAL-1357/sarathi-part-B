"""Propose nearest directly neighboring configured signals from SUMO topology."""
import argparse
import json
from pathlib import Path
import sumolib
import yaml


def discover(folder):
    config = yaml.safe_load((folder / 'corridor.yaml').read_text())
    net = sumolib.net.readNet(str(folder / 'corridor.net.xml'))
    tls = {t.getID(): t for t in net.getTrafficLights()}
    signals = list(map(str, config['network']['signals'].values()))
    nodes = {s: {c[0].getEdge().getToNode().getID() for c in tls[s].getConnections()} for s in signals}
    all_nodes = set().union(*nodes.values())
    proposals = []
    for destination in signals:
        best = None
        for source in signals:
            if source == destination:
                continue
            starts = {c[1].getEdge() for c in tls[source].getConnections()}
            ends = {c[0].getEdge() for c in tls[destination].getConnections()}
            for a in starts:
                for b in ends:
                    path, cost = net.getShortestPath(a, b, vClass='passenger', maxCost=2500)
                    if not path or any(e.getToNode().getID() in all_nodes for e in path[:-1]):
                        continue
                    if any(not e.allows(v) for e in path for v in ('passenger','motorcycle','bus')):
                        continue
                    if any(not any(c.getFromLane().allows(v) and c.getToLane().allows(v)
                                   for c in first.getOutgoing()[second])
                           for first, second in zip(path, path[1:]) for v in ('passenger','motorcycle','bus')):
                        continue
                    if best is None or cost < best[0]:
                        best = cost, dict(source=source, destination=destination,
                            from_node=path[0].getFromNode().getID(), to_node=path[-1].getToNode().getID(),
                            edges=[e.getID() for e in path], distance_m=cost)
        if best:
            proposals.append(best[1])
    return proposals


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('area')
    args = ap.parse_args()
    print(json.dumps(discover(Path('scenarios') / args.area), indent=2))
