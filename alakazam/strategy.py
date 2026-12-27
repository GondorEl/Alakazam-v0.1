"""V0.2 transparent doubles heuristics; scores are not damage calculations."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Evaluation:
    damage: tuple[float, float] = (0., 0.)
    utility: float = 0.


def hp(mon):
    return max(0., min(1., float(mon.current_hp_fraction))) if mon is not None else 0.


def stage(n):
    n = max(-6, min(6, n))
    return (2+n)/2 if n >= 0 else 2/(2-n)


def stat(mon, key):
    # Base stats are intentionally used for both sides, not hidden opponent EVs.
    return (2 * mon.base_stats.get(key, 80) + 30) * stage(mon.boosts.get(key, 0))


def hit(user, move, target, spread=1.):
    if user is None or target is None or move.base_power <= 0:
        return 0.
    category = move.category.name
    if category not in ('PHYSICAL', 'SPECIAL'):
        return 0.
    atk, defense = ('atk','def') if category == 'PHYSICAL' else ('spa','spd')
    mult = target.damage_multiplier(move.type)
    stab = 1.5 if move.type in user.types else 1.
    acc = 1. if move.accuracy is True else float(move.accuracy)
    if acc > 1: acc /= 100
    if getattr(user.status, 'name', '') == 'BRN' and category == 'PHYSICAL':
        stab *= .5
    # Rough fraction of target HP at similar levels. No exact stat/roll claim.
    return max(0., min(3., .004 * move.base_power * stat(user,atk)/max(1.,stat(target,defense)) * stab * mult * spread * acc))


def danger(mon, foes):
    if mon is None: return 0.
    return sum(max([mon.damage_multiplier(t) for t in foe.types if t is not None] or [1.]) for foe in foes if foe is not None)


def evaluate(order, slot, allies, foes, forced, move_class, pokemon_class):
    obj = order.order
    user = allies[slot]
    if isinstance(obj, pokemon_class):
        gain = danger(user, foes)-danger(obj, foes) if user is not None else 0.
        if forced or user is None:
            return Evaluation(utility=.22*hp(obj)-.06* danger(obj,foes))
        # Only reward meaningful defensive improvements, with a switching cost.
        return Evaluation(utility=.14*gain + .10*(hp(obj)-hp(user))-.24)
    if not isinstance(obj, move_class) or user is None:
        return Evaluation()
    target = order.move_target
    bonus = .035 if order.mega else 0.
    if order.terastallize or order.z_move or order.dynamax:
        bonus -= .12  # not modeled yet; conserve these resources
    if obj.category.name == 'STATUS':
        # Deliberately limited support: no claims of advanced Protect/field planning.
        return Evaluation(utility=bonus + (.035 if obj.id in ('protect','detect') else 0.))
    if target in (1,2):
        d = [0.,0.]; d[target-1] = hit(user,obj,foes[target-1]); return Evaluation(tuple(d),bonus)
    if target in (-1,-2):
        return Evaluation(utility=bonus - 1.5*min(hp(allies[-target-1]),hit(user,obj,allies[-target-1])))
    kind = getattr(obj.target,'name','')
    if kind in ('ALL_ADJACENT_FOES','ALL_ADJACENT','ALL'):
        targets = sum(p is not None for p in foes) + (allies[1-slot] is not None if kind in ('ALL_ADJACENT','ALL') else 0)
        spread = .75 if targets > 1 else 1.
        penalty = 1.5*min(hp(allies[1-slot]),hit(user,obj,allies[1-slot],spread)) if kind in ('ALL_ADJACENT','ALL') else 0.
        return Evaluation(tuple(hit(user,obj,p,spread) for p in foes),bonus-penalty)
    if kind == 'RANDOM_NORMAL':
        n = max(1,sum(p is not None for p in foes))
        return Evaluation(tuple(hit(user,obj,p)/n for p in foes),bonus)
    return Evaluation(utility=bonus)


def joint_score(a,b,remaining):
    score = a.utility+b.utility
    for x,y,h in zip(a.damage,b.damage,remaining):
        if h <= 0: continue
        total = x+y
        # Favor useful damage and finishing weakened targets, not excess damage.
        score += min(total,h) + .25*min(1.,total/h) + (.20 if total >= h else 0.)
    return score


def make_player_class(evaluator=evaluate, scorer=joint_score, agent_name="Heuristic", describer=None, context_factory=None, battle_evaluator=False):
    from poke_env.player import RandomPlayer
    from poke_env.player.battle_order import DoubleBattleOrder
    from poke_env.battle.double_battle import DoubleBattle
    from poke_env.battle.move import Move
    from poke_env.battle.pokemon import Pokemon
    import json
    from .diagnostics import battle_snapshot, ranked_options
    from pathlib import Path

    class HeuristicPlayer(RandomPlayer):
        decision_path = None
        def choose_move(self,battle):
            if not isinstance(battle, DoubleBattle):
                return super().choose_move(battle)
            try:
                pairs = DoubleBattleOrder.join_orders(*battle.valid_orders)
                if not pairs:
                    return super().choose_move(battle)
                allies, foes = battle.active_pokemon, battle.opponent_active_pokemon
                remaining = tuple(hp(p) for p in foes)
                cache = {}
                context = context_factory(battle,Move) if context_factory else None
                def get(order,slot):
                    key = (slot,id(order))
                    if key not in cache:
                        args = (order,slot,allies,foes,battle.force_switch[slot],Move,Pokemon)
                        cache[key] = evaluator(*args, battle=battle) if battle_evaluator else evaluator(*args)
                    return cache[key]
                def score(pair):
                    a,b = get(pair.first_order,0),get(pair.second_order,1)
                    return context.score(pair.first_order,pair.second_order,a,b) if context else scorer(a,b,remaining)
                scored = []
                def tracked_score(pair):
                    value = score(pair)
                    scored.append((pair,value))
                    return value
                best = max(pairs,key=tracked_score)
                record = {'battle_id':battle.battle_tag,'turn':battle.turn,'choice':best.message,'score':round(score(best),4),'candidates':len(pairs),'fallback':False}
                if describer:
                    record['damage_estimates'] = describer(get(best.first_order,0),get(best.second_order,1),remaining)
                    record['estimate_note'] = 'Conditional on both actions occurring; opponent stats and omitted mechanics are uncertain.'
                if context:
                    record['turn_order'] = context.details(best.first_order,best.second_order,get(best.first_order,0),get(best.second_order,1))
            except Exception as exc:
                best = super().choose_move(battle)
                record = {'battle_id':battle.battle_tag,'turn':battle.turn,'choice':best.message,'fallback':True,'error':f'{type(exc).__name__}: {exc}'}
                print(agent_name+' fallback:',record['error'],flush=True)
            if self.decision_path:
                # Diagnostics must not alter the selected action or trigger a random fallback.
                try:
                    record['state'] = battle_snapshot(battle)
                    if not record['fallback']:
                        record['alternatives'] = ranked_options(scored,best)
                except Exception as exc:
                    record['diagnostics_error'] = f'{type(exc).__name__}: {exc}'
                with Path(self.decision_path).open('a',encoding='utf-8') as file:
                    file.write(json.dumps(record)+'\n')
            return best
    return HeuristicPlayer
