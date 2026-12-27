"""V0.3.3: visible ability, item and terrain modifiers for single-hit estimates.
No opponent team access or prediction of unrevealed items or abilities.
The old damage agent remains unchanged. Multiplicative rounding is approximate.
"""
from collections import Counter
from functools import partial
from math import floor
from .damage import (ZERO, raw_stat, round_half_down, damage_rolls, evaluate_damage,
                     damage_score, describe)
from .strategy import hp, stage, make_player_class


def ident(value):
    return str(getattr(value,'name',value) or '').lower().replace('_','').replace(' ','').replace('-','')


def grounded(mon,fields):
    if 'gravity' in fields: return True
    if ident(getattr(mon,'item',None)) == 'ironball': return True
    effects = {ident(e) for e in (getattr(mon,'effects',None) or {})}
    if effects & {'smackdown','ingrain'}: return True
    return not ('flying' in {ident(t) for t in mon.types} or ident(getattr(mon,'ability',None)) == 'levitate'
                or ident(getattr(mon,'item',None)) == 'airballoon' or bool(effects & {'magnetrise','telekinesis'}))


def modifiers(user,move,target,fields=()):
    fields = {ident(f) for f in fields}
    ability = ident(getattr(user,'ability',None)); foe_ability = ident(getattr(target,'ability',None))
    item = ident(getattr(user,'item',None)); foe_item = ident(getattr(target,'item',None))
    move_type=move.type; power=float(move.base_power); atk=defense=effectiveness=1.
    # Normal-to-Flying conversion. Exclude moves whose own mechanics determine type.
    if ability=='aerilate' and ident(move_type)=='normal' and getattr(move,'id','') not in {'judgment','multiattack','naturalgift','revelationdance','technoblast','terrainpulse','weatherball','struggle'}:
        move_type='flying' if isinstance(move_type,str) else type(move_type)['FLYING']
        power*=1.2
    t=ident(move_type)
    if ability=='waterbubble' and t=='water': atk*=2
    if ability=='toughclaws' and 'contact' in (getattr(move,'flags',None) or ()): power*=1.3
    if item=='mysticwater' and t=='water': power*=1.2
    if 'grassyterrain' in fields:
        if t=='grass' and grounded(user,fields): power*=1.3
        if getattr(move,'id','') in {'earthquake','bulldoze','magnitude'} and grounded(target,fields): power*=.5
    if foe_item=='assaultvest' and move.category.name=='SPECIAL': defense*=1.5
    if foe_ability=='waterbubble' and t=='fire' and ability not in {'moldbreaker','teravolt','turboblaze'} and not getattr(move,'ignore_ability',False): atk*=.5
    return move_type,max(1,round_half_down(power)),atk,defense,effectiveness


def distribution(user, move, target, champions, spread=1., ally=False, target_chance=1., fields=()):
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
    move_type, power, atk_factor, def_factor, effectiveness_factor = modifiers(user,move,target,fields)
    attack = max(1,round_half_down(attack*atk_factor))
    defense = max(1,round_half_down(defense*def_factor))
    rolls = damage_rolls(50 if champions else (getattr(user,'level',None) or 50),power,attack,defense,
                         1.5 if move_type in user.types else 1.,target.damage_multiplier(move_type)*effectiveness_factor,spread,
                         category=='PHYSICAL' and getattr(user.status,'name','')=='BRN' and getattr(move,'id','')!='facade')
    weights = Counter()
    for dmg in rolls:
        weights[dmg/maximum] += accuracy/16
    weights[0.] += 1-accuracy
    return tuple(sorted((d,p) for d,p in weights.items() if p>0))



def make_mechanics_player_class(battle_format):
    champions=battle_format.startswith('gen9champions')
    def evaluator(*args,battle):
        fn=partial(distribution,fields=tuple(battle.fields))
        return evaluate_damage(*args,champions=champions,distribution_fn=fn)
    return make_player_class(evaluator,damage_score,'MechanicsPlayer',describe,battle_evaluator=True)
