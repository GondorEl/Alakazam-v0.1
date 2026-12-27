import unittest
from test_speed import mon, battle
from test_strategy import Move, order
from alakazam.core import RunConfig
from alakazam.damage import DamageEvaluation, ZERO, damage_score
from alakazam.tactics import TacticalContext, protect_chance, blocked_priority, move_priority, grounded, CAP
from types import SimpleNamespace as N


def move(mid, power=100, priority=0, kind='NORMAL'):
    m=Move(power=power,kind=kind); m.id=mid; m.priority=priority
    if not power: m.category=N(name='STATUS')
    return m


def context(foe=None, fields=(), spread=False):
    foe=foe or mon(); foe.moves={'hit':move('hit',200,kind='ALL_ADJACENT_FOES' if spread else 'NORMAL')}
    a=mon(); a.first_turn=True; b=mon(); b.first_turn=True
    return TacticalContext(battle([a,b],[foe,None],fields=fields),True,Move)


class TacticsTests(unittest.TestCase):
    def test_config(self):
        RunConfig(agent='tactics',opponent_agent='damage').validate()
        RunConfig(agent='damage',opponent_agent='tactics').validate()
    def test_protect_repeat(self):
        a=mon(); self.assertEqual(protect_chance(a),1)
        a.protect_counter=1; self.assertAlmostEqual(protect_chance(a),1/3)
        a.protect_counter=2; self.assertAlmostEqual(protect_chance(a),1/9)
    def test_protect_reward(self):
        c=context(); p=order(move('protect',0,4)); idle=order(move('idle',0)); e=DamageEvaluation(utility=.035); z=DamageEvaluation()
        self.assertGreater(c.score(p,idle,e,z),c.score(idle,idle,z,z))
    def test_repeat_protect_reward(self):
        p=order(move('protect',0,4)); idle=order(move('idle',0)); e=DamageEvaluation(utility=.035); z=DamageEvaluation()
        a=context(); b=context(); b.allies[0].protect_counter=1
        self.assertGreater(a.score(p,idle,e,z),b.score(p,idle,e,z))
    def test_no_incoming_no_protect_bonus(self):
        c=TacticalContext(battle([mon(),mon()],[None,None]),True,Move)
        p=order(move('protect',0,4)); idle=order(move('idle',0))
        self.assertEqual(c.score(p,idle,DamageEvaluation(utility=.035),DamageEvaluation()),0.)
    def test_fakeout_first_turn(self):
        c=context(); o=order(move('fakeout',40,3),1); e=DamageEvaluation((((.2,1.),),ZERO))
        self.assertGreater(c.action(o,e,0).chance,0)
    def test_fakeout_late(self):
        c=context(); c.allies[0].first_turn=False; o=order(move('fakeout',40,3),1); e=DamageEvaluation((((.2,1.),),ZERO))
        a=c.action(o,e,0); self.assertEqual(a.kind,'failed'); self.assertEqual(a.evaluation.rolls,(ZERO,ZERO))
    def test_ghost_immunity(self):
        c=context(); c.foes[0].mult=0
        a=c.action(order(move('fakeout',40,3),1),DamageEvaluation(),0); self.assertEqual(a.reason,'type immunity')
    def test_flinch_immunity(self):
        c=context(); c.foes[0].ability='Inner Focus'; a=c.action(order(move('fakeout',40,3),1),DamageEvaluation(),0)
        self.assertEqual(a.chance,0); self.assertEqual(a.kind,'fakeout')
    def test_cloak(self):
        c=context(); c.foes[0].item='Covert Cloak'
        self.assertEqual(c.action(order(move('fakeout',40,3),1),DamageEvaluation(),0).chance,0)
    def test_armor_tail_partner(self):
        a,b=mon(),mon(); b.ability='Armor Tail'; u=mon()
        self.assertTrue(blocked_priority(move('fakeout',40,3),u,a,[a,b],{}))
        self.assertFalse(blocked_priority(move('attack',90,0),u,a,[a,b],{}))
    def test_psychic_terrain(self):
        a=mon(); u=mon(); fields=[N(name='PSYCHIC_TERRAIN')]
        self.assertTrue(blocked_priority(move('fakeout',40,3),u,a,[a,None],fields))
        a.types=('flying',); self.assertFalse(blocked_priority(move('fakeout',40,3),u,a,[a,None],fields))
    def test_grounded_gravity(self):
        a=mon(); a.ability='levitate'; self.assertFalse(grounded(a,{})); self.assertTrue(grounded(a,['gravity']))
    def test_grassy_glide(self):
        a=mon(); m=move('grassyglide',55,0)
        self.assertEqual(move_priority(m,a,['grassyterrain']),1); self.assertEqual(move_priority(m,a,{}),0)
    def test_wideguard_spread_only(self):
        a=context(spread=True); b=context(); p=order(move('wideguard',0,3)); idle=order(move('idle',0)); z=DamageEvaluation()
        self.assertGreater(a.score(p,idle,z,z),b.score(p,idle,z,z)); self.assertEqual(b.score(p,idle,z,z),0.)
    def test_double_guard_no_double_credit(self):
        c=context(spread=True); g=order(move('wideguard',0,3)); h=order(move('wideguard',0,3)); idle=order(move('idle',0)); z=DamageEvaluation()
        one=c.details(g,idle,z,z); both=c.details(g,h,z,z)
        self.assertEqual(one['tactical_bonus'],both['tactical_bonus']); self.assertGreater(both['double_guard_penalty'],0)
    def test_non_tactical_unchanged(self):
        c=context(); a,b=order(move('hit'),1),order(move('hit'),1); e=DamageEvaluation((((.4,1.),),ZERO))
        self.assertEqual(c.score(a,b,e,e),damage_score(e,e,c.remaining))
    def test_cap_and_logging(self):
        c=context(spread=True); g=order(move('wideguard',0,3)); z=DamageEvaluation(); idle=order(move('idle',0))
        d=c.details(g,idle,z,z); self.assertLessEqual(d['tactical_bonus'],CAP); self.assertEqual(d['final_score'],c.score(g,idle,z,z))
