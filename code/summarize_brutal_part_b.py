"""Stress verdicts, load/resource tables, ambulance costs and coverage limits."""
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from saarathi.recovery import queue_recovery


def signature(cycle):
    return tuple(cycle[k] for k in ('scheduled','completed','running','pending','collisions','teleports'))


def nonfinite(value):
    if isinstance(value,float):
        return not math.isfinite(value)
    if isinstance(value,dict):
        return any(nonfinite(v) for v in value.values())
    if isinstance(value,list):
        return any(nonfinite(v) for v in value)
    return False


def main():
    folder = Path(sys.argv[1])
    plan = json.loads((folder/'plan.json').read_text())
    progress = json.loads((folder/'progress.json').read_text())
    data, failures, grouped, lifecycle = {}, [], defaultdict(list), []
    for row in progress:
        path = Path(row['spec_file']).parent/'result.json'
        if not path.exists():
            failures.append(dict(id=row['id'],error='No worker result',log=str(path.parent/'run.log')))
            continue
        result = json.loads(path.read_text())
        data[row['id']] = result
        if nonfinite(result):
            failures.append(dict(id=row['id'],error='Nonfinite numerical telemetry',log=str(path)))
        if not result['software_passed']:
            failures.append(dict(id=row['id'],error=result['error'],log=str(path.parent/'run.log')))
        for cycle in result['cycles']:
            grouped[(row['category'],row['area'],row['load'],row['controller'],result['spec'].get('message_fault'))].append((result,cycle))
        if row['category']=='lifecycle':
            rss = [c['memory'].get('rss_mb') for c in result['cycles'] if 'rss_mb' in c['memory']]
            lifecycle.append(dict(id=row['id'],cycles=len(result['cycles']),first_rss_mb=rss[0] if rss else None,
                last_rss_mb=rss[-1] if rss else None,range_mb=max(rss)-min(rss) if rss else None,
                note='Observed working-set trend, not a proof of leak absence'))
    load_table = []
    for (category,area,load,controller,fault), values in grouped.items():
        completed = sum(c['completed'] for _,c in values)
        load_table.append(dict(category=category,area=area,controller=controller,message_fault=fault,
            demand_multiplier=load,episodes=len(values),
            mean_completion_fraction=statistics.mean(c['completed']/c['scheduled'] if c['scheduled'] else 1. for _,c in values),
            conditional_completed_delay_s=sum((c['completed_delay_s'] or 0)*c['completed'] for _,c in values)/completed if completed else None,
            maximum_pending=max(c['pending'] for _,c in values),
            collision_episodes=sum(c['collisions']>0 for _,c in values),
            teleport_episodes=sum(c['teleports']>0 for _,c in values),undrained_episodes=sum(not c['fully_drained'] for _,c in values),
            peak_queue_pcu=max(c['peak_queue_pcu'] for _,c in values),
            worst_decision_p95_ms=max(c['decision_p95_ms'] for _,c in values),
            worst_base_step_p95_ms=max(c['sim_step_p95_ms'] for _,c in values),
            peak_worker_rss_mb=max((r['memory'].get('peak_rss_mb',0) for r,_ in values),default=0)))
    fallback = []
    controls = [r for r in data.values() if r['spec']['category']=='message_fallback_control' and r['software_passed']]
    for reference in controls:
        for result in data.values():
            if result['spec'].get('message_fault') in ('drop','stale') and result['software_passed']:
                fallback.append(dict(fault=result['spec']['message_fault'],
                    physical_outcome_matches_local=signature(reference['cycles'][0])==signature(result['cycles'][0])))
    pairs = defaultdict(dict)
    for result in data.values():
        s=result['spec']
        if s['category']=='ambulance' and result['software_passed']:
            pairs[(s['pattern'],s['load'],s['seed'])][s['priority']]=result
    ambulance=[]
    for (pattern,load,seed), pair in pairs.items():
        if set(pair)!={False,True}:
            continue
        off,on=pair[False]['cycles'][0],pair[True]['cycles'][0]
        expected=[v.get('id') for v in ET.parse(pair[True]['spec']['routes']).getroot().findall('vehicle') if v.get('id','').startswith('emergency_')]
        by_id=[{v['id']:v for v in c['emergency_trips']} for c in (off,on)]
        durations={v:[float(d[v]['duration']) if v in d and float(d[v]['arrival'])>=0 else None for d in by_id] for v in expected}
        arrivals=[float(by_id[1][v]['arrival']) for v in expected if v in by_id[1] and float(by_id[1][v]['arrival'])>=0]
        last_arrival=max(arrivals) if len(arrivals)==len(expected) else None
        common=set(off['regular_loss'])&set(on['regular_loss'])
        recovery=queue_recovery(off['queues'],on['queues'],last_arrival,pair[True]['spec']['horizon'],
                                reference_drained=off['fully_drained'],treatment_drained=on['fully_drained'])
        ambulance.append(dict(pattern=pattern,load=load,seed=seed,durations_off_on_s=durations,
            ordinary_extra_time_loss_s=sum(on['regular_loss'][v]-off['regular_loss'][v] for v in common),
            ordinary_cost_censored=not(off['fully_drained'] and on['fully_drained']) or set(off['regular_loss'])!=set(on['regular_loss']),
            recovery_minutes=recovery/60 if recovery is not None else None,
            collisions_off_on=[off['collisions'],on['collisions']],teleports_off_on=[off['teleports'],on['teleports']]))
    perf={name:[r for r in data.values() if r['spec']['category']==name and r['software_passed']] for name in ('perf_sequential','perf_parallel')}
    perf_match=None
    if all(len(rows)==4 for rows in perf.values()):
        perf_match=len({signature(r['cycles'][0]) for rows in perf.values() for r in rows})==1
    coverage=dict(blocked_junction_exercised=any(c['clearance_extension_s']>0 for r in data.values() if r['spec']['category']=='blocker' for c in r['cycles']),
                  fallback_checks=fallback,concurrency_preserves_outcomes=perf_match)
    coverage['positive_load_cases_with_no_scheduled_traffic'] = [r['spec']['id'] for r in data.values()
        if r['spec']['category'] in ('load','third_model_overload') and r['spec']['load']>0
        and any(not c['scheduled'] for c in r['cycles'])]
    coverage['expected_rejections_missing'] = [j['id'] for j in plan['jobs'] if j.get('expected_errors')
        and not data.get(j['id'],{}).get('expected_rejection')]
    for case in coverage['expected_rejections_missing']:
        failures.append(dict(id=case,error='Expected invalid-checkpoint rejection was not observed'))
    for case in coverage['positive_load_cases_with_no_scheduled_traffic']:
        failures.append(dict(id=case,error='Positive-load test did not exercise scheduled traffic'))
    for check in fallback:
        if not check['physical_outcome_matches_local']:
            failures.append(dict(id='message_'+check['fault'],error='Fallback differs from local baseline'))
    if perf_match is False:
        failures.append(dict(id='concurrency',error='Parallel and sequential physical outcomes differ'))
    if any(j['category']=='blocker' for j in plan['jobs']) and not coverage['blocked_junction_exercised']:
        failures.append(dict(id='blocker',error='Blocked-clearance protection was not exercised'))
    report=dict(expected_workers=plan['expected_jobs'],finished_workers=len(data),software_failures=failures,
        all_software_checks_passed=len(data)==plan['expected_jobs'] and not failures,
        total_episodes=sum(len(r['cycles']) for r in data.values()),
        expected_input_rejections=[r['spec']['id'] for r in data.values() if r.get('expected_rejection')],
        monitored_ticks=sum(c['monitored_ticks'] for r in data.values() for c in r['cycles']),
        load_table=load_table,coverage=coverage,lifecycle=lifecycle,ambulance_pairs=ambulance,
        execution=json.loads((folder/'execution.json').read_text()) if (folder/'execution.json').exists() else None,
        runtime=json.loads((folder/'runtime.json').read_text()) if (folder/'runtime.json').exists() else None,
        limitations=['Finite campaign, not every possible test or deployment certification',
            'Demand multipliers refer to provisional scenario demand, not measured road capacity',
            'Message storms inject in-memory messages, not real network traffic',
            'Decision latency includes instrumentation; the scaling sample includes process startup and is not an inference-only benchmark',
            'Conditional completed-trip delays and censored ambulance costs are not all-trip performance claims',
            'Working-set observations and a four-job scaling sample do not prove leak absence or a production SLA'])
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    print('Software checks:',report['all_software_checks_passed'],'workers:',len(data),'episodes:',report['total_episodes'])
    print('Failures:',len(failures),'report:',folder/'summary.json')


if __name__=='__main__':
    main()
