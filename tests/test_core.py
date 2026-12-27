import tempfile
import unittest
from pathlib import Path
from alakazam.core import (RunConfig, CHAMPIONS_FORMAT, read_team, make_run_dir,
                            append_result, summarize, write_json)

class CoreTests(unittest.TestCase):
    def test_default_config(self):
        self.assertEqual(RunConfig().validate().count, 1)
    def test_bad_count(self):
        for n in (0, -1, 1001):
            with self.subTest(n=n), self.assertRaises(ValueError):
                RunConfig(count=n).validate()
    def test_invalid_format(self):
        with self.assertRaises(ValueError): RunConfig(battle_format='bad format').validate()
    def test_custom_requires_two_teams(self):
        with self.assertRaises(ValueError): RunConfig(battle_format=CHAMPIONS_FORMAT, team='a').validate()
    def test_custom_accepts_teams(self):
        RunConfig(battle_format=CHAMPIONS_FORMAT, team='a', opponent_team='b').validate()
    def test_random_rejects_team(self):
        with self.assertRaises(ValueError): RunConfig(team='a').validate()
    def test_invalid_agent_timeout(self):
        for kwargs in ({'agent':'bad'}, {'timeout':1}):
            with self.assertRaises(ValueError): RunConfig(**kwargs).validate()
    def test_team_preserves_champions_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'team.txt'
            text='Pikachu\nEVs: 32 SpA / 32 Spe / 2 HP\n- Thunderbolt\n'
            path.write_text(text, encoding='utf-8-sig')
            self.assertEqual(read_team(str(path)), text)
    def test_bad_team_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'team.txt'; path.write_text('not a team')
            with self.assertRaises(ValueError): read_team(str(path))
    def test_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); a=make_run_dir(root); b=make_run_dir(root)
            self.assertNotEqual(a,b)
            rows=[append_result(a/'battles.jsonl', str(i), won, 3) for i,won in enumerate([True,False,None])]
            s=summarize(rows)
            self.assertEqual((s['wins'],s['losses'],s['ties']), (1,1,1))
            self.assertAlmostEqual(s['win_rate'],1/3)
            write_json(a/'summary.json', s)
            self.assertEqual(len((a/'battles.jsonl').read_text().splitlines()),3)
            self.assertTrue((a/'summary.json').exists())
    def test_empty_summary(self):
        self.assertIsNone(summarize([])['win_rate'])
