import unittest
from enum import Enum
from types import SimpleNamespace as N
from functools import partial
from unittest.mock import patch
from test_strategy import Mon, Move, order
from alakazam import damage, mechanics
from alakazam.core import RunConfig

class Type(Enum):
    NORMAL=1; FLYING=2; WATER=3; GRASS=4; FIRE=5; GROUND=6

class MechanicsTests(unittest.TestCase):
    def test_baseline_unchanged(self):
        a,b=Mon(),Mon(); m=Move()
        self.assertEqual(mechanics.distribution(a,m,b,True),damage.distribution(a,m,b,True))
    def test_aerilate_conversion(self):
        a,b=Mon((Type.FLYING,)),Mon(); a.ability='aerilate'
        m=Move(power=90,type=Type.NORMAL)
        self.assertEqual(mechanics.modifiers(a,m,b)[:2],(Type.FLYING,108))
        b.damage_multiplier=lambda t: 2 if t==Type.FLYING else 0
        self.assertGreater(damage.mean(mechanics.distribution(a,m,b,True)),0)
        self.assertEqual(damage.mean(damage.distribution(a,m,b,True)),0)
    def test_aerilate_exclusion(self):
        a=Mon(); a.ability='aerilate'; m=Move(type=Type.NORMAL); m.id='weatherball'
        self.assertEqual(mechanics.modifiers(a,m,Mon())[:2],(Type.NORMAL,100))
    def test_water_bubble(self):
        a=Mon(('water',)); a.ability='waterbubble'; m=Move(type='water')
        self.assertEqual(mechanics.modifiers(a,m,Mon())[2],2)
        self.assertGreater(damage.mean(mechanics.distribution(a,m,Mon(),True)),1.9*damage.mean(damage.distribution(a,m,Mon(),True)))
    def test_water_bubble_and_mystic_water(self):
        a=Mon(('water',)); a.ability='waterbubble'; a.item='mysticwater'
        self.assertEqual(mechanics.modifiers(a,Move(type='water',power=85),Mon())[1:3],(102,2))
    def test_water_bubble_fire_defense(self):
        b=Mon(); b.ability='waterbubble'
        self.assertEqual(mechanics.modifiers(Mon(),Move(type='fire'),b)[2],.5)
    def test_mold_breaker(self):
        a,b=Mon(),Mon(); a.ability='moldbreaker'; b.ability='waterbubble'
        self.assertEqual(mechanics.modifiers(a,Move(type='fire'),b)[2],1)
    def test_tough_claws_contact_only(self):
        a=Mon(); a.ability='toughclaws'; m=Move(power=80); m.flags={'contact'}
        self.assertEqual(mechanics.modifiers(a,m,Mon())[1],104)
        m.flags=set(); self.assertEqual(mechanics.modifiers(a,m,Mon())[1],80)
    def test_grassy_terrain_grounded(self):
        a=Mon(('grass',)); m=Move(type='grass',power=120)
        self.assertEqual(mechanics.modifiers(a,m,Mon(),('GRASSY_TERRAIN',))[1],156)
        a.types=('grass','flying'); self.assertEqual(mechanics.modifiers(a,m,Mon(),('GRASSY_TERRAIN',))[1],120)
    def test_grassy_terrain_earthquake(self):
        m=Move(type='ground'); m.id='earthquake'
        self.assertEqual(mechanics.modifiers(Mon(),m,Mon(),('grassyterrain',))[1],50)
        m.id='highhorsepower'; self.assertEqual(mechanics.modifiers(Mon(),m,Mon(),('grassyterrain',))[1],100)
    def test_assault_vest(self):
        b=Mon(); b.item='assaultvest'; m=Move(); m.category=N(name='SPECIAL')
        self.assertEqual(mechanics.modifiers(Mon(),m,b)[3],1.5)
        m.category=N(name='PHYSICAL'); self.assertEqual(mechanics.modifiers(Mon(),m,b)[3],1)
    def test_unknown_items_not_inferred(self):
        a,b=Mon(),Mon(); a.item='unknown_item'; b.ability=None
        self.assertEqual(mechanics.modifiers(a,Move(),b)[1:],(100,1,1,1))
    def test_distribution_injection(self):
        a,b=[Mon(('water',)),Mon()],[Mon(),Mon()]; a[0].ability='waterbubble'; m=Move(type='water')
        x=damage.evaluate_damage(order(m,1),0,a,b,False,Move,Mon,True)
        y=damage.evaluate_damage(order(m,1),0,a,b,False,Move,Mon,True,distribution_fn=mechanics.distribution)
        self.assertGreater(damage.mean(y.rolls[0]),damage.mean(x.rolls[0]))
    def test_factory_uses_battle_fields(self):
        with patch('alakazam.mechanics.make_player_class') as factory:
            mechanics.make_mechanics_player_class('gen9championsvgc2026regmd')
            evaluate=factory.call_args.args[0]
            self.assertTrue(factory.call_args.kwargs['battle_evaluator'])
            a,b=[Mon(('grass',)),Mon()],[Mon(),Mon()]; m=Move(type='grass')
            args=(order(m,1),0,a,b,False,Move,Mon)
            x=evaluate(*args,battle=N(fields={})); y=evaluate(*args,battle=N(fields={'GRASSY_TERRAIN':0}))
            self.assertGreater(damage.mean(y.rolls[0]),damage.mean(x.rolls[0]))
    def test_config(self): RunConfig(agent='mechanics',opponent_agent='damage').validate()
