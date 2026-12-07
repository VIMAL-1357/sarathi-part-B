import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


class FinalProtocolSummaryTests(TestCase):
    def run_summary(self, fail_one=False):
        rows = []
        for seed in range(10):
            for controller, training, improvement in [('maxp',None,0), ('message_maxp',None,0),
                    ('ppo',11,0), ('ppo',22,3), ('ppo',33,6)]:
                result = dict(routes_sha256=str(seed), scheduled_vehicles=100, completed=50+improvement,
                              completed_delay_s=10., running=50-improvement, collision_events=0,
                              teleports=0, fully_drained=False)
                rows.append(dict(status='complete', traffic_seed=seed, demand=1., controller=controller,
                                 training_seed=training, result=result))
        if fail_one:
            rows[4]['status'] = 'failed'
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'plan.json').write_text(json.dumps(dict(loads=[1.], traffic_seeds=list(range(10)),
                expected_jobs=50, scope='fixture', stress_policy='retain stress outcomes')))
            (folder / 'progress.json').write_text(json.dumps(rows))
            subprocess.run([sys.executable, str(ROOT / 'summarize_final_part_b.py'), str(folder)],
                           check=True, capture_output=True)
            return json.loads((folder / 'summary.json').read_text())

    def test_training_seeds_are_averaged_within_ten_traffic_pairs(self):
        report = self.run_summary()
        metric = report['paired_results'][0]['metrics']['completed']
        self.assertEqual(metric['paired_traffic_seeds'], 10)
        self.assertEqual(metric['interval_95'], [3., 3.])
        self.assertEqual(report['stress_runs'], 50)
        self.assertTrue(report['protocol_complete'])

    def test_operational_failure_prevents_complete_protocol_and_full_interval(self):
        report = self.run_summary(fail_one=True)
        metric = report['paired_results'][0]['metrics']['completed']
        self.assertEqual(report['recorded_jobs'], 50)
        self.assertEqual(report['operationally_complete'], 49)
        self.assertEqual(metric['paired_traffic_seeds'], 9)
        self.assertIsNone(metric['interval_95'])
        self.assertFalse(report['protocol_complete'])
