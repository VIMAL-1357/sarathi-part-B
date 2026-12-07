"""Keep repro, instrumentation, finite-horizon and censoring conclusions distinct."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics
import sys
import xml.etree.ElementTree as ET

from collision_geometry import body_rectangle, overlap
from summarize_brutal_part_b import signature


def read(path):
    return json.loads(Path(path).read_text())


def main():
    folder=Path(sys.argv[1]).resolve()
    plan=read(folder/'plan.json')
    records=read(folder/'progress.json')
    data={j['id']:read(Path(j['spec_file']).parent/'result.json') for j in plan['jobs']
          if (Path(j['spec_file']).parent/'result.json').exists()}
    root=Path(__file__).resolve().parent
    profiles,traces,drains,capacity,ambulance=[],[],[],[],defaultdict(dict)
    for job in plan['jobs']:
        case=Path(job['spec_file']).parent
        result=data.get(job['id'])
        if not result or not result['cycles']:
            continue
        cycle=result['cycles'][0]
        if job['category'] in ('profile','collision_trace','extended_drain'):
            original=read(Path(job['source_spec']).parent/'result.json')['cycles'][0]
        if job['category']=='profile' and (case/'profile.json').exists():
            profile=read(case/'profile.json')
            profiles.append(dict(profile,id=job['id'],area=job['area'],load=job['load'],
                outcomes_match_original=signature(cycle)==signature(original),
                wall_s=result['wall_seconds'],cpu_s=result['cpu_seconds']))
        if job['category']=='collision_trace' and (case/'collisions.json').exists():
            net=ET.parse(root/'scenarios'/job['area']/'corridor.net.xml').getroot()
            tls_by_lane={c.get('via'):c.get('tl') for c in net.findall('connection') if c.get('tl')}
            junction_by_lane={lane:dict(id=j.get('id'),type=j.get('type'))
                              for j in net.findall('junction') for lane in j.get('intLanes','').split()}
            physical_junctions=[dict(id=j.get('id'),type=j.get('type')) for j in net.findall('junction')
                                if not j.get('id','').startswith(':')]
            events=[]
            for event in read(case/'collisions.json')['events']:
                tls=tls_by_lane.get(event['lane'])
                signals=[h['signals_before'].get(tls) for h in event['history']] if tls else []
                stable=bool(signals) and all(s and s['stage'] is None and s['state']==signals[0]['state'] for s in signals)
                pair=[event['history'][-1]['vehicles'].get(event[k]) for k in ('collider','victim')]
                body=overlap(*[body_rectangle(p) for p in pair]) if all(pair) else None
                owners=[j for j in physical_junctions if event['lane'].startswith(':'+j['id']+'_')]
                junction=max(owners,key=lambda j:len(j['id'])) if owners else junction_by_lane.get(event['lane'])
                events.append(dict(time_s=event['time_s'],lane=event['lane'],tls=tls,
                    junction=junction,
                    signal_at_collision=event['history'][-1]['signals_before'].get(tls) if tls else None,
                    collider=event['collider'],victim=event['victim'],type=event['type'],
                    stable_green_through_recorded_history=stable,history_ticks=len(event['history']),body_overlap=body))
            traces.append(dict(id=job['id'],area=job['area'],events=events,
                outcomes_match_original=signature(cycle)==signature(original),
                trace_collision_count_matches_worker=len(events)==cycle['collisions']))
        if job['category']=='extended_drain':
            arrivals=[float(t.get('arrival')) for t in ET.parse(case/'trips_0.xml').getroot().findall('tripinfo') if float(t.get('arrival'))>=0]
            prefix=[q for q in cycle['queues'] if q['time_s']<=original['seconds']]
            drains.append(dict(id=job['id'],area=job['area'],seed=job['seed'],
                prefix_queue_series_matches_original=prefix==original['queues'],
                scheduled_match=cycle['scheduled']==original['scheduled'],
                completed_before=original['completed'],completed_after=cycle['completed'],
                horizon_before=original['seconds'],horizon_after=cycle['seconds'],
                fully_drained=cycle['fully_drained'],remaining=cycle['running']+cycle['pending'],
                last_observed_arrival_s=max(arrivals,default=None),
                collisions=cycle['collisions'],teleports=cycle['teleports']))
        if job['category']=='capacity':
            capacity.append(dict(area=job['area'],seed=job['seed'],load=job['load'],
                completion_fraction=cycle['completed']/cycle['scheduled'],fully_drained=cycle['fully_drained'],
                pending=cycle['pending'],running=cycle['running'],peak_queue_pcu=cycle['peak_queue_pcu'],
                collisions=cycle['collisions'],teleports=cycle['teleports']))
        if job['category']=='ambulance_drain':
            reference=read(Path(job['source_spec']).parent/'result.json')['cycles'][0]
            prefix=[q for q in cycle['queues'] if q['time_s']<=reference['seconds']]
            ambulance[(job['pattern'],job['load'],job['seed'])][job['priority']]=dict(cycle=cycle,job=job,
                prefix_matches=prefix==reference['queues'],scheduled_match=cycle['scheduled']==reference['scheduled'])
    paired=[]
    for (pattern,load,seed), pair in ambulance.items():
        if set(pair)!={False,True}:
            continue
        off,on=pair[False]['cycle'],pair[True]['cycle']
        common=set(off['regular_loss'])&set(on['regular_loss'])
        censored=not (off['fully_drained'] and on['fully_drained']) or set(off['regular_loss'])!=set(on['regular_loss'])
        from summarize_brutal_part_b import queue_recovery
        expected=[v.get('id') for v in ET.parse(pair[True]['job']['routes']).getroot().findall('vehicle') if v.get('id','').startswith('emergency_')]
        rows=[{t['id']:t for t in c['emergency_trips']} for c in (off,on)]
        durations={v:[float(r[v]['duration']) if v in r and float(r[v]['arrival'])>=0 else None for r in rows] for v in expected}
        arrivals=[float(rows[1][v]['arrival']) for v in expected if v in rows[1] and float(rows[1][v]['arrival'])>=0]
        recovery=queue_recovery(off['queues'],on['queues'],max(arrivals) if len(arrivals)==len(expected) else None,
            pair[True]['job']['horizon'],reference_drained=off['fully_drained'],treatment_drained=on['fully_drained'])
        paired.append(dict(pattern=pattern,load=load,seed=seed,ordinary_cost_censored=censored,
            original_prefixes_match=all(p['prefix_matches'] and p['scheduled_match'] for p in pair.values()),
            fully_drained_off_on=[off['fully_drained'],on['fully_drained']],durations_off_on_s=durations,
            ordinary_extra_time_loss_s=sum(on['regular_loss'][v]-off['regular_loss'][v] for v in common),
            recovery_minutes=recovery/60 if recovery is not None else None,
            collisions_off_on=[off['collisions'],on['collisions']],teleports_off_on=[off['teleports'],on['teleports']]))
    failures=[r for r in records if not r['attempt_passed']]
    integrity_failures=[r['id'] for r in profiles+traces if not r['outcomes_match_original']]
    integrity_failures += [r['id'] for r in drains if not r['prefix_queue_series_matches_original'] or not r['scheduled_match']]
    integrity_failures += [f"ambulance_{r['pattern']}_{r['seed']}" for r in paired if not r['original_prefixes_match']]
    report=dict(expected=len(plan['jobs']),attempted=len(records),returned=len(data),failures=failures,
        integrity_failures=integrity_failures,profiles=profiles,collision_traces=traces,
        extended_drains=drains,capacity=capacity,ambulance_pairs=paired,
        limits=['Stable-green 21-tick histories are mechanism candidates, not proof of collision cause',
                'Component timings overlap; cProfile overhead prevents treating these as production latency',
                'Finite demand batches with fixed drains do not measure steady-state road capacity',
                'Unfinished capacity cases remain censored; fully drained ambulance costs do not establish vehicle safety'])
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    lines=['# Targeted Part B failure investigation','',
        f"Attempted {len(records)}/{len(plan['jobs'])}; returned {len(data)}; process/software failures {len(failures)}; reproducibility mismatches {len(integrity_failures)}.",'',
        '## Collision reproduction','']
    for row in traces:
        lanes=Counter(e['lane'] for e in row['events'])
        stable=sum(e['stable_green_through_recorded_history'] for e in row['events'])
        lines.append(f"- {row['id']}: {len(row['events'])} distinct collisions; exact physical counts match={row['outcomes_match_original']}; {stable} under stable green throughout available history; lanes={dict(lanes)}.")
    all_events=[e for row in traces for e in row['events']]
    lines.append(f"- Junction types from net XML: {dict(Counter((e['junction'] or {}).get('type','ordinary edge or unresolved') for e in all_events))}. Uncontrolled priority-junction collisions must not be attributed to a PPO signal command without further evidence.")
    lines+=['','## Runtime profiling','']
    for row in profiles:
        lines.append(f"- {row['id']}: worker wall {row['wall_s']:.1f}s, CPU {row['cpu_s']:.1f}s, outcomes match={row['outcomes_match_original']}.")
        lines.extend(f"  - {name}: {value['wall_s']:.2f}s cumulative wall, {value['calls']} calls." for name,value in sorted(row['components'].items(),key=lambda kv:kv[1]['wall_s'],reverse=True))
    lines+=['','## Longer drains','']
    for row in drains:
        lines.append(f"- {row['id']}: {row['completed_before']} → {row['completed_after']} completed; drained={row['fully_drained']}; remaining={row['remaining']}; original queue prefix matches={row['prefix_queue_series_matches_original']}.")
    lines+=['','## Intermediate load tests','',
        '| Area | Demand | Seed | Completed | Drained | Peak PCU | Pending | Collisions |',
        '|---|---:|---:|---:|---|---:|---:|---:|']
    for row in capacity:
        lines.append(f"| {row['area']} | {row['load']}× | {row['seed']} | {row['completion_fraction']:.1%} | {row['fully_drained']} | {row['peak_queue_pcu']:.1f} | {row['pending']} | {row['collisions']} |")
    lines+=['','## Extended ambulance pairs','']
    for row in paired:
        lines.append(f"- {row['pattern']} seed {row['seed']}: censored={row['ordinary_cost_censored']}; fully drained off/on={row['fully_drained_off_on']}; ordinary extra loss={row['ordinary_extra_time_loss_s']:.1f}s; recovery={row['recovery_minutes']} minutes.")
    lines+=['','## Limits','']+['- '+v for v in report['limits']]
    (folder/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Summary:',folder/'summary.json',flush=True)
    print('Failures:',len(failures),'integrity:',integrity_failures,flush=True)
    if integrity_failures:
        raise SystemExit(1)


if __name__=='__main__':
    main()
