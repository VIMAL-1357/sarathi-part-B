"""Index paired PPO/priority evidence without equating it to training benefit."""
import json
from pathlib import Path

from summarize_ambulance_routes import assess

ROOT = Path(__file__).resolve().parent


def main():
    records = []
    for path in sorted((ROOT / 'experiments/results/ppo_ambulance').glob('*/results.json')):
        result = json.loads(path.read_text())
        records.append(dict(source=str(path), seed=result['seed'], model_sha256=result['model_sha256'],
                            routes_sha256=result['routes_sha256'], **assess(result),
                            ambulance_time_off_s=result['ambulance_time_off_s'],
                            ambulance_time_on_s=result['ambulance_time_on_s'],
                            extra_time_loss_s=result['extra_time_loss_s'], recovery_s=result['recovery_s'],
                            choices=[r['metrics']['choices'] for r in result['runs']],
                            priority_request_samples=[len(r['metrics']['priority_requests']) for r in result['runs']],
                            collisions=[r['metrics']['collisions'] for r in result['runs']],
                            junction_collisions=[r['metrics']['junction_collisions'] for r in result['runs']],
                            teleports=[r['metrics']['teleports'] for r in result['runs']]))
    report = dict(records=records, scope='Paired saved-policy integration checks; no evidence of PPO superiority is implied')
    out = ROOT / 'experiments/results/ppo_ambulance_summary.json'
    out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
