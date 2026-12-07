"""Protected-turn plans, including manifest-selected permissive movements."""
import math
import xml.etree.ElementTree as ET


def protect_turns(path, yellow_s, all_red_s):
    tree = ET.parse(path)
    changed = False
    for logic in tree.getroot().findall('tlLogic'):
        original = list(logic.findall('phase'))
        if not any('g' in p.get('state', '') for p in original):
            continue
        states = []
        for phase in original:
            state = phase.get('state', '')
            if 'G' not in state or 'y' in state:
                continue
            # Preserve protected movements and serve each permissive movement
            # alone, eliminating reliance on a yielding turn across oncoming flow.
            states.append((state.replace('g', 'r'), phase.get('duration', '30')))
            for index, char in enumerate(state):
                if char == 'g':
                    isolated = ['r'] * len(state)
                    isolated[index] = 'G'
                    states.append((''.join(isolated), phase.get('duration', '30')))
        for phase in original:
            logic.remove(phase)
        for state, duration in states:
            ET.SubElement(logic, 'phase', duration=duration, state=state)
            ET.SubElement(logic, 'phase', duration=str(yellow_s),
                          state=''.join('y' if c == 'G' else 'r' for c in state))
            ET.SubElement(logic, 'phase', duration=str(all_red_s), state='r' * len(state))
        changed = True
    if changed:
        tree.write(path, encoding='utf-8', xml_declaration=True)


def split_turn(path,tls,link,yellow=3.,all_red=2.,minimum=10.):
    if type(link) is not int or not all(math.isfinite(x) and x>0 for x in (yellow,all_red,minimum)):
        raise ValueError('Invalid link or signal timing')
    yellow,all_red,minimum=map(float,(yellow,all_red,minimum))
    tree=ET.parse(path)
    logic=next((t for t in tree.getroot().findall('tlLogic') if t.get('id')==tls),None)
    if logic is None:
        raise ValueError('Unknown target traffic light')
    phases=list(logic.findall('phase'))
    if not phases or any(not 0<=link<len(p.get('state','')) for p in phases):
        raise ValueError('Invalid signal link index')
    states=[]
    split=False
    cycle=sum(float(p.get('duration')) for p in phases)
    for p in phases:
        state=p.get('state')
        if 'G' not in state or 'y' in state:
            continue
        if state[link]=='g':
            major=state[:link]+'r'+state[link+1:]
            isolated='r'*link+'G'+'r'*(len(state)-link-1)
            if 'G' not in major:
                raise ValueError('Cannot remove the only major movement')
            states += [(major,float(p.get('duration'))),(isolated,minimum)]
            split=True
        else:
            states.append((state,float(p.get('duration'))))
    if not split:
        raise ValueError('Target link has no permissive phase to split')
    available=cycle-len(states)*(yellow+all_red)
    if not all(math.isfinite(x) and x>0 for x in (yellow,all_red,minimum)) or available<len(states)*minimum:
        raise ValueError('Cycle cannot accommodate legal green/clearance durations')
    remaining=set(range(len(states)))
    lengths={}
    while remaining:
        weight=sum(states[i][1] for i in remaining)
        proposed={i:available*states[i][1]/weight for i in remaining}
        below={i for i in remaining if proposed[i]<minimum}
        if not below:
            lengths.update(proposed)
            break
        for i in below:
            lengths[i]=minimum
            available-=minimum
        remaining-=below
    for phase in phases:
        logic.remove(phase)
    for i,(state,_) in enumerate(states):
        ET.SubElement(logic,'phase',duration=str(lengths[i]),state=state)
        ET.SubElement(logic,'phase',duration=str(yellow),state=''.join('y' if c in 'Gg' else 'r' for c in state))
        ET.SubElement(logic,'phase',duration=str(all_red),state='r'*len(state))
    tree.write(path,encoding='utf-8',xml_declaration=True)
    return dict(tls=tls,link=link,old_cycle_s=cycle,new_cycle_s=sum(lengths.values())+len(states)*(yellow+all_red),
                green_states=[s for s,_ in states],green_durations=[lengths[i] for i in range(len(states))])


def protect_selected_turns(path,selections,yellow_s,all_red_s,min_green_s):
    """Apply explicit protections after importing/building the base network."""
    return [split_turn(path,str(item['tls']),item['link_index'],yellow_s,all_red_s,min_green_s)
            for item in selections]
