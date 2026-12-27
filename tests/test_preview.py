import unittest
from types import SimpleNamespace as N
from unittest.mock import patch
from pathlib import Path
import tempfile
import json
from test_strategy import Mon, Move
from alakazam import preview
from alakazam.core import RunConfig


def mon(name, power=100, mult=1.):
    p=Mon(mult=mult); p.species=name; p.moves={'attack':Move(power=power)}
    p.level=50; p.stats={}; p.item=None; p.ability=None
    return p

class PreviewTests(unittest.TestCase):
    def test_config(self): RunConfig(agent='preview',opponent_agent='mega').validate()
    def test_90_lineups(self):
        own=[mon(str(i)) for i in range(6)]
        best,count=preview.choose(own,[mon('foe')],projector=lambda p:p)
        self.assertEqual(count,90); self.assertEqual(len(set(best[1])),4)
    def test_all_four(self):
        best,count=preview.choose([mon(str(i)) for i in range(4)],[mon('foe')],projector=lambda p:p)
        self.assertEqual(count,6); self.assertEqual(set(best[1]),set(range(4)))
    def test_invalid_roster(self):
        with self.assertRaises(ValueError): preview.choose([mon('one')], [mon('foe')])
    def test_empty_opponents(self):
        with self.assertRaises(ValueError): preview.choose([mon(str(i)) for i in range(6)], [])
    def test_attack_power(self):
        foe=mon('foe'); self.assertGreater(preview.strength(mon('big',120),foe,True),preview.strength(mon('small',40),foe,True))
    def test_immunity(self): self.assertEqual(preview.strength(mon('own'),mon('immune',mult=0),True),0)
    def test_no_opponent_move_access(self):
        class PublicMon(Mon):
            @property
            def moves(self): raise AssertionError('hidden moves read')
        self.assertGreater(preview.strength(PublicMon(),mon('own'),True,False),0)
    def test_roster_coverage(self):
        matrix=[[2,0],[2,0],[1,0],[1,0],[0,3],[0,2]]
        self.assertGreater(preview.score_lineup(matrix,(0,4),(1,5)),preview.score_lineup(matrix,(0,1),(2,3)))
    def test_better_leads(self):
        matrix=[[3,2],[2,3],[0,0],[0,0]]
        self.assertGreater(preview.score_lineup(matrix,(0,1),(2,3)),preview.score_lineup(matrix,(2,3),(0,1)))
    def test_mega_candidate(self):
        own=[mon(str(i),40) for i in range(6)]; evolved=mon('mega',200)
        result,count=preview.choose(own,[mon('foe')],projector=lambda p:evolved if p is own[3] else p)
        self.assertEqual(result[2],3); self.assertIn(3,result[1]); self.assertEqual(count,150)
    def test_command_and_flags(self):
        own=[mon(str(i)) for i in range(6)]
        battle=N(team={str(i):p for i,p in enumerate(own)},teampreview_opponent_team=[mon('foe')],battle_tag='test')
        command,record=preview.preview_order(battle,projector=lambda p:p)
        self.assertRegex(command,r'^/team [1-6]{4}$')
        self.assertEqual(sum(p._selected_in_teampreview for p in own),4)
        self.assertEqual([p.species for p in own if p._selected_in_teampreview],sorted(record['leads']+record['back']))
    def test_fallback_and_logging(self):
        class Base:
            def teampreview(self,battle): return '/team 1234'
        with patch('alakazam.preview.make_mega_player_class',return_value=Base), tempfile.TemporaryDirectory() as tmp:
            player=preview.make_preview_player_class('gen9championsvgc2026regmd')()
            player.decision_path=Path(tmp)/'decisions.jsonl'
            self.assertEqual(player.teampreview(N(battle_tag='test')),'/team 1234')
            row=json.loads((Path(tmp)/'preview.jsonl').read_text())
            self.assertTrue(row['fallback'])
    def test_other_formats_unchanged(self):
        class Base:
            def teampreview(self,battle): return '/team 123456'
        with patch('alakazam.preview.make_mega_player_class',return_value=Base):
            self.assertEqual(preview.make_preview_player_class('gen9ou')().teampreview(None),'/team 123456')
