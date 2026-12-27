"""V0.3.1: approximate turn-order-aware scoring, not a turn simulator."""
from collections import Counter
from dataclasses import dataclass
from math import floor
from types import SimpleNamespace
from .strategy import hp, stage, make_player_class
from .damage import (ZERO, raw_stat, distribution, mean, outcome, evaluate_damage,
                     damage_score, DamageEvaluation, describe)


def token(value):
    return ''.join(c for c in str(getattr(value, 'name', value) or '').lower() if c.isalnum())


def has(conditions, name):
    return any(token(k)==name for k in (conditions or {}))


def speeds(mon, champions, own=False, tailwind=False):
    """A discrete prior over unknown Speed; weights are not learned probabilities."""
    if mon is None: return (0,)
    known=(getattr(mon,'stats',None) or {}).get('spe') if own else None
    if isinstance(known,(int,float)) and known>0:
        values=[known]
    else:
        base=mon.base_stats.get('spe',80); level=getattr(mon,'level',None) or 50
        values=[]
        for points in (0,8,32):
            neutral=base+20+points if champions else (2*base+31+2*points)*level//100+5
            for nature in (.9,1.,1.1): values.append(floor(neutral*nature))
    factor=stage(mon.boosts.get('spe',0))
    if tailwind: factor*=2
    if token(getattr(mon,'status',None))=='par': factor*=.5
    if token(getattr(mon,'item',None))=='choicescarf': factor*=1.5
    return tuple(max(1,floor(v*factor)) for v in values)


def before(a,pa,b,pb,trick_room=False):
    """Estimated chance A acts first, conditional on the chosen moves executing."""
    if pa!=pb: return float(pa>pb)
    count=0.
    for x in a:
        for y in b:
            count += .5 if x==y else float(x<y if trick_room else x>y)
    return count/(len(a)*len(b))


def scale(dist, chance):
    """Mixture with a no-action outcome."""
    chance=max(0.,min(1.,chance)); out=Counter({0.:1-chance})
    for damage,p in dist: out[damage]+=p*chance
    return tuple(sorted((d,p) for d,p in out.items() if p>0))


def priority(move):
    return int(getattr(move,'priority',0) or 0)


def proxy_moves(mon):
    # A weak generic STAB prior, not a claim that a particular move is known.
    category='PHYSICAL' if mon.base_stats.get('atk',80)>=mon.base_stats.get('spa',80) else 'SPECIAL'
    return [SimpleNamespace(base_power=75,category=SimpleNamespace(name=category),type=t,
                accuracy=1.,id='unrevealed_stab_proxy',priority=0,target=SimpleNamespace(name='NORMAL'))
            for t in mon.types if t is not None]


@dataclass(frozen=True)
class Threat:
    move: str='none'
    priority: int=0
    rolls: tuple=(ZERO,ZERO)
    confidence: float=0.


def predict_threat(foe,allies,champions):
    if hp(foe)<=0: return Threat()
    revealed=[m for m in (getattr(foe,'moves',{}) or {}).values()
              if m.base_power>0 and m.category.name in ('PHYSICAL','SPECIAL')
              and getattr(m,'id','') not in ('fakeout','firstimpression')
              and getattr(m,'current_pp',1)!=0]
    candidates=[]
    for move,confidence in [(m,.75) for m in revealed]+[(m,.35) for m in proxy_moves(foe)]:
        kind=token(getattr(move,'target',None))
        if kind in ('alladjacentfoes','alladjacent','all'):
            count=sum(hp(p)>0 for p in allies)
            spread=.75 if count>1 or kind in ('alladjacent','all') else 1.
            options=[tuple(distribution(foe,move,p,champions,spread,True) for p in allies)]
        elif kind in ('normal','adjacentfoe','any','randomnormal',''):
            options=[tuple(distribution(foe,move,p,champions,ally=True) if j==i else ZERO for j,p in enumerate(allies)) for i in range(2) if hp(allies[i])>0]
        else: continue
        for rolls in options:
            value=sum(outcome(d,ZERO,hp(p))[0]+.3*outcome(d,ZERO,hp(p))[1] for d,p in zip(rolls,allies))
            candidates.append((value*confidence,Threat(getattr(move,'id','unknown'),priority(move),rolls,confidence)))
    return max(candidates,key=lambda x:x[0])[1] if candidates else Threat()


class TurnContext:
    def __init__(self,battle,champions,move_class):
        self.allies=battle.active_pokemon; self.foes=battle.opponent_active_pokemon
        self.remaining=tuple(hp(p) for p in self.foes)
        self.tr=has(getattr(battle,'fields',{}),'trickroom')
        self.ally_tw=has(getattr(battle,'side_conditions',{}),'tailwind')
        self.foe_tw=has(getattr(battle,'opponent_side_conditions',{}),'tailwind')
        self.a_speed=[speeds(p,champions,True,self.ally_tw) for p in self.allies]
        self.f_speed=[speeds(p,champions,False,self.foe_tw) for p in self.foes]
        self.threats=[predict_threat(p,self.allies,champions) for p in self.foes]
        self.move_class=move_class; self.cache={}

    def action(self,order,evaluation,slot):
        key=slot,id(order)
        if key in self.cache: return self.cache[key]
        move=order.order
        if not isinstance(move,self.move_class) or hp(self.allies[slot])<=0:
            result=(evaluation,(0.,0.),0.)
        else:
            first=tuple(before(self.a_speed[slot],priority(move),self.f_speed[j],t.priority,self.tr) if self.remaining[j]>0 else 0. for j,t in enumerate(self.threats))
            incoming=[scale(t.rolls[slot],(1-first[j])*t.confidence) for j,t in enumerate(self.threats)]
            risk=outcome(*incoming,hp(self.allies[slot]))[1]
            # Damp the risk rather than treating a guessed enemy action as certain.
            adjusted=DamageEvaluation(tuple(scale(d,1-.65*risk) for d in evaluation.rolls),evaluation.utility)
            result=(adjusted,first,risk)
        self.cache[key]=result; return result

    def score(self,first_order,second_order,a,b):
        x,first,_=self.action(first_order,a,0); y,second,_=self.action(second_order,b,1)
        score=damage_score(x,y,self.remaining)
        for j,t in enumerate(self.threats):
            if self.remaining[j]<=0: continue
            # Reward an early KO, especially when that foe threatens substantial damage.
            early=outcome(scale(x.rolls[j],first[j]),scale(y.rolls[j],second[j]),self.remaining[j])[1]
            threat=sum(outcome(d,ZERO,hp(p))[0] for d,p in zip(t.rolls,self.allies))
            score+=early*(.12+.35*min(1.,threat)*t.confidence)
        return score

    def details(self,first_order,second_order,a,b):
        x,first,risk1=self.action(first_order,a,0); y,second,risk2=self.action(second_order,b,1)
        return {'trick_room':self.tr,'ally_tailwind':self.ally_tw,'opponent_tailwind':self.foe_tw,
                'ally_speed_ranges':[[min(v),max(v)] for v in self.a_speed],
                'opponent_speed_ranges':[[min(v),max(v)] for v in self.f_speed],
                'ally_first_estimates':[first,second], 'estimated_pre_action_ko_risk':[risk1,risk2],
                'predicted_foe_moves':[t.move for t in self.threats],
                'threat_confidence_weights':[t.confidence for t in self.threats],
                'risk_adjusted_damage':describe(x,y,self.remaining)}


def make_speed_player_class(battle_format):
    champions=battle_format.startswith('gen9champions')
    def evaluator(*args): return evaluate_damage(*args,champions=champions)
    def context(battle,move_class): return TurnContext(battle,champions,move_class)
    return make_player_class(evaluator,damage_score,'SpeedPlayer',describe,context)
