import copy
import unittest
from summarize_ambulance_routes import assess


class AmbulanceAcceptanceTests(unittest.TestCase):
    def test_collision_or_censoring_prevents_acceptance(self):
        row = dict(metrics=dict(collisions=0, teleports=0, unfinished_vehicles=0),
                   regular_unfinished=0, regular_loss={'car': 20}, ambulance={'arrival': '200'})
        result = {'runs': [copy.deepcopy(row), copy.deepcopy(row)]}
        self.assertTrue(assess(result)['acceptance_passed'])
        result['runs'][0]['metrics']['collisions'] = 1
        self.assertFalse(assess(result)['acceptance_passed'])
        result['runs'][0]['metrics']['collisions'] = 0
        result['runs'][0]['metrics']['junction_collisions'] = 1
        self.assertFalse(assess(result)['acceptance_passed'])
        result['runs'][0]['metrics']['junction_collisions'] = 0
        result['runs'][1]['ambulance']['arrival'] = '-1'
        self.assertFalse(assess(result)['acceptance_passed'])


if __name__ == '__main__':
    unittest.main()
