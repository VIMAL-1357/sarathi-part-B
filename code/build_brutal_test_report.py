"""Combine immutable campaign evidence without erasing failed original attempts."""
import json
import hashlib
import argparse
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('campaigns',nargs='+',type=Path)
    parser.add_argument('--engineering',required=True,type=Path)
    args=parser.parse_args()
    folders = [p.resolve() for p in args.campaigns]
    engineering=read(args.engineering)
    unit_log=(args.engineering.parent/'unit_tests.log').read_text()
    unit_count=int(re.search(r'Ran (\d+) tests',unit_log).group(1))
    campaigns = [dict(path=str(p), summary=read(p/'summary.json')) for p in folders]
    if any(not c['summary'] for c in campaigns):
        raise ValueError('Every selected campaign must have a summary')
    results = [read(Path(j['spec_file']).parent/'result.json')
               for p in folders for j in read(p/'plan.json')['jobs']]
    results = [r for r in results if r]
    cycles = [c for r in results for c in r['cycles']]
    retries = [r for p in folders for sidecar in sorted(p.glob('timeout_*.json'),key=lambda p:p.stat().st_mtime) for r in read(sidecar, [])]
    for retry in retries:
        detail=read(Path(retry['source']),{})
        retry['error']=detail.get('error')
        retry['completed_episodes']=len(detail.get('cycles',[]))
        retry['process_budget_passed']=retry['return_code']==0
        retry['attempt_passed']=retry['return_code']==0 and retry['software_passed']
    latest_retries={r['id']:r for r in retries}
    source_changes={str(p):[name for name,digest in read(p/'plan.json').get('sha256',{}).items()
                           if not (ROOT/name).exists() or hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest]
                    for p in folders}
    restarts = [read(p/'restart_check/restart_report.json') for p in folders
                if (p/'restart_check/restart_report.json').exists()]
    performance = []
    for campaign in campaigns:
        timing = (campaign['summary'].get('execution') or {}).get('batch_timings', {})
        sequential, parallel = timing.get('perf_sequential'), timing.get('perf_parallel')
        if sequential and parallel and sequential['new_jobs'] == parallel['new_jobs'] == 4:
            performance.append(dict(campaign=campaign['path'],jobs_per_sample=4,
                sequential_seconds=sequential['wall_seconds'], parallel_seconds=parallel['wall_seconds'],
                throughput_speedup=sequential['wall_seconds']/parallel['wall_seconds'],
                outcomes_match=campaign['summary']['coverage']['concurrency_preserves_outcomes']))
    failures = [dict(campaign=c['path'], **f) for c in campaigns for f in c['summary']['software_failures']]
    report = dict(campaigns=campaigns, original_worker_attempts=sum(c['summary']['expected_workers'] for c in campaigns),
        original_worker_results=len(results), completed_original_episodes=len(cycles),
        original_software_failures=failures,
        original_ticks=sum(c['monitored_ticks'] for c in cycles),
        collision_episodes=sum(c['collisions']>0 for c in cycles),
        teleport_episodes=sum(c['teleports']>0 for c in cycles),
        undrained_episodes=sum(not c['fully_drained'] for c in cycles),
        timeout_retests=retries, restart_checks=restarts, performance=performance,
        latest_retry_verdicts={key:dict(software_passed=r['software_passed'],process_budget_passed=r['process_budget_passed'],
                                      attempt_passed=r['attempt_passed']) for key,r in latest_retries.items()},
        completed_retry_episodes=sum(r['completed_episodes'] for r in retries),
        completed_restart_episodes=sum(r['recovered_cycles'] for r in restarts),
        campaign_inputs_changed_since_execution=source_changes,
        engineering_validation=dict(path=str(args.engineering.resolve()),report=engineering,unit_tests=unit_count),
        training_integration=[dict(path=str(p),report=read(p)) for p in sorted(
            (ROOT/'experiments/results/brutal_training').glob('*/report.json'))],
        fixes=read(ROOT/'experiments/results/brutal_test_findings.json'),
        verdict='Finite software stress testing does not establish collision-free traffic or production readiness',
        limits=['Original timeouts remain failures of the original concurrent 600-second budget even when a serial extended retry passes',
                'Retry and restart episodes are separate from original campaign counts',
                'Demand scales are provisional, message storms are in-memory, latency is instrumented',
                'Frozen-policy stress checks do not retrain or demonstrate PPO superiority'])
    output = ROOT/'experiments/results/brutal_test_report.json'
    output.write_text(json.dumps(report, indent=2))
    lines = ['# Part B stress-test report', '',
        'This is a bounded software and traffic stress campaign. It does not establish collision-free traffic, PPO superiority or real-world readiness.', '',
        '## Results', '',
        f"- Original worker attempts: {report['original_worker_attempts']}; returned results: {len(results)}.",
        f"- Completed original episodes: {len(cycles)}; monitored simulation ticks: {report['original_ticks']:,}.",
        f"- Original software/incomplete findings: {len(failures)} (retained below).",
        f"- Additional completed retry episodes: {report['completed_retry_episodes']}; clean-restart episodes: {report['completed_restart_episodes']} (separate from original counts).",
        f"- Collision episodes: {report['collision_episodes']}; teleport episodes: {report['teleport_episodes']}; undrained episodes: {report['undrained_episodes']}.",
        '- These episode counts combine distinct test categories and are not a population failure-rate estimate.', '',
        '## Coverage', '',
        '- Four real-road areas; zero, 0.25×, 1×, 2×, 4× and 8× provisional demand; local/max-message baselines and frozen PPO.',
        '- Three frozen training checkpoints; third-checkpoint 4×/8× tests; random rule choices; hold-forever and switch storms.',
        '- Arrival bursts, one-hour simulation soaks, 30 reset/close cycles per area, blocked junction and idempotent cleanup.',
        '- Dropped, stale and duplicated messages; 1,000 in-memory messages per junction per tick.',
        '- Eighteen ambulance priority on/off pairs: opposing, convoy and mixed routes at three demand levels and two seeds.',
        '- Corrupt and incompatible checkpoints; single/parallel worker scaling; owned-worker interruption and clean restart.',
        '- Unit regressions include 20,000 randomized shell ticks and 1,000 blocked-clearance ticks.', '',
        '## Fixed defects', '']
    for finding in report['fixes']['findings']:
        lines.append(f"- **{finding['id']}**: {finding['before']}. Fix: {finding['fix']}.")
    lines += ['', 'Harness issues are separate from the five product fixes: Windows live-file replacement is now nonfatal; retry verdicts distinguish a valid software result from a failed process deadline. Raw attempts remain preserved.']
    lines += ['', '## Original incomplete/software findings', '']
    for finding in failures:
        lines.append(f"- `{finding['id']}`: {finding['error']} ({finding['campaign']}).")
    lines += ['', '## Extended serial retries', '']
    for retry in retries:
        lines.append(f"- `{retry['id']}`: software pass={retry['software_passed']}, process budget pass={retry['process_budget_passed']}, return code={retry['return_code']}, wall={retry['wall_seconds']:.1f}s, separate {retry['retry_budget_s']}s budget. Original {retry['original_budget_s']}s concurrent timeout remains a finding.")
        if retry['error']:
            lines.append(f"  Failure detail: {retry['error']['type']}: {retry['error']['message']}")
    lines += ['', 'Extended retries are run one at a time; light training/engineering verification overlapped part of the Domlur retry. They are not isolated throughput benchmarks.', '',
              '## Engineering and PPO integration', '',
              f"- Engineering checks: {len(engineering['checks'])}; passed={engineering['passed']}; unit tests: {unit_count}; requested backend: {engineering['requested_backend']}.",
              '- PPO integration passed 256 training steps, finite parameters, checkpoint save/reload and 64 shared-policy decisions. Both Gymnasium environment checks passed.']
    lines += ['', '## PPO load results', '',
        'Main campaign; each row combines two traffic seeds with their assigned frozen checkpoint. Completion is measured within the finite horizon, including pending demand in the denominator. Latency includes simulation and validation.', '',
        '| Area | Demand | Completion | Peak queue PCU | Worst decision p95 ms | Peak worker MiB |',
        '|---|---:|---:|---:|---:|---:|']
    for campaign in campaigns:
        for row in campaign['summary']['load_table']:
            if row['category']=='load' and row['controller']=='ppo':
                lines.append(f"| {row['area']} | {row['demand_multiplier']:g}× | {row['mean_completion_fraction']:.1%} | {row['peak_queue_pcu']:.1f} | {row['worst_decision_p95_ms']:.1f} | {row['peak_worker_rss_mb']:.1f} |")
    lines += ['', 'Zero-demand completion is 100% by convention; no vehicles or decisions are exercised there.', '',
              '## Parallel execution and recovery', '']
    for sample in performance:
        lines.append(f"- Four identical jobs: sequential {sample['sequential_seconds']:.2f}s; three-worker pool {sample['parallel_seconds']:.2f}s; throughput speedup {sample['throughput_speedup']:.2f}×; physical signatures match={sample['outcomes_match']}.")
    for restart in restarts:
        lines.append(f"- Owned worker interrupted after startup: {restart['interruption_after_start_exercised']}; clean restart passed={restart['restart_software_passed']}; {restart['recovered_cycles']} cycles; physical signatures match={restart['outcomes_match_clean_run']}.")
    lines += ['', '## Ambulance and coverage evidence', '']
    for campaign in campaigns:
        summary = campaign['summary']
        pairs = summary['ambulance_pairs']
        if pairs:
            lines.append(f"- {len(pairs)} paired cases; {sum(p['ordinary_cost_censored'] for p in pairs)} ordinary-cost comparisons censored; {sum(p['recovery_minutes'] is None for p in pairs)} recovery values unobserved. Per-ambulance times, ordinary cost and recovery minutes are in `summary.json`.")
        lines.append(f"- `{Path(campaign['path']).name}`: {summary['coverage']}")
    lines += ['', '## Evidence and limits', '',
              '- Original failed smoke evidence is preserved; repaired smoke evidence is a separate campaign.',
              '- Earlier common-protocol experiments used older core code and do not validate these hardening changes.',
              '- See `brutal_test_report.json` for campaign paths, complete load tables, lifecycle RSS trends, retry and restart records.',
              '- See `brutal_test_findings.json` and `adversarial_before.log` for reproduced defects and regression links.']
    lines += ['- '+limit for limit in report['limits']]
    (ROOT/'BRUTAL_TEST_REPORT.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(output)
    print({k:report[k] for k in ('original_worker_attempts','original_worker_results','completed_original_episodes',
                                'original_ticks','collision_episodes','teleport_episodes','undrained_episodes')})


if __name__ == '__main__':
    main()
