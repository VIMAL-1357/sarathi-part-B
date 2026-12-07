"""Whitelisted per-vehicle experimental interventions; never installed in production controllers."""
TREATMENTS=('control','sham_lc','sham_mode','pushy_zero','sublane_zero','assertive_one','no_sublane_changes')
PARAMETERS=('lcPushy','lcSublane','lcAssertive')


def settings(api,vehicle):
    return dict(parameters={key:float(api.vehicle.getParameter(vehicle,'laneChangeModel.'+key)) for key in PARAMETERS},
        mode=api.vehicle.getLaneChangeMode(vehicle),type=api.vehicle.getTypeID(vehicle),
        speed_factor=api.vehicle.getSpeedFactor(vehicle),length=api.vehicle.getLength(vehicle),
        width=api.vehicle.getWidth(vehicle),route=list(api.vehicle.getRoute(vehicle)))


def apply(api,vehicles,treatment):
    if treatment not in TREATMENTS:
        raise ValueError('Unknown experimental lateral treatment')
    ids=list(vehicles)
    if not ids or len(set(ids))!=len(ids) or not set(ids).issubset(api.vehicle.getIDList()):
        raise ValueError('Every target vehicle must exist exactly once')
    audit=[]
    for vehicle in ids:
        before=settings(api,vehicle)
        if treatment in ('sham_lc','pushy_zero','sublane_zero','assertive_one'):
            key,value=({'sham_lc':('lcPushy',before['parameters']['lcPushy']),
                        'pushy_zero':('lcPushy',0.),'sublane_zero':('lcSublane',0.),
                        'assertive_one':('lcAssertive',1.)})[treatment]
            api.vehicle.setParameter(vehicle,'laneChangeModel.'+key,str(value))
        elif treatment in ('sham_mode','no_sublane_changes'):
            target=before['mode'] if treatment=='sham_mode' else before['mode'] & ~(3<<10)
            api.vehicle.setLaneChangeMode(vehicle,target)
        after=settings(api,vehicle)
        if treatment in ('sham_lc','pushy_zero','sublane_zero','assertive_one') and after['parameters'][key]!=value:
            raise AssertionError('Lane-change parameter update was not applied')
        if treatment in ('sham_mode','no_sublane_changes') and after['mode']!=target:
            raise AssertionError('Lane-change mode update was not applied')
        for key in ('type','speed_factor','length','width','route'):
            if after[key]!=before[key]:
                raise AssertionError(f'Treatment unexpectedly changed {key}')
        audit.append(dict(vehicle=vehicle,before=before,after=after))
    return audit


def restore(api,audit):
    live=set(api.vehicle.getIDList())
    restored=[]
    for entry in audit:
        vehicle=entry['vehicle']
        if vehicle not in live:
            continue
        before=entry['before']
        for key,value in before['parameters'].items():
            if float(api.vehicle.getParameter(vehicle,'laneChangeModel.'+key))!=value:
                api.vehicle.setParameter(vehicle,'laneChangeModel.'+key,str(value))
        if api.vehicle.getLaneChangeMode(vehicle)!=before['mode']:
            api.vehicle.setLaneChangeMode(vehicle,before['mode'])
        if settings(api,vehicle)!=before:
            raise AssertionError('Experimental lateral settings were not restored')
        restored.append(vehicle)
    return restored


class LocalTreatment:
    """Retain an experimental treatment through the vehicle's rear exit."""
    def __init__(self,api,network,node,treatment):
        import xml.etree.ElementTree as ET
        if treatment not in TREATMENTS:
            raise ValueError(treatment)
        root=ET.parse(network).getroot()
        if not any(j.get('id')==node for j in root.findall('junction')):
            raise ValueError('Unknown local treatment junction')
        self.api,self.treatment=api,treatment
        self.roads={e.get('id') for e in root.findall('edge') if e.get('to')==node or e.get('id','').startswith(':'+node+'_')}
        self.active={}
        self.applied=self.restored=self.removed=0

    def step(self):
        api=self.api
        live=set(api.vehicle.getIDList())
        candidates={v for road in self.roads for v in api.edge.getLastStepVehicleIDs(road)}
        for vehicle in sorted(candidates-self.active.keys()):
            self.active[vehicle]=apply(api,[vehicle],self.treatment)[0]
            self.applied+=1
        for vehicle,audit in list(self.active.items()):
            if vehicle not in live:
                self.removed+=1
                del self.active[vehicle]
            elif api.vehicle.getRoadID(vehicle) not in self.roads and api.vehicle.getLanePosition(vehicle)>=api.vehicle.getLength(vehicle)+1.:
                restore(api,[audit])
                self.restored+=1
                del self.active[vehicle]

    def summary(self):
        return dict(applied=self.applied,restored=self.restored,removed_active=self.removed,still_active=len(self.active))
