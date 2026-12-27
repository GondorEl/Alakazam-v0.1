import unittest
from unittest.mock import patch
from test_speed import mon, battle
from test_strategy import Move, order
from alakazam.core import RunConfig
from alakazam.damage import DamageEvaluation, ZERO, damage_score
from alakazam.speed import TurnContext
from alakazam.speed_safe import SafeTurnContext, bounded_adjustment, MAX_ADJUSTMENT

class SafeSpeedTests(unittest.TestCase):
    def test_positive_cap(self):
        self.assertEqual(bounded_adjustment(1., 8.), MAX_ADJUSTMENT)
    def test_negative_cap(self):
        self.assertEqual(bounded_adjustment(8., 1.), -MAX_ADJUSTMENT)
    def test_small_adjustment(self):
        self.assertAlmostEqual(bounded_adjustment(1., 1.2), .05)
    def test_neutral(self):
        self.assertEqual(bounded_adjustment(1., 1.), 0.)
    def test_agent_config(self):
        RunConfig(agent='speed_safe', opponent_agent='damage').validate()
        RunConfig(agent='damage', opponent_agent='speed_safe').validate()
    def test_dominant_damage_cannot_be_reversed(self):
        # The largest possible difference in corrections is twice the cap.
        self.assertGreater(1.2 + bounded_adjustment(1.2, 0.),
                           1.0 + bounded_adjustment(1.0, 9.))
    def test_context_and_logging(self):
        c = SafeTurnContext(battle([mon(200), mon(10)], [mon(50), None]), True, Move)
        a, b = order(Move(), 1), order(Move(), 1)
        attack, idle = DamageEvaluation((((1., 1.),), ZERO)), DamageEvaluation()
        base = damage_score(attack, idle, c.remaining)
        score = c.score(a,b,attack,idle)
        self.assertLessEqual(abs(score-base), MAX_ADJUSTMENT+1e-12)
        details = c.details(a,b,attack,idle)
        self.assertAlmostEqual(details['final_score'], score)
        self.assertAlmostEqual(details['base_damage_score'], base)
        self.assertAlmostEqual(details['bounded_speed_adjustment'], score-base)
    def test_zero_change_matches_damage(self):
        c = SafeTurnContext(battle([mon(), None], [mon(), None]), True, Move)
        a,b = order(Move(),1),order(Move(),1)
        idle = DamageEvaluation()
        with patch.object(TurnContext, 'score', return_value=0.):
            self.assertEqual(c.score(a,b,idle,idle),0.)
