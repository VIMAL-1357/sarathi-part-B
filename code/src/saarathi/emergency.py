"""Route-ahead requests only: emergency vehicles cannot bypass signal timing."""
import traci


class EmergencyPriority:
    def __init__(self, lookahead_m=500.):
        self.lookahead_m = lookahead_m
        self.targets = {}
        self.requests = []

    def update(self, t):
        self.targets = {}
        for vehicle in traci.vehicle.getIDList():
            if traci.vehicle.getVehicleClass(vehicle) != 'emergency':
                continue
            for tls, link, distance, _ in traci.vehicle.getNextTLS(vehicle):
                if distance <= self.lookahead_m:
                    candidate = (distance, vehicle, link)
                    if tls not in self.targets or candidate < self.targets[tls]:
                        self.targets[tls] = candidate

    def step(self, controller, t, dt, vehicle_roads=None):
        shell = getattr(controller, 'shell', None)
        if shell is None or shell.tls not in self.targets:
            return False
        distance, vehicle, link = self.targets[shell.tls]
        service_link = link
        queue_head = None
        # An ambulance's turn green cannot clear vehicles ahead that need a
        # different movement on the same lane. Serve the lane head first.
        if traci.vehicle.getSpeed(vehicle) < 0.1:
            lane = traci.vehicle.getLaneID(vehicle)
            position = traci.vehicle.getLanePosition(vehicle)
            ahead = [(traci.vehicle.getLanePosition(v), v)
                     for v in traci.lane.getLastStepVehicleIDs(lane)
                     if v != vehicle and traci.vehicle.getLanePosition(v) > position]
            if ahead:
                _, head = max(ahead)
                for tls, head_link, _, _ in traci.vehicle.getNextTLS(head):
                    if tls == shell.tls:
                        service_link, queue_head = head_link, head
                        break
        phases = [g for g in shell.greens if shell.phases[g].state[service_link] in 'Gg']
        if not phases:
            return False
        if vehicle_roads is None:
            shell.step(dt)
        else:
            shell.step(dt, vehicle_roads=vehicle_roads)
        target = shell.current_green if shell.current_green in phases else phases[0]
        shell.request(target)
        leader = traci.vehicle.getLeader(vehicle, 200.)
        leader_info = None
        if leader:
            leader_id, gap = leader
            leader_info = dict(vehicle=leader_id, gap_m=gap,
                               speed_mps=traci.vehicle.getSpeed(leader_id),
                               next_signals=[dict(tls=tls, link_index=index, distance_m=remaining)
                                             for tls, index, remaining, _ in traci.vehicle.getNextTLS(leader_id)])
        self.requests.append(dict(time_s=t, vehicle=vehicle, tls=shell.tls, target=target,
                                  leader=leader_info,
                                  service_link_index=service_link, queue_head=queue_head,
                                  distance_m=distance, link_index=link,
                                  vehicle_road=traci.vehicle.getRoadID(vehicle),
                                  vehicle_speed_mps=traci.vehicle.getSpeed(vehicle),
                                  clearing_vehicle_ids=sorted(getattr(shell, 'clearing_vehicles', ())),
                                  current_green=shell.current_green,
                                  transition_stage=getattr(shell, '_stage', None),
                                  pending_green=getattr(shell, '_pending', None),
                                  time_in_green_s=shell.time_in_green,
                                  clearing_vehicles=len(getattr(shell, 'clearing_vehicles', ())),
                                  ambulance_movement_active=shell.phases[shell.current_green].state[link] in 'Gg'
                                  and getattr(shell, '_stage', None) is None,
                                  target_active=shell.current_green == target and getattr(shell, '_stage', None) is None))
        return True
