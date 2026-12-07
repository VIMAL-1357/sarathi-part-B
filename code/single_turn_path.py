"""Experimental removal of a duplicate turn fan-out; never edits the default network."""
import xml.etree.ElementTree as ET
NODE='10588579709'
INCOMING='1135874175#4'
OUTGOING='1259587206'
def single_turn_path(source,destination):
    tree=ET.parse(source);root=tree.getroot()
    selected=[c for c in root.findall('connection') if c.get('from')==INCOMING and c.get('to')==OUTGOING]
    if len(selected)!=2 or {(c.get('fromLane'),c.get('toLane')) for c in selected}!={('1','0'),('1','1')}:
        raise ValueError('Expected the documented two-way fan-out from incoming lane 1')
    remove=next(c for c in selected if c.get('toLane')=='0');keep=next(c for c in selected if c.get('toLane')=='1')
    old0,old1=remove.get('via'),keep.get('via');edge_id=old1.rsplit('_',1)[0]
    edge=next(e for e in root.findall('edge') if e.get('id')==edge_id)
    lanes=edge.findall('lane')
    if {l.get('id') for l in lanes}!={old0,old1}:raise ValueError('Unexpected internal lanes')
    root.remove(remove)
    edge.remove(next(l for l in lanes if l.get('id')==old0))
    lane=next(l for l in lanes if l.get('id')==old1);lane.set('id',old0);lane.set('index','0');keep.set('via',old0)
    for connection in list(root.findall('connection')):
        if connection.get('from')==edge_id:
            if connection.get('fromLane')=='0':root.remove(connection)
            elif connection.get('fromLane')=='1':connection.set('fromLane','0')
            else:raise ValueError('Unexpected internal connection')
    node=next(n for n in root.findall('junction') if n.get('id')==NODE)
    internal=node.get('intLanes').split();deleted=internal.index(old0)
    node.set('intLanes',' '.join(old0 if i==old1 else i for i in internal if i!=old0))
    for request in list(node.findall('request')):
        index=int(request.get('index'))
        if index==deleted:node.remove(request);continue
        request.set('index',str(index-(index>deleted)))
        for key in ('response','foes'):
            bits=list(reversed(request.get(key)));bits.pop(deleted);request.set(key,''.join(reversed(bits)))
    tree.write(destination,encoding='utf-8',xml_declaration=True)
