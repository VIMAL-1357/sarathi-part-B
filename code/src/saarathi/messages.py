"""Measured releases over explicitly configured adjacent signal edges.

Each vehicle contributes once when it enters a corridor edge from its
upstream junction. Departures inserted directly on the edge are excluded.
ETA is a speed-based estimate, not a prediction of downstream queue delay.
"""
import traci

from .controllers import NeighborMessage
from .pcu import vehicle_pcu
from .config import HALT_SPEED


class ReleaseMessages:
    def __init__(self, links, net, ttl_s=60.0, window_s=5.0, paths=()):
        self.path_messages = PathReleaseMessages(paths, net) if paths else None
        self.links = list(links)
        self.ttl_s, self.window_s = ttl_s, window_s
        self.previous = {}
        self.releases = {}
        self.total_released_pcu = 0.0
        self.time = 0.0
        for link in self.links:
            edge = net.getEdge(link['edge'])
            if edge.getFromNode().getID() != link['from'] or edge.getToNode().getID() != link['to']:
                raise ValueError(f'Corridor edge endpoints do not match {link}')

    def step(self, t):
        if self.path_messages:
            self.path_messages.step(t)
        self.time = t
        current = {v: traci.vehicle.getRoadID(v) for v in traci.vehicle.getIDList()}
        for link in self.links:
            edge, source = link['edge'], link['from']
            for v in traci.edge.getLastStepVehicleIDs(edge):
                old = self.previous.get(v)
                if old and old != edge and old.startswith(f':{source}_'):
                    pcu = vehicle_pcu(v)
                    self.releases[(edge, v)] = (t, pcu)
                    self.total_released_pcu += pcu
        self.previous = current
        self.releases = {key: value for key, value in self.releases.items()
                         if t - value[0] <= min(self.ttl_s, self.window_s)
                         and current.get(key[1]) == key[0]}

    def for_signal(self, tls, t):
        out = []
        for link in self.links:
            if link['to'] != tls:
                continue
            edge = link['edge']
            events = [(v, sent, pcu) for (e, v), (sent, pcu) in self.releases.items()
                      if e == edge and t - sent <= min(self.ttl_s, self.window_s)]
            if not events:
                continue
            groups = {}
            for v, _, pcu in events:
                if traci.vehicle.getSpeed(v) < HALT_SPEED:
                    continue  # already represented in local queue pressure
                route = traci.vehicle.getRoute(v)
                next_index = traci.vehicle.getRouteIndex(v) + 1
                if next_index >= len(route):
                    continue
                lane = traci.vehicle.getLaneID(v)
                distance = max(0., traci.lane.getLength(lane) - traci.vehicle.getLanePosition(v))
                groups.setdefault(route[next_index], []).append((v, distance / max(traci.vehicle.getSpeed(v), 1.), pcu))
            for outgoing, etas in groups.items():
                total = sum(pcu for _, _, pcu in etas)
                sent = max(sent for v, sent, _ in events if any(v == x[0] for x in etas))
                out.append(NeighborMessage(total, sum(eta * p for _, eta, p in etas) / total,
                           any(traci.vehicle.getVehicleClass(v) == 'emergency' for v, _, _ in etas),
                           t - sent, edge, sent, outgoing))
        if self.path_messages:
            out.extend(self.path_messages.for_signal(tls, t))
        return out


class PathReleaseMessages:
    """Track measured releases over an explicit multi-edge path.

    TTL is twice the path's free-flow time, with a 120-second minimum.
    It is a provisional bound: congestion can legitimately exceed it.
    """
    def __init__(self, paths, net):
        self.paths = []
        self.previous = {}
        self.tracked = {}
        self.released_pcu = 0.0
        self.released_vehicles = 0
        for path in paths:
            edges = [net.getEdge(e) for e in path['edges']]
            if not edges or edges[0].getFromNode().getID() != path['from_node'] or edges[-1].getToNode().getID() != path['to_node']:
                raise ValueError('Invalid communication path endpoints')
            for a, b in zip(edges, edges[1:]):
                if b not in a.getOutgoing():
                    raise ValueError('Disconnected communication path')
            ttl = max(120., 2 * sum(e.getLength() / e.getSpeed() for e in edges))
            self.paths.append((path, edges, ttl))

    def step(self, t):
        current = {v: traci.vehicle.getRoadID(v) for v in traci.vehicle.getIDList()}
        for index, (path, edges, ttl) in enumerate(self.paths):
            for v in traci.edge.getLastStepVehicleIDs(path['edges'][0]):
                if self.previous.get(v, '').startswith(':' + path['from_node'] + '_'):
                    self.tracked[(index, v)] = (t, vehicle_pcu(v))
                    self.released_pcu += vehicle_pcu(v)
                    self.released_vehicles += 1
        self.previous = current
        for key, (sent, pcu) in list(self.tracked.items()):
            index, v = key
            path, edges, ttl = self.paths[index]
            road = current.get(v)
            if road is None or t - sent > ttl:
                del self.tracked[key]
                continue
            if road.startswith(':'):
                nodes = {e.getToNode().getID() for e in edges[:-1]}
                if not any(road.startswith(':' + node + '_') for node in nodes):
                    del self.tracked[key]
                continue
            route = traci.vehicle.getRoute(v)
            ri = traci.vehicle.getRouteIndex(v)
            if road not in path['edges']:
                del self.tracked[key]
                continue
            remaining = path['edges'][path['edges'].index(road):]
            if tuple(route[ri:ri + len(remaining)]) != tuple(remaining):
                del self.tracked[key]  # diverted or rerouted away from the receiver

    def for_signal(self, tls, t):
        out = []
        for (index, v), (sent, pcu) in self.tracked.items():
            path, edges, ttl = self.paths[index]
            road = self.previous.get(v)
            if path['to'] != tls or road not in path['edges'] or t - sent > ttl:
                continue
            i = path['edges'].index(road)
            lane = traci.vehicle.getLaneID(v)
            remaining = max(0., traci.lane.getLength(lane) - traci.vehicle.getLanePosition(v))
            eta = remaining / max(traci.vehicle.getSpeed(v), 1.)
            eta += sum(e.getLength() / e.getSpeed() for e in edges[i + 1:])
            # At the final stopped approach this load is already in local queues.
            if i == len(edges) - 1 and traci.vehicle.getSpeed(v) < HALT_SPEED:
                continue
            route = traci.vehicle.getRoute(v)
            next_index = traci.vehicle.getRouteIndex(v) + len(edges) - i
            outgoing = route[next_index] if next_index < len(route) else None
            message = NeighborMessage(pcu, eta,
                traci.vehicle.getVehicleClass(v) == 'emergency', t - sent,
                path['edges'][-1], sent, outgoing)
            message.ttl_s = ttl
            out.append(message)
        return out
