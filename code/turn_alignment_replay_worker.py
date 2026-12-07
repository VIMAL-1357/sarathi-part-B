"""Exact-state experimental test of documented turn-aware alignment."""
import lateral_treatments
original=lateral_treatments.apply
def apply(api,vehicles,treatment):
    if treatment not in ('turn_alignment_60','turn_alignment_sham'):return original(api,vehicles,treatment)
    audit=[]
    for vehicle in vehicles:
        before=lateral_treatments.settings(api,vehicle)
        key='laneChangeModel.lcTurnAlignmentDistance'
        old=float(api.vehicle.getParameter(vehicle,key));target=old if treatment=='turn_alignment_sham' else 60.
        api.vehicle.setParameter(vehicle,key,str(target))
        actual=float(api.vehicle.getParameter(vehicle,key))
        if actual!=target:raise AssertionError('Turn alignment was not applied')
        after=lateral_treatments.settings(api,vehicle)
        if before!=after:raise AssertionError('Alignment update changed unrelated vehicle settings')
        audit.append(dict(vehicle=vehicle,before=before,after=after,parameter=key,old=old,new=actual))
    return audit
lateral_treatments.apply=apply
import merge_collision_worker
