from unittest import TestCase
from unittest.mock import Mock,patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from saarathi.env import SaarathiHubEnv


class WarmupPhysicalTime(TestCase):
    def test_reset_warms_up_sixty_seconds_at_each_supported_step(self):
        for dt in (1.,.5,.2):
            with self.subTest(dt=dt),patch('saarathi.env.STEP_LENGTH_S',dt):
                env=SaarathiHubEnv.__new__(SaarathiHubEnv)
                env._started,env.episode,env.seed_base=False,0,10
                env._start_sumo=Mock(side_effect=lambda seed:setattr(env,'t',0.))
                env._sim_step=Mock(side_effect=lambda:setattr(env,'t',env.t+dt))
                env._obs=Mock(return_value=[0.])
                obs,_=env.reset(seed=123)
                self.assertAlmostEqual(env.t,60.,places=7)
                self.assertEqual(env._sim_step.call_count,round(60/dt))
                env._start_sumo.assert_called_once_with(123)
