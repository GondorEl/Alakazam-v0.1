import json
import unittest
from types import SimpleNamespace as N
from alakazam.diagnostics import plain, mon_snapshot, battle_snapshot, ranked_options


def pair(msg,a='protect',b='hit'):
    return N(message=msg, first_order=N(order=N(id=a)), second_order=N(order=N(id=b)))


class DiagnosticTests(unittest.TestCase):
    def test_own_stats(self):
        p=N(species='test',stats={'spe':123},current_hp=30,max_hp=100,moves={})
        self.assertEqual(mon_snapshot(p,True)['stats']['spe'],123)
    def test_opponent_stats_not_recorded(self):
        p=N(stats={'spe':123},current_hp=30,max_hp=100,moves={})
        self.assertTrue({'stats','current_hp','max_hp'}.isdisjoint(mon_snapshot(p)))
    def test_missing_slots(self):
        self.assertIsNone(mon_snapshot(None))
        self.assertEqual(battle_snapshot(N(active_pokemon=[None,None]))['allies'],[None,None])
    def test_revealed_move(self):
        p=N(moves={'hit':N(id='hit',base_power=80)})
        self.assertEqual(mon_snapshot(p)['moves'][0]['base_power'],80)
    def test_state_serializable(self):
        b=N(fields={N.__name__:1},active_pokemon=[N(types=[N(name='WATER')])])
        self.assertEqual(json.loads(json.dumps(battle_snapshot(b)))['allies'][0]['types'],['WATER'])
    def test_stable_ties(self):
        a,b=pair('a'),pair('b')
        r=ranked_options([(a,2),(b,2)],a)
        self.assertEqual([p['selected'] for p in r['top_candidates']],[True,False])
    def test_support_outside_top(self):
        a,b=pair('attack','hit'),pair('guard','wideguard')
        r=ranked_options([(a,2),(b,1)],a,limit=1)
        self.assertEqual(r['best_by_support_move']['wideguard']['score'],1)
        self.assertEqual(len(r['top_candidates']),1)
    def test_nonfinite(self):
        self.assertIsNone(plain(float('nan')))
