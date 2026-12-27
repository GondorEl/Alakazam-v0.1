"""Champions-only projection of our own Mega Evolution on the selected turn.
Uses public species data and the player's own request stats; no opponent set access.
"""
from functools import lru_cache, partial
from statistics import median_low
from .mechanics import distribution, ident
from .damage import evaluate_damage, damage_score, describe
from .strategy import make_player_class, hp

STATS = ('atk','def','spa','spd','spe')


def project_stat(observed, before, after):
    """Level-50 Champions stats: base + SP + 20, then nature rounding.
    Infer plausible unchanged investment/nature combinations from the observed stat.
    Return the median-low projected value, or a neutral delta fallback.
    """
    if not isinstance(observed, int) or observed <= 0:
        return after+28
    values = [((after+20+sp)*nature)//100
              for nature in (90,100,110) for sp in range(33)
              if ((before+20+sp)*nature)//100 == observed]
    return median_low(values) if values else max(1, observed+after-before)


@lru_cache(maxsize=256)
def mega_entry(gen, species, item):
    from poke_env.data import GenData
    dex = GenData.from_gen(gen).pokedex
    entries = [dex[k] for k in (species+'mega',species+'megax',species+'megay',species+'megaz') if k in dex]
    matched = [e for e in entries if item and item in {ident(x) for x in ([e.get('requiredItem','')] + list(e.get('requiredItems') or []))}]
    if len(matched)==1:
        return matched[0]
    if len(entries)==1 and not entries[0].get('requiredItem') and not entries[0].get('requiredItems'):
        return entries[0]
    return None


class Projection:
    def __init__(self, mon, entry):
        self.original = mon
        self.base_stats = entry['baseStats']
        self.stats = dict(getattr(mon,'stats',None) or {})
        for key in STATS:
            self.stats[key] = project_stat(self.stats.get(key), mon.base_stats[key], self.base_stats[key])
        type_class = type(mon.types[0])
        self.types = tuple(type_class[t.upper()] for t in entry['types']) if type_class is not str else tuple(t.lower() for t in entry['types'])
        self.ability = ident(entry['abilities']['0'])

    def __getattr__(self, name):
        return getattr(self.original, name)


def project(mon, lookup=mega_entry):
    if mon is None or getattr(mon,'level',None)!=50:
        return mon
    try:
        entry = lookup(mon.gen, ident(mon.species), ident(mon.item))
        if entry is None or entry['baseStats']['hp'] != mon.base_stats['hp']:
            return mon
        return Projection(mon,entry)
    except (AttributeError,KeyError,TypeError,IndexError,ValueError,ImportError):
        # Unsupported forms/data: retain the unmodified observation.
        return mon


def evaluate(order,slot,allies,foes,forced,move_class,pokemon_class,champions,fields=(),lookup=mega_entry):
    active = list(allies)
    if champions and getattr(order,'mega',False) and isinstance(order.order,move_class):
        active[slot] = project(active[slot],lookup)
    fn=partial(distribution,fields=fields)
    return evaluate_damage(order,slot,active,foes,forced,move_class,pokemon_class,champions,distribution_fn=fn)


class MegaContext:
    def __init__(self,battle,champions):
        self.battle=battle
        self.champions=champions
        self.remaining=tuple(hp(p) for p in battle.opponent_active_pokemon)

    def score(self,first,second,a,b):
        return damage_score(a,b,self.remaining)

    def details(self,first,second,a,b):
        projections=[]
        for slot,order in enumerate((first,second)):
            if not getattr(order,'mega',False):
                continue
            mon=self.battle.active_pokemon[slot]
            predicted=project(mon) if self.champions else mon
            projections.append({'slot':slot+1,'species':getattr(mon,'species',None),
                                'applied':predicted is not mon,
                                'before_stats':getattr(mon,'stats',None),
                                'projected_stats':getattr(predicted,'stats',None),
                                'projected_ability':getattr(predicted,'ability',None),
                                'projected_types':[ident(t) for t in getattr(predicted,'types',())]})
        return {'mega_projections':projections}


def make_mega_player_class(battle_format):
    champions=battle_format.startswith('gen9champions')
    def evaluator(*args,battle):
        return evaluate(*args,champions=champions,fields=tuple(battle.fields))
    return make_player_class(evaluator,damage_score,'MegaPlayer',describe,
                             context_factory=lambda battle,move: MegaContext(battle,champions),
                             battle_evaluator=True)
