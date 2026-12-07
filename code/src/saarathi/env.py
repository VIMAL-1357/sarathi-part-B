"""Shared-policy environment for every signal in the configured corridor.

Observation (all normalized):
  [ queue PCU per incoming approach (4),
    one-hot of current green phase (n_greens),
    time-in-green / MAX_GREEN,
    sin(time-of-day), cos(time-of-day),
    weekday flag ]
Action: Discrete(2) — choose local or neighbor-aware max-pressure.
Reward: -(total queue PCU)/100  - 0.5 * switch penalty
"""
import math
import shutil
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import gymnasium as gym
import numpy as np
import traci

from . import demand
from .config import (SCENARIO_DIR, STEP_LENGTH_S, MAX_GREEN_S,
                     DECISION_INTERVAL_S, SCENARIO)
from .controllers import MaxPressure, MessageAwareMaxPressure, NeighborMessage, SafetyShell
from .pcu import lane_queue_pcu, lane_occupancy_pcu
from .messages import ReleaseMessages

RL_TLS = SCENARIO.junction_ids[min(1, len(SCENARIO.junction_ids) - 1)]
OTHER_TLS = [tls for tls in SCENARIO.junction_ids if tls != RL_TLS]
QUEUE_NORM = 40.0  # PCU that counts as "very congested" per approach
MESSAGE_FEATURES = 3  # released PCU, ETA, age


class SaarathiHubEnv(gym.Env):
    metadata = {'render_modes': []}

    def __init__(self, hours=(8, 10), weekday=True, seed_base=0, gui=False, demand_scale=1.0, message_window_s=5.0,
                 demand_cutoff_s=None, drain_seconds=0, route_file=None,
                 ambulance_priority=False, tripinfo_file=None, classic_lanes=False):
        self.classic_lanes = classic_lanes
        self.ambulance_priority = ambulance_priority
        self.tripinfo_file = Path(tripinfo_file).resolve() if tripinfo_file else None
        self.route_file = Path(route_file).resolve() if route_file else None
        if not math.isfinite(demand_scale) or demand_scale < 0:
            raise ValueError('Demand scale must be finite and nonnegative')
        if not math.isfinite(drain_seconds) or drain_seconds < 0 or (demand_cutoff_s is not None and (
                not math.isfinite(demand_cutoff_s) or demand_cutoff_s <= 60)):
            raise ValueError('Drain must be nonnegative; cutoff must exceed warm-up')
        self.demand_cutoff_s = demand_cutoff_s
        if not 0 < message_window_s <= 60:
            raise ValueError('message_window_s must be in (0, 60]')
        self.message_window_s = message_window_s
        self.demand_scale = demand_scale
        self.hours = hours
        self.weekday = weekday
        self.seed_base = seed_base
        self.gui = gui
        self.episode = 0
        self.sim_seconds = (demand_cutoff_s or (hours[1] - hours[0]) * 3600) + drain_seconds
        self._started = False
        import sumolib
        net = sumolib.net.readNet(str(SCENARIO_DIR / 'corridor.net.xml'))
        tls_map = {t.getID(): t for t in net.getTrafficLights()}
        counts = []
        for tls in SCENARIO.junction_ids:
            t = tls_map.get(tls)
            connections = t.getConnections() if t else []
            inbound = {group[0].getID() for group in connections if group}
            logic = ET.parse(SCENARIO_DIR / 'corridor.net.xml').getroot().find(f"tlLogic[@id='{tls}']")
            if logic is None:
                raise ValueError(f'Missing signal program for {tls}')
            greens = sum('G' in p.get('state', '') and 'y' not in p.get('state', '')
                         for p in logic.findall('phase'))
            counts.append((len({lane.rsplit('_', 1)[0] for lane in inbound}), greens))
        self.max_approaches = max((a for a, _ in counts), default=1)
        self.max_greens = max((g for _, g in counts), default=1)
        self.obs_dim = len(SCENARIO.junction_ids) * (self.max_approaches + self.max_greens + 4 + MESSAGE_FEATURES)
        self.observation_space = gym.spaces.Box(-1.0, 2.0,
                                                shape=(self.obs_dim,), dtype=np.float32)
        self.action_space = gym.spaces.MultiDiscrete([2] * len(SCENARIO.junction_ids))

    # ------------------------------------------------------------ lifecycle
    def _start_sumo(self, seed: int):
        if self.route_file is None:
            demand.generate(hours=self.hours, seed=seed, scale=self.demand_scale, cutoff_s=self.demand_cutoff_s)
        binary_name = 'sumo-gui' if self.gui else 'sumo'
        binary = (shutil.which(binary_name)
                  or shutil.which(binary_name, path=str(Path(sys.executable).parent)))
        if not binary:
            raise FileNotFoundError(f'{binary_name} not found on PATH or beside Python')
        traci.start([binary, '-c', str(SCENARIO_DIR / 'corridor.sumocfg'),
                     *(['--route-files', str(self.route_file)] if self.route_file else []),
                     *(['--tripinfo-output', str(self.tripinfo_file), '--tripinfo-output.write-unfinished', 'true']
                       if self.tripinfo_file else []),
                     *(['--lateral-resolution', '-1'] if self.classic_lanes else []),
                     '--seed', str(seed), '--quit-on-end', '--no-warnings'])
        self._started = True
        self.tls_ids = list(SCENARIO.junction_ids)
        self.shells = {tls: SafetyShell(tls) for tls in self.tls_ids}
        from .emergency import EmergencyPriority
        self.priority = EmergencyPriority()
        self.messages = {tls: None for tls in self.tls_ids}
        self.message_edges = {tls: [link['edge'] for link in SCENARIO.corridor_links
                                    if link['to'] == tls] for tls in self.tls_ids}
        import sumolib
        net = sumolib.net.readNet(str(SCENARIO_DIR / 'corridor.net.xml'))
        self.message_edge_lengths = {edge: net.getEdge(edge).getLength()
                                     for edges in self.message_edges.values() for edge in edges}
        self.release_messages = ReleaseMessages(SCENARIO.corridor_links, net, window_s=self.message_window_s,
                                               paths=SCENARIO.network.get('communication_paths', []))
        self.lanes = {tls: sorted({l[0][0] for l in traci.trafficlight.getControlledLinks(tls) if l})
                      for tls in self.tls_ids}
        self.approaches = {tls: sorted({lane.rsplit('_', 1)[0] for lane in self.lanes[tls]})
                           for tls in self.tls_ids}
        actual_dim = len(self.tls_ids) * (max(map(len, self.approaches.values()))
                     + max(len(s.greens) for s in self.shells.values()) + 4 + MESSAGE_FEATURES)
        if actual_dim != self.obs_dim:
            self.close()
            raise ValueError(f'Network/runtime observation mismatch: {self.obs_dim} != {actual_dim}')
        self.t = 0.0
        self._started = True

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if self._started:
            traci.close()
        self.episode += 1
        self._start_sumo(seed if seed is not None else self.seed_base + self.episode)
        # warm up: 60s under the shell's initial green before first decision
        for _ in range(math.ceil(60.0 / STEP_LENGTH_S)):
            self._sim_step()
        return self._obs(), {}

    # ---------------------------------------------------------------- steps
    def _clearance_vehicle_roads(self):
        """One physical-tick snapshot, shared only by this tick's shell calls."""
        return {v: traci.vehicle.getRoadID(v) for v in traci.vehicle.getIDList()}

    def _sim_step(self):
        traci.simulationStep()
        self.t += STEP_LENGTH_S
        if self.ambulance_priority:
            self.priority.update(self.t)
        vehicle_roads = self._clearance_vehicle_roads()
        from types import SimpleNamespace
        for shell in self.shells.values():
            if not self.ambulance_priority or not self.priority.step(
                    SimpleNamespace(shell=shell), self.t, STEP_LENGTH_S, vehicle_roads=vehicle_roads):
                shell.step(STEP_LENGTH_S, vehicle_roads=vehicle_roads)
        self.release_messages.step(self.t)
        self.message_batches = {tls: self.release_messages.for_signal(tls, self.t)
                                for tls in self.tls_ids}
        for tls, batch in self.message_batches.items():
            self.messages[tls] = min(batch, key=lambda msg: msg.eta_s) if batch else None

    def step(self, action):
        actions = np.asarray(action)
        if actions.shape != (len(self.tls_ids),) or actions.dtype.kind not in 'iu' or np.any((actions < 0) | (actions > 1)):
            raise ValueError("provide one local/message-aware rule choice per junction")
        diagnostics = []
        for tls, choice in zip(self.tls_ids, actions):
            shell = self.shells[tls]
            message = self.message_batches[tls]
            rule = MessageAwareMaxPressure.__new__(MessageAwareMaxPressure)
            rule.shell = shell
            rule.message_provider = lambda _t, m=message: m
            local_scores = {g: MaxPressure._pressure(rule, g, self.t) for g in shell.greens}
            message_scores = {g: rule._pressure(g, self.t) for g in shell.greens}
            local_target = max(local_scores, key=local_scores.get)
            message_target = max(message_scores, key=message_scores.get)
            scores = message_scores if choice else local_scores
            target = max(scores, key=scores.get)
            raw_target = target
            if shell.must_rotate() and target == shell.current_green:
                target = shell.safe_target(target)
            diagnostics.append(dict(junction=tls, time=self.t, choice=int(choice),
                priority_override=self.ambulance_priority and tls in self.priority.targets,
                local_target=local_target, message_target=message_target,
                requested=target, forced_rotation=target != raw_target,
                blocked_by_transition=shell.is_transitioning,
                current_green=shell.current_green,
                time_in_green=shell.time_in_green))
            if not self.ambulance_priority or tls not in self.priority.targets:
                shell.request(target)
        for _ in range(int(DECISION_INTERVAL_S / STEP_LENGTH_S)):
            self._sim_step()
        queue = sum(sum(lane_queue_pcu(l) for l in self.lanes[tls]) for tls in self.tls_ids)
        reward = -queue / 100.0
        terminated = traci.simulation.getMinExpectedNumber() == 0
        truncated = self.t >= self.sim_seconds and not terminated
        return self._obs(), reward, terminated, truncated, {'queue_pcu': queue,
                                                       'rule_diagnostics': diagnostics}

    # ----------------------------------------------------------------- obs
    def _obs(self):
        tod = (self.hours[0] * 3600 + self.t) / 86400 * 2 * math.pi
        obs = []
        for tls in self.tls_ids:
            shell, msg = self.shells[tls], self.messages[tls]
            q = [min(sum(lane_queue_pcu(l) for l in self.lanes[tls]
                         if l.startswith(app + '_')) / QUEUE_NORM, 2.0)
                 for app in self.approaches[tls]]
            q += [0.0] * (self.max_approaches - len(q))
            phases = [float(g == shell.current_green) for g in shell.greens]
            phases += [0.0] * (self.max_greens - len(phases))
            obs += q + phases + [min(shell.time_in_green / MAX_GREEN_S, 1.0),
                math.sin(tod), math.cos(tod), float(self.weekday),
                min(msg.released_pcu / (2 * QUEUE_NORM), 1.0) if msg else 0.0,
                min(msg.eta_s / 60.0, 1.0) if msg else 0.0,
                min(msg.age_s / MessageAwareMaxPressure.MESSAGE_TTL_S, 1.0) if msg else 1.0]
        return np.asarray(obs, dtype=np.float32)

    def close(self):
        if self._started:
            traci.close()
            self._started = False
