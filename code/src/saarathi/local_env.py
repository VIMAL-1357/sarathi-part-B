"""Parameter sharing: the same Discrete(2) policy serves every junction.

One Gym step collects one local rule choice. After the final junction's
choice, the corridor advances once. Only that step receives the corridor
reward. This sequential interface is for a single SUMO process, not
independent simultaneously running environments.
"""
import math

import gymnasium as gym
import numpy as np

from .env import SaarathiHubEnv, QUEUE_NORM
from .config import MAX_GREEN_S, MIN_GREEN_S, DECISION_INTERVAL_S
from .pcu import lane_queue_pcu
from .controllers import MessageAwareMaxPressure, MaxPressure


class SharedLocalEnv(gym.Env):
    def __init__(self, **kwargs):
        self.corridor = SaarathiHubEnv(**kwargs)
        self.action_space = gym.spaces.Discrete(2)
        # Layout-independent queue and timing summaries plus message features.
        self.observation_space = gym.spaces.Box(-1., 2., (16,), np.float32)
        self.index = 0
        self.choices = []

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.corridor.reset(seed=seed, options=options)
        self.index = 0
        self.choices = [0] * len(self.corridor.tls_ids)
        return self._obs(), {'junction': self.corridor.tls_ids[0]}

    def _obs(self):
        e = self.corridor
        tls = e.tls_ids[self.index]
        shell, msg = e.shells[tls], e.messages[tls]
        queues = [sum(lane_queue_pcu(l) for l in e.lanes[tls]
                      if l.rsplit('_', 1)[0] == app) / QUEUE_NORM
                  for app in e.approaches[tls]]
        angle = (e.hours[0] * 3600 + e.t) / 86400 * 2 * math.pi
        values = [min(sum(queues), 2.), min(max(queues, default=0.), 2.),
                  min(sum(queues) / max(len(queues), 1), 2.),
                  min(shell.time_in_green / MAX_GREEN_S, 1.),
                  float(shell.is_transitioning), math.sin(angle), math.cos(angle),
                  min(msg.released_pcu / (2 * QUEUE_NORM), 1.) if msg else 0.,
                  min(msg.eta_s / 60., 1.) if msg else 0.,
                  min(msg.age_s / 60., 1.) if msg else 1.]
        rule = MessageAwareMaxPressure.__new__(MessageAwareMaxPressure)
        rule.shell = shell
        rule.message_provider = lambda t: e.message_batches[tls]
        local = {g: MaxPressure._pressure(rule, g, e.t) for g in shell.greens}
        neighbor = {g: rule._pressure(g, e.t) for g in shell.greens}
        a, b = max(local, key=local.get), max(neighbor, key=neighbor.get)
        scale = lambda x: float(np.clip(x / QUEUE_NORM, -1., 2.))
        values += [scale(local[a]), scale(local[b]), scale(neighbor[b] - local[b]),
                   float(a != b), float(a == shell.current_green),
                   float(b == shell.current_green)]
        return np.array(values, dtype=np.float32)

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError('Local policy must choose rule 0 or 1')
        self.choices[self.index] = int(action)
        self.index += 1
        reward, terminated, truncated, info = 0., False, False, {}
        if self.index == len(self.choices):
            _, reward, terminated, truncated, info = self.corridor.step(self.choices)
            self.index = 0
            info['corridor_advanced'] = True
        else:
            info['corridor_advanced'] = False
        info['junction'] = self.corridor.tls_ids[self.index]
        return self._obs(), reward, terminated, truncated, info

    def close(self):
        self.corridor.close()


class FocusLocalTrainingEnv(SharedLocalEnv):
    """Train the shared local policy with correctly aligned local transitions.

    Rotate the controlled junction between episodes. Other junctions run
    message-aware rules. Evaluation still applies the shared policy everywhere;
    the resulting training/evaluation distribution shift must be measured.
    """
    def __init__(self, episode_seconds=700, decision_focused=False, **kwargs):
        super().__init__(**kwargs)
        self.decision_focused = decision_focused
        self.episode_seconds = episode_seconds
        self.visits = {}
        self.episodes = 0

    def decision_ready(self):
        e = self.corridor
        tls = e.tls_ids[self.index]
        shell = e.shells[tls]
        if shell.is_transitioning or shell.time_in_green < MIN_GREEN_S or shell.must_rotate():
            return False
        rule = MessageAwareMaxPressure.__new__(MessageAwareMaxPressure)
        rule.shell = shell
        rule.message_provider = lambda t: e.message_batches[tls]
        local = {g: MaxPressure._pressure(rule, g, e.t) for g in shell.greens}
        neighbor = {g: rule._pressure(g, e.t) for g in shell.greens}
        return max(local, key=local.get) != max(neighbor, key=neighbor.get)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed, options=options)
        eligible = [i for i, tls in enumerate(self.corridor.tls_ids)
                    if not self.decision_focused or self.corridor.message_edges[tls]
                    or any(p['to'] == tls for p, _, _ in
                           (self.corridor.release_messages.path_messages.paths
                            if self.corridor.release_messages.path_messages else []))]
        if not eligible:
            self.close()
            raise ValueError('Decision-focused training requires configured incoming message links')
        self.index = eligible[self.episodes % len(eligible)]
        self.episodes += 1
        tls = self.corridor.tls_ids[self.index]
        self.visits[tls] = self.visits.get(tls, 0) + 1
        return self._obs(), {'junction': self.corridor.tls_ids[self.index]}

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError('Choose rule 0 or 1')
        e = self.corridor
        tls = e.tls_ids[self.index]
        queue = lambda: sum(lane_queue_pcu(l) for l in e.lanes[tls])
        before = queue()
        decision_ready = self.decision_ready()
        start_time = e.t
        choices = [1] * len(e.tls_ids)
        choices[self.index] = int(action)
        _, _, done, truncated, info = e.step(choices)
        truncated = truncated or (e.t >= self.episode_seconds and not done)
        after = queue()
        queue_integral = after * DECISION_INTERVAL_S
        while (self.decision_focused and not done and not truncated
               and not self.decision_ready()):
            _, _, done, truncated, extra = e.step([1] * len(e.tls_ids))
            queue_integral += queue() * DECISION_INTERVAL_S
            info.setdefault('rule_diagnostics', []).extend(extra.get('rule_diagnostics', []))
            truncated = truncated or (e.t >= self.episode_seconds and not done)
        after = queue()
        elapsed = e.t - start_time
        reward = (before - after) / QUEUE_NORM - queue_integral / (2 * QUEUE_NORM * DECISION_INTERVAL_S)
        info.update(junction=tls, local_queue_before=before, local_queue_after=after,
                    elapsed_s=elapsed, actionable_at_start=decision_ready,
                    actionable_at_end=not (done or truncated) and self.decision_ready())
        return self._obs(), reward, done, truncated, info
