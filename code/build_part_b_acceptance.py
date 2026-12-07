"""Map evidence to the locked B1-B5 scope without inventing new completion gates."""
import hashlib
import json
from pathlib import Path
from summarize_ambulance_routes import assess

ROOT = Path(__file__).resolve().parent


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    folder = ROOT / 'experiments/results'
    training = read(folder / 'multi_area/training/progress.json', [])
    stages = [r for r in training if r.get('mode') == 'train']
    held = [r for r in training if r.get('mode') == 'held_out_runtime_check']
    final = [dict(path=str(p), summary=read(p)) for p in sorted((folder / 'final_part_b').glob('*/summary.json'))]
    for batch in final:
        plan = read(Path(batch['path']).parent / 'plan.json', {})
        hashes = plan.get('input_sha256', {})
        changed = [name for name, digest in hashes.items()
                   if not (ROOT / name).exists() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
        batch['inputs_match_current_workspace'] = bool(hashes) and not changed
        batch['changed_or_missing_inputs'] = changed
        batch['evidence_note'] = 'Historical protocol results must not validate later source changes when hashes differ'
    ambulance_rows = read(folder / 'ambulance_route_coverage.json', {}).get('records', [])
    ppo_rows = read(folder / 'ppo_ambulance_summary.json', {}).get('records', [])
    sources = {Path(row['source']):'route_diagnostic' for row in ambulance_rows}
    sources.update({Path(row['source']):'ppo_integration' for row in ppo_rows})
    for name, cohort in [('ambulance_validation', 'historical_600s_pilot'), ('ambulance_drain_validation', 'early_drain_recheck')]:
        sources.update({p:cohort for p in (folder / name).glob('*/results.json')})
    costs = []
    for path, cohort in sources.items():
        row = read(path)
        outcome = assess(row)
        costs.append(dict(source=str(path), cohort=cohort, seed=row['seed'],
                          controller=row.get('controller', 'maxp'),
                          ambulance_time_off_s=row['ambulance_time_off_s'],
                          ambulance_time_on_s=row['ambulance_time_on_s'],
                          regular_extra_time_loss_s=row['extra_time_loss_s'],
                          ordinary_cost_censored=not outcome['fully_drained'] or not outcome['regular_populations_match'],
                          recovery_minutes=row['recovery_s'] / 60 if row.get('recovery_s') is not None else None,
                          recovery_censored=row.get('recovery_s') is None,
                          safety_clean=outcome['safety_clean'], fully_drained=outcome['fully_drained']))
    files = {
        'B1': ['src/saarathi/controllers.py', 'tests/test_safety.py'],
        'B2': ['src/saarathi/env.py', 'src/saarathi/local_env.py'],
        'B3': ['src/saarathi/messages.py', 'validate_communication_paths.py'],
        'B4': ['multi_area_pipeline.py', 'run_final_part_b.py', 'summarize_final_part_b.py'],
        'B5': ['src/saarathi/emergency.py', 'src/saarathi/recovery.py', 'pilot_ambulance.py', 'evaluate_ppo_ambulance.py']}
    report = dict(authority=dict(plan=str(ROOT.parent / 'FINAL_PLAN.md'),
                    plan_sha256=hashlib.sha256((ROOT.parent / 'FINAL_PLAN.md').read_bytes()).hexdigest()),
        implementation_evidence={key:dict(files=paths, present=all((ROOT/p).exists() for p in paths)) for key,paths in files.items()},
        B4_evidence=dict(training_areas=sorted({r['area'] for r in stages}),
                         training_seeds=sorted({r['seed'] for r in stages}),
                         archived_untrained_area_runs=len(held), frozen_training_is_preliminary=True,
                         final_protocol_batches=final),
        B5_paired_cost_table=costs,
        boundaries=['The locked A2 criterion permits Domlur stress-test reporting with every failure counted',
                    'A5 is one Old Airport Road field check in Part A; the extra Domlur calibration packet is optional evidence, not a new B1-B5 gate',
                    'File presence establishes implementation evidence, not research validation or vehicle safety',
                    'PPO ties and losses are valid outcomes; learning superiority is not required for completion',
                    'Conditional completed-trip delay must not be presented as uncensored all-trip delay',
                    'This report does not assert completion of A1-A7 or real-world deployment readiness'])
    out = folder / 'part_b_acceptance.json'
    out.write_text(json.dumps(report, indent=2))
    print('Implementation evidence:', ', '.join(k for k,v in report['implementation_evidence'].items() if v['present']))
    print('Frozen training:', report['B4_evidence']['training_seeds'], report['B4_evidence']['training_areas'])
    print('Ambulance paired cost rows:', len(costs), '(recovery reported in minutes)')
    print('Acceptance evidence:', out)


if __name__ == '__main__':
    main()
