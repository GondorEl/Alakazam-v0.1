"""Observational diagnostics only; never used to select an action."""
from collections.abc import Mapping
from math import isfinite

SUPPORT = {'protect','detect','fakeout','wideguard','trickroom','imprison','tailwind','grassyglide'}


def plain(x):
    if x is None or isinstance(x,(str,bool,int)): return x
    if isinstance(x,float): return x if isfinite(x) else None
    if isinstance(x,Mapping): return {str(getattr(k,'name',k)):plain(v) for k,v in x.items()}
    if isinstance(x,(tuple,list,set,frozenset)): return [plain(v) for v in x]
    return str(getattr(x,'name',x))


def get(obj, name):
    try: return getattr(obj,name,None)
    except Exception: return None


def move_snapshot(move):
    return {k:plain(get(move,k)) for k in ('id','type','category','base_power','accuracy','priority','target','current_pp')}


def mon_snapshot(mon, own=False):
    if mon is None: return None
    keys=('species','level','types','current_hp_fraction','status','ability','item','boosts','effects','first_turn','protect_counter','fainted','base_stats')
    out={k:plain(get(mon,k)) for k in keys}
    # Do not infer or retrieve unrevealed opponent stats, moves or team imports.
    if own:
        out.update({k:plain(get(mon,k)) for k in ('stats','current_hp','max_hp')})
    moves=get(mon,'moves') or {}
    out['moves']=[move_snapshot(m) for m in moves.values()] if isinstance(moves,Mapping) else []
    return out


def battle_snapshot(battle):
    return {'allies':[mon_snapshot(p,True) for p in (get(battle,'active_pokemon') or [])],
            'opponents':[mon_snapshot(p) for p in (get(battle,'opponent_active_pokemon') or [])],
            **{k:plain(get(battle,k)) for k in ('weather','fields','side_conditions','opponent_side_conditions','force_switch','can_mega_evolve')}}


def action_names(pair):
    return {str(get(get(get(pair,k),'order'),'id') or '').lower() for k in ('first_order','second_order')}


def ranked_options(scored, chosen, limit=5):
    # Stable ranking preserves the engine's original tie-breaking order.
    ranked=sorted(scored,key=lambda x:x[1],reverse=True)
    def entry(pair,score):
        return {'choice':pair.message,'score':round(score,6),'selected':pair is chosen}
    support={}
    for pair,score in ranked:
        for name in sorted(action_names(pair)&SUPPORT):
            if name not in support: support[name]=entry(pair,score)
    return {'top_candidates':[entry(p,s) for p,s in ranked[:limit]],'best_by_support_move':support}
