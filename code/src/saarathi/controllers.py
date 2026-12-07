"""Signal controllers: safety shell, fixed-time, actuated and max-pressure.

The SafetyShell is the non-negotiable layer: ANY controller (rule-based or RL)
can only *request* a green phase; the shell enforces min/max green, yellow and
all-red clearance. These timing constraints do not guarantee collision-free
vehicle behavior or validate the network geometry.
"""
import traci
import math
from numbers import Integral

from .config import (MIN_GREEN_S, MAX_GREEN_S, YELLOW_S, ALL_RED_S,
                     DECISION_INTERVAL_S, SCENARIO)
from .pcu import lane_queue_pcu, vehicle_pcu
from .config import HALT_SPEED


class SafetyShell:
    """Wraps one traffic light. Exposes green phases; executes safe switches."""

    def __init__(self, tls_id: str):
        self.tls = tls_id
        logic = traci.trafficlight.getAllProgramLogics(tls_id)[0]
        self.phases = logic.phases
        self.program_id = logic.programID
        # green phases = those with at least one 'G' and no 'y'
        self.greens = [i for i, p in enumerate(self.phases)
                       if 'G' in p.state and 'y' not in p.state]
        if not self.greens or len({len(p.state) for p in self.phases}) != 1:
            raise ValueError(f'{tls_id}: signal program needs green phases with consistent state lengths')
        # yellow phase that follows each green in the program (netconvert layout)
        self.yellow_after = {g: (g + 1) % len(self.phases) for g in self.greens}
        self.n_links = len(self.phases[0].state)
        self.internal_prefixes = {
            link[2].rsplit('_', 2)[0] + '_'
            for group in traci.trafficlight.getControlledLinks(tls_id)
            for link in group if link[2]
        }
        self.clearing_vehicles = set()
        self.clearance_extension_s = 0.0
        self.current_green = self.greens[0]
        self.time_in_green = 0.0
        self._pending = None          # target green during a transition
        self._transition_left = 0.0
        self._stage = None            # 'yellow' | 'allred'
        self.demand_aware_rotation = SCENARIO.data['safety'].get('demand_aware_rotation', False)
        self.rotation_demand = None   # fresh physical-tick demand, or legacy rotation
        traci.trafficlight.setPhase(tls_id, self.current_green)
        traci.trafficlight.setPhaseDuration(tls_id, 10_000)  # we own timing

    # ---- links served by a green phase: [(in_lane, out_lane), ...]
    def served_links(self, green: int):
        state = self.phases[green].state
        links = traci.trafficlight.getControlledLinks(self.tls)
        return [(l[0][0], l[0][1]) for i, l in enumerate(links)
                if l and state[i] in 'Gg']

    def movement_demand(self):
        """Count approaching vehicles by actual next route edge, not pressure.

        Moving vehicles count too; a negative downstream pressure must never
        make a waiting protected movement appear empty.
        """
        counts = {}
        for green in self.greens:
            movements = {}
            for incoming, outgoing in self.served_links(green):
                movements.setdefault(incoming, set()).add(traci.lane.getEdgeID(outgoing))
            count = 0
            for incoming, outgoing in movements.items():
                for vehicle in traci.lane.getLastStepVehicleIDs(incoming):
                    route = traci.vehicle.getRoute(vehicle)
                    index = traci.vehicle.getRouteIndex(vehicle) + 1
                    count += int(index < len(route) and route[index] in outgoing)
            counts[green] = count
        return counts

    def request(self, target_green: int) -> None:
        """Ask to move to target_green. Ignored unless legal right now."""
        if not isinstance(target_green, Integral) or isinstance(target_green, bool) or target_green not in self.greens:
            raise ValueError(f'Invalid green phase {target_green} for {self.tls}')
        self_cycle = self.must_rotate() and (len(self.greens) == 1 or
                                             self.safe_target(self.current_green) == self.current_green)
        if self._pending is not None or (target_green == self.current_green and not self_cycle):
            return
        if self.time_in_green < MIN_GREEN_S:
            return
        self._pending = target_green
        self._stage = 'yellow'
        self._transition_left = YELLOW_S
        # A stored yellow may retain greens shared with its next static phase.
        # Our next phase is independently selected and includes an all-red:
        # give every currently served movement its own yellow warning first.
        yellow = ''.join('y' if c in 'Gg' else 'r' for c in self.phases[self.current_green].state)
        traci.trafficlight.setRedYellowGreenState(self.tls, yellow)
        traci.trafficlight.setPhaseDuration(self.tls, 10_000)

    def must_rotate(self) -> bool:
        return self.time_in_green >= MAX_GREEN_S

    def safe_target(self, requested_green: int) -> int:
        """Return a requested green, forcing rotation at the hard limit.

        A controller may keep requesting the current phase forever.  Once the
        maximum green is reached, turn that hold request into the next legal
        green so every controller, including PPO, remains bounded by the
        safety shell.
        """
        if not self.must_rotate() or requested_green != self.current_green:
            return requested_green
        index = self.greens.index(self.current_green)
        order = self.greens[index + 1:] + self.greens[:index]
        demand = getattr(self, 'rotation_demand', None)
        if demand is not None:
            if set(demand) != set(self.greens) or any(not math.isfinite(v) or v < 0 for v in demand.values()):
                raise ValueError('Rotation demand must cover all greens with finite nonnegative values')
            # Keep cyclic fairness among movements with real demand. A phase
            # with no approaching vehicle need not consume a minimum green.
            for green in order:
                if demand[green] > 0:
                    return green
            if demand[self.current_green] > 0:
                # Still interrupt the current green through full clearance.
                # This never extends one continuous green beyond its limit.
                return self.current_green
        return order[0] if order else self.current_green

    @property
    def is_transitioning(self) -> bool:
        return self._pending is not None

    def step(self, dt: float, vehicle_roads=None) -> None:
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError('Safety-shell time step must be finite and positive')
        if getattr(self, 'demand_aware_rotation', False):
            self.rotation_demand = None
            if (len(self.greens) > 2 and not self.is_transitioning
                    and self.time_in_green + dt >= MAX_GREEN_S):
                self.rotation_demand = self.movement_demand()
        # A long vehicle's front can reach an outgoing edge while its rear
        # remains in the conflict area. Retain it until the whole vehicle exits.
        # All shells in a corridor tick may share the same read-only physical
        # snapshot. Signal requests do not advance or move vehicles. Standalone
        # controllers retain direct reads; no cache survives a simulation tick.
        if vehicle_roads is None:
            vehicle_roads = {v: traci.vehicle.getRoadID(v) for v in traci.vehicle.getIDList()}
        active = set(vehicle_roads)
        self.clearing_vehicles.intersection_update(active)
        prefixes = tuple(self.internal_prefixes)
        for vehicle in active:
            road = vehicle_roads[vehicle]
            if road.startswith(prefixes):
                self.clearing_vehicles.add(vehicle)
            elif vehicle in self.clearing_vehicles:
                if traci.vehicle.getLanePosition(vehicle) >= traci.vehicle.getLength(vehicle) + 1.0:
                    self.clearing_vehicles.remove(vehicle)
        if self._pending is None:
            self.time_in_green += dt
            if self.must_rotate():
                self.request(self.safe_target(self.current_green))
            return
        self._transition_left -= dt
        if self._transition_left > 0:
            return
        if self._stage == 'yellow':
            self._stage = 'allred'
            self._transition_left = ALL_RED_S
            traci.trafficlight.setRedYellowGreenState(self.tls, 'r' * self.n_links)
        else:  # all-red done -> enter target green
            if self.clearing_vehicles:
                self.clearance_extension_s += dt
                return
            self.current_green = self._pending
            self._pending, self._stage = None, None
            self.time_in_green = 0.0
            # setRedYellowGreenState installed a temporary 1-phase override
            # program; restore the base program before selecting the phase.
            traci.trafficlight.setProgram(self.tls, self.program_id)
            traci.trafficlight.setPhase(self.tls, self.current_green)
            traci.trafficlight.setPhaseDuration(self.tls, 10_000)


class FixedTime:
    """Today's signal: rotate greens on a fixed cycle, ignore traffic."""

    def __init__(self, tls_id: str, green_s: float = 30.0):
        self.shell = SafetyShell(tls_id)
        self.green_s = green_s

    def step(self, t: float, dt: float) -> None:
        self.shell.step(dt)
        if self.shell.time_in_green >= self.green_s:
            greens = self.shell.greens
            nxt = greens[(greens.index(self.shell.current_green) + 1) % len(greens)]
            self.shell.request(nxt)


class Actuated:
    """Local gap-based baseline using vehicles detected on served approaches.

    The controller holds the current green while traffic is present.  Once the
    minimum green has elapsed, it changes phase after a short detection gap if
    another phase has demand.  The safety shell still owns every transition.
    """

    def __init__(self, tls_id: str, gap_s: float = 3.0):
        self.shell = SafetyShell(tls_id)
        self.gap_s = gap_s
        self._gap = 0.0
        self._next_decision = 0.0

    def _demand(self, green: int) -> int:
        incoming = {i for i, _ in self.shell.served_links(green)}
        return sum(traci.lane.getLastStepVehicleNumber(lane)
                   for lane in incoming)

    def step(self, t: float, dt: float) -> None:
        self.shell.step(dt)
        if self.shell.is_transitioning:
            self._gap = 0.0
            return

        current_demand = self._demand(self.shell.current_green)
        self._gap = 0.0 if current_demand else self._gap + dt
        if t < self._next_decision:
            return
        self._next_decision = t + DECISION_INTERVAL_S

        scores = {g: self._demand(g) for g in self.shell.greens}
        alternatives = {g: n for g, n in scores.items()
                        if g != self.shell.current_green}
        if not alternatives:
            return
        best_other = max(alternatives, key=alternatives.get)
        should_switch = (
            self.shell.must_rotate()
            or (self._gap >= self.gap_s and alternatives[best_other] > 0)
        )
        if should_switch:
            self.shell.request(best_other)


class MaxPressure:
    """PCU-weighted max-pressure: serve the movement with most waiting pressure.

    The strong classical baseline every learned method must beat.
    """

    def __init__(self, tls_id: str):
        self.shell = SafetyShell(tls_id)
        self._next_decision = 0.0

    def _pressure(self, green: int, t: float = 0.0) -> float:
        movements = {}
        for incoming, outgoing in self.shell.served_links(green):
            movements.setdefault(incoming, set()).add(outgoing)
        pressure = 0.0
        for incoming, outgoing_lanes in movements.items():
            outgoing_edges = {traci.lane.getEdgeID(lane) for lane in outgoing_lanes}
            for vehicle in traci.lane.getLastStepVehicleIDs(incoming):
                if traci.vehicle.getSpeed(vehicle) >= HALT_SPEED:
                    continue
                route = traci.vehicle.getRoute(vehicle)
                index = traci.vehicle.getRouteIndex(vehicle) + 1
                if 0 <= index < len(route) and route[index] in outgoing_edges:
                    pressure += vehicle_pcu(vehicle)
            pressure -= sum(lane_queue_pcu(lane) for lane in outgoing_lanes)
        return pressure

    def step(self, t: float, dt: float) -> None:
        self.shell.step(dt)
        if t < self._next_decision:
            return
        self._next_decision = t + DECISION_INTERVAL_S
        scores = {g: self._pressure(g, t) for g in self.shell.greens}
        best = max(scores, key=scores.get)
        if self.shell.must_rotate() and best == self.shell.current_green:
            others = {g: s for g, s in scores.items() if g != best}
            if others:
                best = max(others, key=others.get)
        self.shell.request(best)


class NeighborMessage:
    """Latest upstream release estimate consumed by one downstream signal."""

    def __init__(self, released_pcu: float = 0.0, eta_s: float = 0.0,
                 ambulance: bool = False, age_s: float = 0.0,
                 edge: str | None = None, sent_at: float = 0.0,
                 outgoing_edge: str | None = None):
        if not all(math.isfinite(float(value)) for value in (released_pcu, eta_s, age_s, sent_at)):
            raise ValueError('Neighbor-message numeric fields must be finite')
        self.released_pcu = max(0.0, float(released_pcu))
        self.eta_s = max(0.0, float(eta_s))
        self.ambulance = bool(ambulance)
        self.age_s = max(0.0, float(age_s))
        self.edge = edge
        self.sent_at = float(sent_at)
        self.outgoing_edge = outgoing_edge


class MessageAwareMaxPressure(MaxPressure):
    """Max-pressure augmented by a fresh upstream platoon estimate.

    Messages are explicit inputs; absent or stale messages reduce to ordinary
    max-pressure. The ETA weighting is a transparent heuristic for now.
    """

    MESSAGE_TTL_S = 60.0
    ARRIVAL_HORIZON_S = None  # default: clearance plus minimum green
    MESSAGE_WEIGHT = 1.0

    def __init__(self, tls_id: str, message_provider=None):
        super().__init__(tls_id)
        self.message_provider = message_provider or (lambda t: None)

    def _pressure(self, green: int, t: float = 0.0) -> float:
        score = super()._pressure(green)
        messages = self.message_provider(t)
        if messages is None:
            return score
        if isinstance(messages, NeighborMessage):
            messages = [messages]
        movements = {(traci.lane.getEdgeID(i), traci.lane.getEdgeID(o))
                     for i, o in self.shell.served_links(green)}
        clearance = 0. if green == self.shell.current_green else (
            max(0., MIN_GREEN_S - self.shell.time_in_green) + YELLOW_S + ALL_RED_S)
        horizon = self.ARRIVAL_HORIZON_S or (clearance + MIN_GREEN_S)
        for message in messages:
            matched = any(i == message.edge and (message.outgoing_edge is None or o == message.outgoing_edge)
                          for i, o in movements)
            if message.age_s <= getattr(message, 'ttl_s', self.MESSAGE_TTL_S) and matched:
                weight = max(0., 1. - message.eta_s / max(horizon, 1.))
                score += self.MESSAGE_WEIGHT * message.released_pcu * weight
        return score


class NetworkProgram:
    """The signal plan stored in the network (BTP-scaled cycle on OSM corridors).

    Touches nothing: SUMO runs the net's own static program, which already
    carries its yellow/all-red. This is the "what the road runs today" baseline.
    """

    def __init__(self, tls_id: str):
        self.tls = tls_id

    def step(self, t: float, dt: float) -> None:
        pass


CONTROLLERS = {
    'program': NetworkProgram,
    'fixed': FixedTime,
    'actuated': Actuated,
    'maxp': MaxPressure,
    'message_maxp': MessageAwareMaxPressure,
}


def load_controller(spec: str):
    """Built-in name, or a user controller as `module:Class` / `path/file.py:Class`.

    A user class is built once per traffic light as Class(tls_id) and gets
    step(t, dt) every simulation step. Wrap phase changes in SafetyShell to
    keep min-green, yellow and all-red guaranteed.
    """
    if spec in CONTROLLERS:
        return CONTROLLERS[spec]
    if ':' not in spec:
        raise ValueError(f"unknown controller {spec!r}: use one of "
                         f"{sorted(CONTROLLERS)} or module:Class")
    import importlib, importlib.util
    from pathlib import Path
    mod_name, cls_name = spec.rsplit(':', 1)
    if mod_name.endswith('.py'):
        path = Path(mod_name).resolve()
        mspec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(mspec)
        mspec.loader.exec_module(module)
    else:
        module = importlib.import_module(mod_name)
    return getattr(module, cls_name)
