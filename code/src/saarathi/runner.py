"""Run a scenario under a chosen controller and collect safety/trip metrics."""
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import deque

import traci

from .config import SCENARIO, SCENARIO_DIR, RESULTS_DIR, STEP_LENGTH_S, HALT_SPEED
from .controllers import MessageAwareMaxPressure, NeighborMessage, load_controller
from .pcu import vehicle_pcu
from .messages import ReleaseMessages

FRONT_ROW_M = 8.0        # stop-line zone for the filtering check
SAMPLE_EVERY_S = 10
# ponytail: replay keeps minutes 5-15 at 1 Hz (~5 MB JSON); widen once it is streamed/binary.
REPLAY_FROM_S, REPLAY_TO_S = 300, 900
_SUB = (traci.constants.VAR_POSITION, traci.constants.VAR_ANGLE, traci.constants.VAR_SPEED)


class Replay:
    """Vehicle positions + signal states for the browser replay, and a full-run queue series."""

    def __init__(self, path: Path, tls_ids):
        import sumolib
        net = sumolib.net.readNet(str(SCENARIO_DIR / 'corridor.net.xml'))
        r = lambda p: [round(p[0], 1), round(p[1], 1)]
        self.path, self.tls_ids = path, tls_ids
        self.out = {
            'from': REPLAY_FROM_S, 'to': REPLAY_TO_S, 'types': [], 'vtype': [],
            'roads': [{'pts': [r(p) for p in e.getShape()], 'lanes': e.getLaneNumber(), 'name': e.getName()}
                      for e in net.getEdges()],
            'nodes': [[r(p) for p in n.getShape()] for n in net.getNodes() if len(n.getShape()) > 2],
            'tls': [], 'approaches': [], 'frames': [],
            'series': {'t': [], 'queue': [], 'running': [], 'arrived': []}}
        self.lanes = []      # per approach: incoming lanes, for halting counts
        for tls in tls_ids:
            by = {}
            for i, link in enumerate(traci.trafficlight.getControlledLinks(tls)):
                if link:
                    a = by.setdefault(traci.lane.getEdgeID(link[0][0]), {'links': [], 'lanes': set()})
                    a['links'].append(i)
                    a['lanes'].add(link[0][0])
            node = None
            for edge, a in by.items():
                e = net.getEdge(edge)
                (x0, y0), (x1, y1) = e.getShape()[-2:]
                node = node or e.getToNode().getCoord()
                self.out['approaches'].append({'tls': tls, 'name': e.getName(), 'links': a['links'],
                                               'pos': r((x1, y1)), 'dir': r((x1 - x0, y1 - y0))})
                self.lanes.append(sorted(a['lanes']))
            self.out['tls'].append({'id': tls, 'pos': r(node) if node else None})
        self.vid, self.arrived = {}, 0

    def _track(self, ids):
        types = self.out['types']
        for v in ids:
            t = traci.vehicle.getTypeID(v)
            if not any(x['id'] == t for x in types):
                types.append({'id': t, 'len': traci.vehicletype.getLength(t),
                              'wid': traci.vehicletype.getWidth(t)})
            self.vid[v] = len(self.out['vtype'])
            self.out['vtype'].append(next(i for i, x in enumerate(types) if x['id'] == t))
            traci.vehicle.subscribe(v, _SUB)

    def step(self, t: float) -> None:
        self.arrived += traci.simulation.getArrivedNumber()
        sec = int(round(t))
        if sec == REPLAY_FROM_S:
            self._track(traci.vehicle.getIDList())
        elif REPLAY_FROM_S < sec < REPLAY_TO_S:
            self._track(traci.simulation.getDepartedIDList())
        if REPLAY_FROM_S <= sec < REPLAY_TO_S:
            P, A, S = _SUB
            flat = []
            for v, d in traci.vehicle.getAllSubscriptionResults().items():
                if v in self.vid and P in d:
                    x, y = d[P]
                    flat += [self.vid[v], round(x * 10), round(y * 10), round(d[A]), round(d[S] * 10)]
            self.out['frames'].append({'v': flat, 's': [traci.trafficlight.getRedYellowGreenState(x)
                                                        for x in self.tls_ids]})
        elif sec == REPLAY_TO_S:
            for v in traci.vehicle.getIDList():
                if v in self.vid:
                    traci.vehicle.unsubscribe(v)
        if sec % SAMPLE_EVERY_S == 0:
            s = self.out['series']
            s['t'].append(sec)
            s['queue'].append([sum(traci.lane.getLastStepHaltingNumber(l) for l in ls) for ls in self.lanes])
            s['running'].append(traci.vehicle.getIDCount())
            s['arrived'].append(self.arrived)

    def save(self) -> None:
        import json
        self.path.write_text(json.dumps(self.out, separators=(',', ':')))


def run(controller: str, sim_seconds: int, seed: int = 0, gui: bool = False,
        label: str | None = None, profile: str | None = None, routes=None,
        replay: Path | None = None, collision_trace_nodes=(), ambulance_priority=False,
        collect_emergency=False, classic_lanes=False) -> dict:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    label = label or f'{controller}_s{seed}'
    tripinfo = RESULTS_DIR / f'tripinfo_{label}.xml'

    name = 'sumo-gui' if gui else 'sumo'
    # pip-installed sumo lives next to the interpreter even when .venv/bin is not on PATH
    binary = shutil.which(name) or shutil.which(name, path=str(Path(sys.executable).parent))
    if not binary:
        raise FileNotFoundError(f'{name} not found on PATH or in {Path(sys.executable).parent}')
    extra = ['--route-files', str(routes)] if routes else []
    if profile:
        vtypes = SCENARIO_DIR / f'vtypes_{profile}.add.xml'
        if not vtypes.exists():
            raise FileNotFoundError(f'{vtypes} missing: rebuild the scenario')
        extra += ['--additional-files', str(vtypes)]
    if profile == 'lane_disciplined' or classic_lanes:
        # Classic lane model: under the sublane model queued vehicles stall mid-lane-change
        # (+-0.7 m off centre) and leave a gap bikes filter through, even with lcSublane 0 (F1).
        extra += ['--lateral-resolution', '-1']   # -1 = off; 0 crashes SUMO 1.27
    traci.start([binary, '-c', str(SCENARIO_DIR / 'corridor.sumocfg'), *extra,
                 '--tripinfo-output', str(tripinfo),
                 '--tripinfo-output.write-unfinished', 'true',
                 '--seed', str(seed),
                 '--device.emissions.probability', '1',   # CO2/fuel in tripinfo (HBEFA default classes)
                 '--no-warnings',
                 '--quit-on-end'])
    safety = {'collisions': 0, 'teleports': 0, 'emergency_stops': 0}
    crashed = set()   # with collision.action=warn an overlap is re-reported every step
    collision_details = []
    unfinished = 0
    front = {'bike': 0, 'all': 0, 'q_bike': 0, 'q_all': 0}
    try:
        tls_ids = list(traci.trafficlight.getIDList())
        cls = load_controller(controller)
        import sumolib
        net = sumolib.net.readNet(str(SCENARIO_DIR / 'corridor.net.xml'))
        messages = ReleaseMessages(SCENARIO.corridor_links, net,
                                   paths=SCENARIO.network.get('communication_paths', []))
        trace_edges = set()
        for node_id in collision_trace_nodes:
            node = net.getNode(node_id)
            trace_edges.update(e.getID() for e in node.getIncoming() + node.getOutgoing())
            trace_edges.update(e for e in traci.edge.getIDList() if e.startswith(':' + node_id + '_'))
        trace_history = deque(maxlen=15)

        def provider_for(tls):
            def get_message(t):
                return messages.for_signal(tls, t)
            return get_message

        ctrls = [cls(tls, message_provider=provider_for(tls))
                 if issubclass(cls, MessageAwareMaxPressure) else cls(tls)
                 for tls in tls_ids]
        from .emergency import EmergencyPriority
        priority = EmergencyPriority()
        emergency_series = []
        emergency_lanes = {l[0][0] for tls in tls_ids for l in traci.trafficlight.getControlledLinks(tls) if l}
        rec = Replay(replay, tls_ids) if replay else None
        seep = Seepage(tls_ids)
        t = 0.0
        while traci.simulation.getMinExpectedNumber() > 0 and t < sim_seconds:
            traci.simulationStep()
            t += STEP_LENGTH_S
            messages.step(t)
            if trace_edges:
                ids = {v for edge in trace_edges for v in traci.edge.getLastStepVehicleIDs(edge)}
                snapshots = {v: dict(road=traci.vehicle.getRoadID(v),
                    lane=traci.vehicle.getLaneID(v), position=traci.vehicle.getLanePosition(v),
                    lateral_position=traci.vehicle.getLateralLanePosition(v),
                    xy=traci.vehicle.getPosition(v), angle=traci.vehicle.getAngle(v),
                    speed=traci.vehicle.getSpeed(v), length=traci.vehicle.getLength(v),
                    width=traci.vehicle.getWidth(v), type=traci.vehicle.getTypeID(v)) for v in ids}
                trace_history.append((t, snapshots))
            # Teleport/emergency counters are per-step events; collisions are
            # counted once per (collider, victim) pair. On-junction ones are
            # SUMO's optional shape-overlap check, reported separately.
            for c in traci.simulation.getCollisions():
                key = (c.collider, c.victim, c.lane.startswith(':'))
                if key not in crashed:
                    crashed.add(key)
                    collision_details.append({
                        'time_s': t, 'collider': c.collider, 'victim': c.victim,
                        'lane': c.lane, 'position_m': c.pos,
                        'history': [dict(time_s=at, vehicles={v: data.get(v)
                            for v in (c.collider, c.victim)}) for at, data in trace_history],
                        'signals': {tls: traci.trafficlight.getRedYellowGreenState(tls)
                                    for tls in tls_ids},
                        'vehicle_edges': {
                            vid: {'road': traci.vehicle.getRoadID(vid),
                                  'route': traci.vehicle.getRoute(vid)}
                            for vid in (c.collider, c.victim)
                            if vid in traci.vehicle.getIDList()
                        },
                    })
            safety['teleports'] += traci.simulation.getStartingTeleportNumber()
            if hasattr(traci.simulation, 'getEmergencyStoppingVehiclesNumber'):
                safety['emergency_stops'] += (
                    traci.simulation.getEmergencyStoppingVehiclesNumber())
            if ambulance_priority:
                priority.update(t)
            for c in ctrls:
                if not ambulance_priority or not priority.step(c, t, STEP_LENGTH_S):
                    c.step(t, STEP_LENGTH_S)
            if collect_emergency:
                from .pcu import lane_queue_pcu
                emergency_series.append(dict(time_s=t, queue_pcu=sum(lane_queue_pcu(l) for l in emergency_lanes)))
            seep.step()
            if int(t) % SAMPLE_EVERY_S == 0:
                _sample_front_row(tls_ids, front)
            if rec:
                rec.step(t)
        unfinished = traci.simulation.getMinExpectedNumber()
        if rec:
            rec.save()
        safety['junction_collisions'] = sum(j for *_, j in crashed)
        safety['collisions'] = len(crashed) - safety['junction_collisions']
    finally:
        traci.close()
    m = parse_tripinfo(tripinfo) | safety | {'unfinished_vehicles': unfinished,
                                               'seepage_events': seep.events,
                                               'collision_details': collision_details}
    bikes = m['bike_share'] * m['vehicles']
    m['seepage_per_bike'] = seep.events / bikes if bikes else 0.0
    # exposure-normalised: congestion alone raises events/bike (longer queues to pass)
    m['seepage_rate'] = seep.events / seep.exposure if seep.exposure else 0.0
    # never-inserted vehicles have no tripinfo record, so they are invisible to delay_s
    m['insertion_backlog'] = max(0, unfinished - (m['vehicles'] - m['completed_trips']))
    m['front_row_bike_share'] = front['bike'] / front['all'] if front['all'] else 0.0
    m['queue_bike_share'] = front['q_bike'] / front['q_all'] if front['q_all'] else 0.0
    # seepage index: >1 means bikes are over-represented at the stop line vs their own queue
    m['seepage_index'] = m['front_row_bike_share'] / m['queue_bike_share'] if m['queue_bike_share'] else 0.0
    if messages.path_messages:
        m['path_released_vehicles'] = messages.path_messages.released_vehicles
        m['path_released_pcu'] = messages.path_messages.released_pcu
    if collect_emergency:
        m['queue_series'] = emergency_series
        m['priority_requests'] = priority.requests
    return m


class Seepage:
    """Count seepage events: a bike moving past a halted non-bike on a signal approach.

    Same event definition as the field/sim seepage literature (filtering
    between queued vehicles), so counts are comparable across vType settings.
    """

    def __init__(self, tls_ids):
        self.edges = sorted({traci.lane.getEdgeID(l[0][0]) for tls in tls_ids
                             for l in traci.trafficlight.getControlledLinks(tls) if l})
        self.ahead = {}      # bike -> ((edge, lane), halted same-lane non-bikes ahead)
        self.events = 0
        self.exposure = 0    # bike-steps spent behind a halted same-lane vehicle

    def step(self) -> None:
        now = {}
        for e in self.edges:
            vs = traci.edge.getLastStepVehicleIDs(e)
            if len(vs) < 2:
                continue
            pos = {v: traci.vehicle.getLanePosition(v) for v in vs}
            lane = {v: traci.vehicle.getLaneIndex(v) for v in vs}
            bike = {v for v in vs if traci.vehicle.getTypeID(v) == 'bike'}
            halted = {v for v in vs if v not in bike and traci.vehicle.getSpeed(v) < HALT_SPEED}
            for b in bike:
                # same lane only: overtaking a queue from a free adjacent lane is not filtering
                ahead = {v for v in halted if pos[v] > pos[b] and lane[v] == lane[b]}
                prev = self.ahead.get(b)
                if prev and prev[0] == (e, lane[b]):
                    # passed = was ahead, is now behind, still halted, and the bike
                    # never left the lane (a lane-change overtake is not filtering)
                    self.events += sum(v in halted and lane[v] == lane[b] and pos[v] < pos[b] for v in prev[1])
                self.exposure += bool(ahead)
                now[b] = ((e, lane[b]), ahead)
        self.ahead = now


def _sample_front_row(tls_ids, front) -> None:
    """Who is stopped at the stop line on red approaches, vs the whole queue.

    Compared with the bike share of all halted vehicles (not modal share):
    short vehicles pack more per metre, so front-row share > modal share even
    with filtering switched off. Seepage itself is counted by ``Seepage``.
    """
    for tls in tls_ids:
        state = traci.trafficlight.getRedYellowGreenState(tls)
        red = {link[0][0] for i, link in
               enumerate(traci.trafficlight.getControlledLinks(tls))
               if link and state[i] in 'rs'}
        for lane in red:
            stop = traci.lane.getLength(lane) - FRONT_ROW_M
            for v in traci.lane.getLastStepVehicleIDs(lane):
                if traci.vehicle.getSpeed(v) >= HALT_SPEED:
                    continue
                bike = traci.vehicle.getTypeID(v) == 'bike'
                # whole-queue baseline: short vehicles pack more per metre, so
                # front-row share vs modal share is >1 even with no filtering
                front['q_all'] += 1
                front['q_bike'] += bike
                if traci.vehicle.getLanePosition(v) >= stop:
                    front['all'] += 1
                    front['bike'] += bike


def parse_tripinfo(path: Path) -> dict:
    root = ET.parse(path).getroot()
    trips = root.findall('tripinfo')
    n = len(trips)
    if n == 0:
        return {
            'vehicles': 0,
            'completed_trips': 0,
            'depart_delay_s': 0.0,
            'delay_incl_depart_s': 0.0,
            'stops_per_veh': 0.0,
            'delay_s': 0.0,
            'travel_time_s': 0.0,
            'waiting_s': 0.0,
            'bike_share': 0.0,
        }
    mean = lambda attr: sum(float(x.get(attr)) for x in trips) / n
    loss = sorted(float(x.get('timeLoss')) for x in trips)
    by = {}
    for x in trips:
        by.setdefault(x.get('vType'), []).append(float(x.get('timeLoss')))
    em = [e for e in (x.find('emissions') for x in trips) if e is not None]
    return {
        'delay_p95_s': loss[min(n - 1, int(0.95 * n))],
        'delay_by_class': {k: sum(v) / len(v) for k, v in by.items()},
        'co2_kg': sum(float(e.get('CO2_abs', 0)) for e in em) / 1e6,      # mg -> kg
        'fuel_l': sum(float(e.get('fuel_abs', 0)) for e in em) / 745e3,   # mg -> litres, petrol density

        'vehicles': n,
        # unfinished vehicles are written with delay truncated at sim end, so
        # delay_s under-states gridlock: read it beside completed_trips.
        'completed_trips': sum(float(x.get('arrival')) >= 0 for x in trips),
        'depart_delay_s': mean('departDelay'),
        'delay_incl_depart_s': mean('timeLoss') + mean('departDelay'),
        'stops_per_veh': mean('waitingCount'),
        'delay_s': mean('timeLoss'),
        'travel_time_s': mean('duration'),
        'waiting_s': mean('waitingTime'),
        'bike_share': sum(x.get('vType') == 'bike' for x in trips) / n,
    }
