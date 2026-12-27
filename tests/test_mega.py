import unittest
from unittest.mock import patch
from types import SimpleNamespace as N
from test_strategy import Mon, Move, order
from alakazam import mega, damage, mechanics
from alakazam.core import RunConfig


def mon():
    p=Mon(('dragon','flying'))
    p.level=50; p.gen=9; p.species='salamence'; p.item='salamencite'; p.ability='intimidate'
    p.base_stats={'hp':95,'atk':135,'def':80,'spa':110,'spd':80,'spe':100}
    p.stats={'hp':172,'atk':139,'def':100,'spa':162,'spd':100,'spe':167}
    return p

ENTRY={'baseStats':{'hp':95,'atk':145,'def':130,'spa':120,'spd':90,'spe':120},
       'types':['Dragon','Flying'],'abilities':{'0':'Aerilate'}}

class MegaTests(unittest.TestCase):
    def test_unchanged_base_stat(self):
        self.assertEqual(mega.project_stat(162,110,110),162)
    def test_stat_delta(self):
        self.assertGreaterEqual(mega.project_stat(162,110,120),171)
        self.assertLessEqual(mega.project_stat(162,110,120),173)
    def test_missing_stat(self): self.assertEqual(mega.project_stat(None,110,120),148)
    def test_projection_does_not_mutate(self):
        p=mon(); projected=mega.project(p,lambda *a:ENTRY)
        self.assertEqual(projected.ability,'aerilate'); self.assertEqual(p.ability,'intimidate')
        self.assertGreater(projected.stats['spa'],p.stats['spa'])
        self.assertEqual(p.stats['spa'],162)
    def test_unknown_form(self):
        p=mon(); self.assertIs(mega.project(p,lambda *a:None),p)
    def test_missing_data(self):
        p=mon(); self.assertIs(mega.project(p,lambda *a:{}),p)
    def test_non_level_50(self):
        p=mon(); p.level=100; self.assertIs(mega.project(p,lambda *a:ENTRY),p)
    def test_changed_hp_not_projected(self):
        p=mon(); e=dict(ENTRY,baseStats=dict(ENTRY['baseStats'],hp=100)); self.assertIs(mega.project(p,lambda *a:e),p)
    def test_hyper_voice_projection(self):
        p=mon(); foes=[Mon(),Mon()]; allies=[p,Mon()]
        for f in foes: f.damage_multiplier=lambda t: 1 if t=='flying' else 0
        m=Move(power=90,kind='ALL_ADJACENT_FOES',type='normal'); m.category=N(name='SPECIAL'); m.id='hypervoice'
        def ev(flag): return mega.evaluate(order(m,mega=flag),0,allies,foes,False,Move,Mon,True,lookup=lambda *a:ENTRY)
        self.assertGreater(damage.mean(ev(True).rolls[0]),0)
        self.assertEqual(damage.mean(ev(False).rolls[0]),0)
    def test_normal_action_same_as_mechanics(self):
        p=mon(); m=Move(type='dragon'); args=(order(m,1),0,[p,Mon()],[Mon(),Mon()],False,Move,Mon,True)
        self.assertEqual(mega.evaluate(*args),damage.evaluate_damage(*args,distribution_fn=mechanics.distribution))
    def test_config(self): RunConfig(agent='mega',opponent_agent='mechanics').validate()

    def test_context_reports_projection(self):
        p=mon(); battle=N(active_pokemon=[p,Mon()],opponent_active_pokemon=[Mon(),Mon()])
        ctx=mega.MegaContext(battle,True)
        with patch('alakazam.mega.project',return_value=mega.Projection(p,ENTRY)):
            info=ctx.details(order(Move(),mega=True),order(Move()),None,None)
        self.assertTrue(info['mega_projections'][0]['applied'])
        self.assertEqual(info['mega_projections'][0]['projected_ability'],'aerilate')
