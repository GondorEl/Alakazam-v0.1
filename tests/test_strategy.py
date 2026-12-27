import unittest
from types import SimpleNamespace as N
from alakazam.strategy import Evaluation, joint_score, stage, hit, evaluate
from alakazam.core import RunConfig

class Mon:
    def __init__(self, types=('fire',), mult=1., hp=1.):
        self.types=types; self.mult=mult; self.current_hp_fraction=hp
        self.base_stats={'atk':100,'def':100,'spa':100,'spd':100}; self.boosts={}; self.status=None
    def damage_multiplier(self,t): return self.mult
class Move:
    def __init__(self, power=100, kind='NORMAL', type='fire', accuracy=1.):
        self.base_power=power; self.target=N(name=kind); self.type=type; self.accuracy=accuracy; self.category=N(name='PHYSICAL'); self.id='test'
def order(obj,target=0,mega=False):
    return N(order=obj,move_target=target,mega=mega,terastallize=False,z_move=False,dynamax=False)
class StrategyTests(unittest.TestCase):
    def test_immunity(self): self.assertEqual(hit(Mon(),Move(),Mon(mult=0)),0)
    def test_stab(self): self.assertAlmostEqual(hit(Mon(),Move(),Mon())/hit(Mon(('water',)),Move(),Mon()),1.5)
    def test_accuracy(self): self.assertAlmostEqual(hit(Mon(),Move(accuracy=.5),Mon()),.5*hit(Mon(),Move(),Mon()))
    def test_stages(self): self.assertEqual((stage(-2),stage(2)),(.5,2))
    def test_overkill(self):
        a=Evaluation((.8,0)); b=Evaluation((.5,0)); c=Evaluation((0,.5))
        self.assertGreater(joint_score(a,c,(.5,1)),joint_score(a,b,(.5,1)))
    def test_joint_finish(self):
        self.assertGreater(joint_score(Evaluation((.3,0)),Evaluation((.3,0)),(.5,1)),joint_score(Evaluation((.3,0)),Evaluation((0,.3)),(.5,1)))
    def test_spread_ally_penalty(self):
        allies=[Mon(),Mon()]; foes=[Mon(),Mon()]
        spread=evaluate(order(Move(kind='ALL_ADJACENT')),0,allies,foes,False,Move,Mon)
        safe=evaluate(order(Move(kind='ALL_ADJACENT_FOES')),0,allies,foes,False,Move,Mon)
        self.assertLess(spread.utility,safe.utility); self.assertEqual(spread.damage,safe.damage)
    def test_targeting(self):
        allies=[Mon(),Mon()]; foes=[Mon(mult=0),Mon(mult=2)]
        first=evaluate(order(Move(),1),0,allies,foes,False,Move,Mon)
        second=evaluate(order(Move(),2),0,allies,foes,False,Move,Mon)
        self.assertGreater(joint_score(second,Evaluation(),(1,1)),joint_score(first,Evaluation(),(1,1)))
    def test_config(self): RunConfig(agent='heuristic',opponent_agent='power').validate()
    def test_bad_opponent(self):
        with self.assertRaises(ValueError): RunConfig(opponent_agent='bad').validate()
