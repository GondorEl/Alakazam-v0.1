import unittest
from types import SimpleNamespace as N
from test_strategy import Mon, Move, order
from alakazam.core import RunConfig
from alakazam.damage import ZERO, DamageEvaluation, outcome
from alakazam.speed import speeds, before, scale, predict_threat, TurnContext


def mon(speed=100,hp=1.):
    p=Mon(hp=hp); p.stats={'spe':speed,'hp':175,'atk':100,'def':100,'spa':100,'spd':100}; p.max_hp=175
    p.base_stats['spe']=speed; p.moves={}; p.item=None
    return p


def battle(a,b,fields=(),side=(),opponent=()):
    return N(active_pokemon=a,opponent_active_pokemon=b,fields=fields,side_conditions=side,opponent_side_conditions=opponent)

class SpeedTests(unittest.TestCase):
    def test_known_speed(self): self.assertEqual(speeds(mon(),True,True),(100,))
    def test_unknown_speed(self):
        p=mon(); self.assertEqual((min(speeds(p,True)),max(speeds(p,True))),(108,167))
        self.assertEqual(len(speeds(p,True)),9)
    def test_speed_boost(self):
        p=mon(); p.boosts['spe']=1; self.assertEqual(speeds(p,True,True),(150,))
    def test_tailwind_paralysis(self):
        p=mon(); p.status=N(name='PAR'); self.assertEqual(speeds(p,True,True,True),(100,))
        self.assertEqual(speeds(p,True,True),(50,))
    def test_scarf(self):
        p=mon(); p.item='choicescarf'; self.assertEqual(speeds(p,True,True),(150,))
    def test_order(self): self.assertEqual(before((120,),0,(100,),0),1)
    def test_trick_room(self): self.assertEqual(before((120,),0,(100,),0,True),0)
    def test_priority_overrides_room(self): self.assertEqual(before((120,),1,(100,),0,True),1)
    def test_tie(self): self.assertEqual(before((100,),0,(100,),0),.5)
    def test_unknown_order(self): self.assertEqual(before((100,),0,(90,100,110),0),.5)
    def test_scale(self):
        d=scale(((1.,1.),),.25); self.assertEqual(outcome(d,ZERO,1.)[1],.25)
        self.assertAlmostEqual(sum(p for _,p in d),1.)
    def test_unknown_threat(self): self.assertEqual(predict_threat(mon(),[mon(),None],True).move,'unrevealed_stab_proxy')
    def test_revealed_threat(self):
        p=mon(); m=Move(power=150); m.id='revealed'; p.moves={'revealed':m}
        self.assertEqual(predict_threat(p,[mon(),None],True).move,'revealed')
    def test_preempt_reward(self):
        allies=[mon(200),mon(10)]; foes=[mon(50),None]
        c=TurnContext(battle(allies,foes),True,Move)
        a,b=order(Move(),1),order(Move(),1)
        attack=DamageEvaluation((((1.,1.),),ZERO)); idle=DamageEvaluation()
        self.assertGreater(c.score(a,b,attack,idle),c.score(order(Move(),1),order(Move(),1),idle,attack))
    def test_ko_before_action_risk(self):
        ally=mon(10,hp=.1); enemy=mon(150); m=Move(power=150); enemy.moves={'attack':m}
        c=TurnContext(battle([ally,None],[enemy,None]),True,Move)
        attack=DamageEvaluation((((1.,1.),),ZERO)); slow=order(Move(),1); fast=order(Move(),1); fast.order.priority=1
        self.assertGreater(c.action(slow,attack,0)[2],c.action(fast,attack,0)[2])
    def test_field_flags(self):
        c=TurnContext(battle([mon(),None],[mon(),None],fields=[N(name='TRICK_ROOM')],side=['tailwind']),True,Move)
        self.assertTrue(c.tr); self.assertTrue(c.ally_tw); self.assertFalse(c.foe_tw)
    def test_agent_config(self): RunConfig(agent='speed',opponent_agent='damage').validate()
