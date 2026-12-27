"""V0.3.0: approximate single-hit damage rolls and joint KO probabilities.
Only uses information available to the acting player. Not a full simulator.
"""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, floor
from .strategy import hp, stage, evaluate, make_player_class

# Probability distributions: (fraction of max HP damaged, probability).
ZERO = ((0., 1.),)


def raw_stat(mon, key, champions, own=False):
    known = (getattr(mon, 'stats', None) or {}).get(key) if own else None
    if key == 'hp' and own:
        known = getattr(mon, 'max_hp', None) or known
    if isinstance(known, (float, int)) and known > 0:
        return int(known)
    base = mon.base_stats.get(key, 80)
    level = getattr(mon, 'level', None) or 50
    if key == 'hp' and base == 1:
        return 1
    # Neutral nature, estimated 8 SP in HP/defenses; for standard formats
    # estimate 84 EVs and 31 IVs. These are assumptions, not revealed stats.
    if champions:
        return base + 8 + (75 if key == 'hp' else 20)
    return floor((2*base + 31 + 21)*level/100) + (level+10 if key == 'hp' else 5)


def round_half_down(x):
    return ceil(x - .5)


def damage_rolls(level, power, attack, defense, stab=1., effectiveness=1., spread=1., burned=False):
    if power <= 0 or effectiveness <= 0:
        return (0,)*16
    base = ((2*level//5+2)*power*attack//max(1,defense))//50+2
    base = round_half_down(base*spread)
    return tuple(max(1, floor(floor(round_half_down(base*r//100*stab)*effectiveness)/(2 if burned else 1))) for r in range(85,101))


def distribution(user, move, target, champions, spread=1., ally=False, target_chance=1.):
    if user is None or target is None or hp(target)<=0 or move.base_power <= 0:
        return ZERO
    category = move.category.name
    if category not in ('PHYSICAL','SPECIAL'):
        return ZERO
    a,d = ('atk','def') if category == 'PHYSICAL' else ('spa','spd')
    attack = max(1, floor(raw_stat(user,a,champions,True)*stage(user.boosts.get(a,0))))
    defense = max(1, floor(raw_stat(target,d,champions,ally)*stage(target.boosts.get(d,0))))
    # Own stats come from the request; foe stats and max HP are estimates.
    maximum = raw_stat(target,'hp',champions,ally)
    accuracy = 1. if move.accuracy is True else float(move.accuracy)
    if accuracy>1: accuracy /= 100
    acc_stage = user.boosts.get('accuracy',0)-target.boosts.get('evasion',0)
    acc_stage = max(-6,min(6,acc_stage))
    if move.accuracy is not True:
        accuracy *= (3+acc_stage)/3 if acc_stage>=0 else 3/(3-acc_stage)
    accuracy = max(0.,min(1.,accuracy))*target_chance
    rolls = damage_rolls(50 if champions else (getattr(user,'level',None) or 50),int(move.base_power),attack,defense,
                         1.5 if move.type in user.types else 1.,target.damage_multiplier(move.type),spread,
                         category=='PHYSICAL' and getattr(user.status,'name','')=='BRN' and getattr(move,'id','')!='facade')
    weights = Counter()
    for dmg in rolls:
        weights[dmg/maximum] += accuracy/16
    weights[0.] += 1-accuracy
    return tuple(sorted((d,p) for d,p in weights.items() if p>0))


def mean(dist):
    return sum(d*p for d,p in dist)


@lru_cache(maxsize=8192)
def outcome(a,b,remaining):
    """Expected useful damage and conditional KO chance, assuming both act."""
    if remaining<=0: return 0.,0.
    useful = ko = 0.
    for x,p in a:
        for y,q in b:
            total=x+y; chance=p*q
            useful += min(total,remaining)*chance
            if total+1e-12>=remaining: ko+=chance
    return useful,min(1.,ko)


@dataclass(frozen=True)
class DamageEvaluation:
    rolls: tuple = (ZERO,ZERO)
    utility: float = 0.


def evaluate_damage(order,slot,allies,foes,forced,move_class,pokemon_class,champions,distribution_fn=distribution):
    obj=order.order; user=allies[slot]
    if not isinstance(obj,move_class) or user is None or obj.category.name=='STATUS':
        old=evaluate(order,slot,allies,foes,forced,move_class,pokemon_class)
        return DamageEvaluation(utility=old.utility)
    bonus=.035 if order.mega else 0.
    if order.terastallize or order.z_move or order.dynamax: bonus-=.12
    def roll(target,spread=1.,ally=False,chance=1.):
        return distribution_fn(user,obj,target,champions,spread,ally,chance)
    target=order.move_target
    if target in (1,2):
        ds=[ZERO,ZERO]; ds[target-1]=roll(foes[target-1]); return DamageEvaluation(tuple(ds),bonus)
    if target in (-1,-2):
        p=allies[-target-1]
        return DamageEvaluation(utility=bonus-1.5*outcome(roll(p,ally=True),ZERO,hp(p))[0])
    kind=getattr(obj.target,'name','')
    if kind in ('ALL_ADJACENT_FOES','ALL_ADJACENT','ALL'):
        partner=allies[1-slot]
        friendly=kind in ('ALL_ADJACENT','ALL')
        n=sum(hp(p)>0 for p in foes)+int(friendly and hp(partner)>0)
        spread=.75 if n>1 else 1.
        penalty=1.5*outcome(roll(partner,spread,True),ZERO,hp(partner))[0] if friendly else 0.
        return DamageEvaluation(tuple(roll(p,spread) for p in foes),bonus-penalty)
    if kind=='RANDOM_NORMAL':
        n=max(1,sum(hp(p)>0 for p in foes))
        return DamageEvaluation(tuple(roll(p,chance=1/n) for p in foes),bonus)
    return DamageEvaluation(utility=bonus)


def damage_score(a,b,remaining):
    score=a.utility+b.utility
    for x,y,h in zip(a.rolls,b.rolls,remaining):
        if h>0:
            useful,ko=outcome(x,y,h)
            score+=useful+.25*useful/h+.30*ko
    return score


def describe(a,b,remaining):
    return [{'target_slot':i+1,'remaining_hp_fraction':h,
             'first_expected_damage_fraction':round(mean(x),4),'second_expected_damage_fraction':round(mean(y),4),
             'first_ko_probability':round(outcome(x,ZERO,h)[1],4),'second_ko_probability':round(outcome(y,ZERO,h)[1],4),
             'joint_ko_probability':round(outcome(x,y,h)[1],4)}
            for i,(x,y,h) in enumerate(zip(a.rolls,b.rolls,remaining)) if h>0]


def make_damage_player_class(battle_format):
    champions=battle_format.startswith('gen9champions')
    def evaluator(*args): return evaluate_damage(*args,champions=champions)
    return make_player_class(evaluator,damage_score,'DamagePlayer',describe)
