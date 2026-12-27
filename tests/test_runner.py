import asyncio
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from alakazam.core import RunConfig
from alakazam.runner import run

class FakePlayer:
    instances = []
    fail = False
    def __init__(self, **options):
        self.options = options
        self.battles = {}
        self.ps_client = self
        self.stopped = False
        self.instances.append(self)
    async def battle_against(self, opponent, n_battles):
        if self.fail and self.battles:
            raise RuntimeError('mock failure')
        tag = str(len(self.battles))
        self.battles[tag] = types.SimpleNamespace(finished=True, won=True, turn=4)
    async def stop_listening(self):
        self.stopped = True

class RunnerTests(unittest.TestCase):
    def setUp(self):
        FakePlayer.instances.clear()
        FakePlayer.fail = False
        env = types.ModuleType('poke_env')
        env.LocalhostServerConfiguration = ('local', 'test')
        players = types.ModuleType('poke_env.player')
        players.RandomPlayer = players.MaxBasePowerPlayer = FakePlayer
        self.mods = patch.dict(sys.modules, {'poke_env':env, 'poke_env.player':players})
        self.mods.start(); self.addCleanup(self.mods.stop)
    def test_run_saves_each_battle_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp, patch('alakazam.runner.local_server_ready', return_value=True):
            root = Path(tmp)
            result = asyncio.run(run(RunConfig(count=2, output=root)))
            self.assertEqual(result['wins'], 2)
            out = next(root.iterdir())
            self.assertEqual(json.loads((out/'summary.json').read_text())['status'], 'completed')
            self.assertEqual(len((out/'battles.jsonl').read_text().splitlines()), 2)
            self.assertTrue(all(p.stopped for p in FakePlayer.instances))
    def test_failure_preserves_completed_results(self):
        FakePlayer.fail = True
        with tempfile.TemporaryDirectory() as tmp, patch('alakazam.runner.local_server_ready', return_value=True):
            root = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, 'mock failure'):
                asyncio.run(run(RunConfig(count=2, output=root)))
            data=json.loads((next(root.iterdir())/'summary.json').read_text())
            self.assertEqual((data['completed'], data['status']), (1,'interrupted'))
            self.assertTrue(all(p.stopped for p in FakePlayer.instances))
    def test_missing_server(self):
        with patch('alakazam.runner.local_server_ready', return_value=False):
            with self.assertRaisesRegex(RuntimeError,'port 8000'):
                asyncio.run(run(RunConfig()))
