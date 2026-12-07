"""Document supported replay controls and failed save/load controls separately."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from replay_checks import numeric_close
from summarize_brutal_part_b import signature

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def main():
    folder=Path(sys.argv[1]).resolve()
    progress=read(folder/'progress.json')
    rows=[]
    for entry in progress:
        if entry['mode']=='capture':
            continue
        path=Path(entry['spec'])
        if not (path.parent/'replay.json').exists():
            rows.append(dict(**entry,artifact_missing=True))
            continue
        result=read(path.parent/'replay.json')
        spec=read(path)
        # Recheck archived trajectories with the regression-tested comparator.
        archive=read(Path(spec['capture']))
        expected={f['time_s']:{k:v for k,v in f.items() if k!='command_index'} for f in archive['frames']}
        matching=all(numeric_close(frame,expected[frame['time_s']]) for frame in result['frames'])
        if matching!=result['trajectory_matches']:
            raise AssertionError('Comparator interpretation changed')
        rows.append(dict(mode=entry['mode'],area=spec['area'],variant=spec['variant'],
            snapshot_time=spec['snapshot_time'],return_code=entry['return_code'],
            initial_state_matches=result['initial_state_matches'],trajectory_matches=result['trajectory_matches'],
            target_collision_ticks=len(result['target_collisions']),
            first_target_collision_s=min((c['time_s'] for c in result['target_collisions']),default=None),
            target_collision_lanes=sorted({c['lane'] for c in result['target_collisions']}),
            removed_active_count=result['removed_active_count'],source=str(path.parent/'replay.json')))
    controls=[r for r in rows if r.get('variant')=='control' and r['mode']=='continue']
    variants=[r for r in rows if r.get('variant')!='control' and r['mode']=='continue']
    loaded=[r for r in rows if r.get('variant')=='control' and r['mode']=='replay']
    mechanisms=[]
    capture_matches=[]
    for area in ('old_airport_road','trinity'):
        case=folder/area/'capture'
        spec=read(case/'spec.json')
        source_result=read(Path(spec['source_spec']).parent/'result.json')
        captured_result=read(case/'result.json')
        capture_matches.append(dict(area=area,physical_counts_match=signature(source_result['cycles'][0])==signature(captured_result['cycles'][0]),
                                    queue_series_match=source_result['cycles'][0]['queues']==captured_result['cycles'][0]['queues']))
        archive=read(case/'capture.json')
        replay_spec=read(folder/area/f'{int(spec["save_times"][0])}_continuation_control'/'spec.json')
        pair=replay_spec['pair']
        collision_time=next(f['time_s'] for f in archive['frames'] if any(
            {c['collider'],c['victim']}==set(pair) for c in f['collisions']))
        before=next(f for f in archive['frames'] if f['time_s']==collision_time-4)
        at=next(f for f in archive['frames'] if f['time_s']==collision_time)
        poses=[before['vehicles'][v] for v in pair]
        mechanisms.append(dict(area=area,pair=pair,collision_time_s=collision_time,
            same_incoming_lane_four_seconds_before=poses[0]['lane']==poses[1]['lane'],
            before={v:before['vehicles'][v] for v in pair},at_collision={v:at['vehicles'][v] for v in pair},
            interpretation='Same incoming lane, different lateral positions and internal paths; candidate sublane/path interaction, not a proven calibrated correction'))
    provenance=read(folder/'provenance.json')
    changed=[name for name,digest in provenance['core_sha256_observed_at_end'].items()
             if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    report=dict(campaign=str(folder),attempts=len(progress),rows=rows,mechanisms=mechanisms,
        capture_reference_checks=capture_matches,
        continuation_controls_passed=sum(r['return_code']==0 and r['initial_state_matches'] and r['trajectory_matches'] for r in controls),
        continuation_controls_expected=len(controls),
        loaded_controls_matching=sum(r['initial_state_matches'] and r['trajectory_matches'] for r in loaded),
        loaded_controls_expected=len(loaded),
        continuation_removal_target_collisions=sum(r['target_collision_ticks']>0 for r in variants),
        continuation_removal_cases=len(variants),core_changes_since_capture=changed,
        numerical_tolerance=1e-7,production_safety_fix=False,
        official_save_load_reference='https://sumo.dlr.de/docs/Simulation/SaveAndLoad.html',
        limits=['SUMO save/load omits lane-change and some car-following internal state; loaded controls fail trajectory matching',
                'Trusted controls continue the origin process; external signal commands are replayed rather than recomputed',
                'Removal variants remove currently active surrounding vehicles; future scheduled traffic remains and RNG draw order may change',
                'Two pairs, two boundaries each; repeated collision ticks are not distinct collision events',
                'No network geometry, driving profile, checkpoint or signal timing was changed in production'])
    (folder/'summary.json').write_text(json.dumps(report,indent=2))
    (ROOT/'experiments/results/full_state_replay_report.json').write_text(json.dumps(report,indent=2))
    lines=['# Part B full-context collision replay','',
        f"Campaign: `{folder}`",'',
        f"- {len(progress)} capture/replay/continuation attempts in the final campaign.",
        f"- In-process continuation controls: {report['continuation_controls_passed']}/{len(controls)} match the original trajectories within 1e-7 numeric tolerance and reproduce the target collision.",
        f"- File-load controls: {report['loaded_controls_matching']}/{len(loaded)} match. These failed controls remain preserved; no causal claims use them.",
        f"- Removing active surrounding traffic: target-pair collisions persist in {report['continuation_removal_target_collisions']}/{len(variants)} trusted continuation variants, sometimes on a different internal lane or for a different duration.",
        '- This fixes the diagnostic reproduction method; it does not fix production collisions.', '',
        '## What the two pairs show','']
    for mechanism in mechanisms:
        lines.append(f"- {mechanism['area']}: `{mechanism['pair']}` collide at {mechanism['collision_time_s']:g}s. Both were on the same incoming lane four seconds earlier, at different lateral positions; they then enter different internal paths. This supports a sublane/path-interaction investigation rather than a timing-shell-only explanation.")
    lines+=['','## Controls and variants','',
        '| Area | Method | Boundary | Variant | Initial matches | Trajectory matches | Target collision ticks |',
        '|---|---|---:|---|---|---|---:|']
    for row in rows:
        lines.append(f"| {row['area']} | {row['mode']} | {row['snapshot_time']:g} | {row['variant']} | {row['initial_state_matches']} | {row['trajectory_matches']} | {row['target_collision_ticks']} |")
    lines+=['','## Why file-state replay is insufficient','',
        'RNG states and 17-digit precision were saved. Temporary traffic-light overrides were restored explicitly. Loaded trajectories still diverged. SUMO documents that lane-change state and some car-following model state are not saved: [official save/load documentation](https://sumo.dlr.de/docs/Simulation/SaveAndLoad.html).',
        'Two earlier harness campaigns remain archived: `2e6783260e8e` and `54a6032341de`. The final campaign corrects tuple/list comparison and replays controller commands at their recorded positions within each tick.', '',
        '## Next bounded experiment','',
        'Use the validated in-process controls to test one local lateral/path treatment at a time, followed by matched seeds and ordinary-traffic delay checks. Keep any geometry/driving changes in copied diagnostic scenarios until they are justified; collision suppression alone is not calibration.', '',
        '## Limits','']+['- '+v for v in report['limits']]
    (ROOT/'FULL_STATE_REPLAY_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(ROOT/'FULL_STATE_REPLAY_REPORT.md',flush=True)
    print('Continuation controls:',report['continuation_controls_passed'],'/',len(controls),
          'loaded controls:',report['loaded_controls_matching'],'/',len(loaded),flush=True)
    if (len(controls)!=4 or report['continuation_controls_passed']!=4 or changed
            or any(not (r['physical_counts_match'] and r['queue_series_match']) for r in capture_matches)
            or any(not r['target_collision_ticks'] for r in controls)):
        raise SystemExit(1)


if __name__=='__main__':
    main()
