import unittest
from test_strategy import Mon, Move, order
from alakazam.damage import (damage_rolls, raw_stat, distribution, outcome, ZERO, mean,
                             evaluate_damage, damage_score, DamageEvaluation, describe)
from alakazam.core import RunConfig

class DamageTests(unittest.TestCase):
    def test_reference_range(self):
        rolls=damage_rolls(50,120,146,152,1.5)
        self.assertEqual((len(rolls),min(rolls),max(rolls)),(16,66,78))
    def test_immunity(self): self.assertEqual(damage_rolls(50,100,100,100,effectiveness=0),(0,)*16)
    def test_burn(self): self.assertLess(max(damage_rolls(50,100,100,100,burned=True)),max(damage_rolls(50,100,100,100)))
    def test_spread(self): self.assertLess(max(damage_rolls(50,100,100,100,spread=.75)),max(damage_rolls(50,100,100,100)))
    def test_own_stats(self):
        p=Mon(); p.stats={'atk':199}; p.max_hp=207
        self.assertEqual(raw_stat(p,'atk',True,True),199)
        self.assertEqual(raw_stat(p,'hp',True,True),207)
        self.assertEqual(raw_stat(p,'atk',True,False),128)
    def test_foe_hp_percent_not_raw(self):
        p=Mon(); p.max_hp=100; p.base_stats['hp']=100
        self.assertEqual(raw_stat(p,'hp',True),183)
    def test_accuracy(self):
        a,b=Mon(),Mon(); x=distribution(a,Move(accuracy=.5),b,True); y=distribution(a,Move(),b,True)
        self.assertAlmostEqual(mean(x),mean(y)/2); self.assertAlmostEqual(sum(p for _,p in x),1.)
    def test_ko(self):
        x=((0.,.25),(.6,.75))
        self.assertAlmostEqual(outcome(x,x,1.)[1],.5625)
        self.assertAlmostEqual(outcome(x,ZERO,.5)[1],.75)
    def test_overkill(self):
        self.assertAlmostEqual(outcome(((1.,1.),),((1.,1.),),.3)[0],.3)
    def test_joint_scoring(self):
        a=DamageEvaluation((((.3,1.),),ZERO)); b=DamageEvaluation((ZERO,((.3,1.),)))
        self.assertGreater(damage_score(a,a,(.5,1)),damage_score(a,b,(.5,1)))
    def test_targeting(self):
        a=[Mon(),Mon()]; b=[Mon(mult=0),Mon(mult=2)]
        x=evaluate_damage(order(Move(),1),0,a,b,False,Move,Mon,True)
        y=evaluate_damage(order(Move(),2),0,a,b,False,Move,Mon,True)
        self.assertGreater(damage_score(y,DamageEvaluation(),(1,1)),damage_score(x,DamageEvaluation(),(1,1)))
        self.assertEqual(describe(x,y,(1,1))[0]['joint_ko_probability'],0)
    def test_ally_damage(self):
        a=[Mon(),Mon()]; b=[Mon(),Mon()]
        x=evaluate_damage(order(Move(kind='ALL_ADJACENT')),0,a,b,False,Move,Mon,True)
        y=evaluate_damage(order(Move(kind='ALL_ADJACENT_FOES')),0,a,b,False,Move,Mon,True)
        self.assertLess(x.utility,y.utility)
    def test_agent_config(self): RunConfig(agent='damage',opponent_agent='heuristic').validate()
