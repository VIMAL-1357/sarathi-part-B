"""Rank active-plan collision records and reproduce two priority cases in process."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'experiments/results/path_geometry/d957aa2c512b'


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=ROOT/'experiments/results/hotspot_followup'/uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    active=ROOT/'scenarios/old_airport_road/corridor.net.xml'
    if active.read_bytes()!=(SOURCE/'scenario/corridor.net.xml').read_bytes():
        raise ValueError('Archived hotspot evidence no longer matches the default network')
    net=ET.parse(active).getroot()
    nodes={j.get('id'):j.get('type') for j in net.findall('junction') if not j.get('id','').startswith(':')}
    hits=defaultdict(list)
    jobs=read(SOURCE/'plan.json')['jobs']
    for job in jobs:
        events=read(Path(job['spec_file']).parent/'geometry_events.json')['events']
        distinct={(e['collider'],e['victim'],e['lane']):e for e in reversed(events)}
        for event in distinct.values():
            owner=next((n for n in sorted(nodes,key=len,reverse=True) if event['lane'].startswith(':'+n+'_')),event['lane'])
            hits[owner].append(dict(seed=job['seed'],load=job['load'],source=job['spec_file'],**event))
    ranking=[dict(node=node,type=nodes.get(node,'ordinary_edge'),distinct_records=len(events),
                  nominal_records=sum(e['load']==1 for e in events),cohorts=sorted({(e['seed'],e['load']) for e in events}),
                  events=events) for node,events in sorted(hits.items(),key=lambda kv:len(kv[1]),reverse=True)]
    (folder/'ranking.json').write_text(json.dumps(dict(ranking=ranking,
        limit='Eight finite-horizon cohorts; counts are not exposure-normalized crash rates or real-road risk estimates'),indent=2))
    choices=[('nominal_doddanekundi','cluster_12134224862_12134224863_3806514512_3806514513',4102,1),
             ('stress_yamlur','cluster_10034231484_10034231485_10034231486_10034231487',4105,4)]
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    records=[]
    def run(mode,job,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(job,indent=2))
        with (path.parent/'run.log').open('w') as log:
            try:
                result=subprocess.run([sys._base_executable,'full_state_replay_worker.py',mode,str(path)],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
                code=result.returncode
            except subprocess.TimeoutExpired:
                code=-1
        row=dict(mode=mode,path=str(path),return_code=code)
        if mode=='continue' and (path.parent/'replay.json').exists():
            data=read(path.parent/'replay.json')
            row.update(initial_matches=data['initial_state_matches'],trajectory_matches=data['trajectory_matches'],
                       target_collision_ticks=len(data['target_collisions']))
        records.append(row)
        (folder/'progress.json').write_text(json.dumps(records,indent=2))
        print(len(records),mode,job['id'],code,flush=True)
        return code
    selected=[]
    print('Hotspot follow-up:',folder,flush=True)
    for label,node,seed,load in choices:
        event=min((e for e in hits[node] if e['seed']==seed and e['load']==load),key=lambda e:e['time_s'])
        original=read(event['source'])
        job=dict(original,id=label,save_times=[event['time_s']-8,event['time_s']-4],replay_end=event['time_s']+5,
                 node=node,reference_spec=event['source'])
        job.pop('scenario_manifest',None)
        capture=folder/label/'capture/spec.json'
        selected.append(dict(label=label,node=node,event=event,spec=str(capture)))
        if run('capture',job,capture):
            continue
        for snapshot in read(capture.parent/'capture.json')['snapshots']:
            continuation=dict(job,capture=str(capture.parent/'capture.json'),snapshot_time=snapshot['time_s'],
                              variant='control',pair=[event['collider'],event['victim']])
            run('continue',continuation,folder/label/f'control_{int(snapshot["time_s"])}'/'spec.json')
    inputs=list((ROOT/'src/saarathi').glob('*.py'))+[active,ROOT/'scenarios/old_airport_road/corridor.yaml']
    summary=dict(selected=selected,records=records,core_and_network_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                 passed=len(records)==6 and all(not r['return_code'] for r in records))
    (folder/'summary.json').write_text(json.dumps(summary,indent=2))
    print('Summary:',folder/'summary.json',flush=True)
    if not summary['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
