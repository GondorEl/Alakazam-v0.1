"""V0.3.2: bounded tactical utility on top of the V0.3.0 damage score.
Predicted enemy actions are hypotheses, not access to hidden team data.
"""
from dataclasses import dataclass
from .damage import ZERO, DamageEvaluation, damage_score, evaluate_damage, describe, outcome
from .speed import token, has, speeds, before, priority, predict_threat
from .strategy import hp, make_player_class

PROTECT = {'protect','detect','spikyshield','banefulbunker','kingsshield','obstruct','silktrap','burningbulwark'}
BLOCKERS = {'armortail','dazzling','queenlymajesty'}
SPREAD = {'alladjacentfoes','alladjacent','all'}
CAP = .75


def ability(mon):
    return token(getattr(mon,'ability',None))


def grounded(mon, fields):
    if mon is None: return False
    if has(fields,'gravity') or token(getattr(mon,'item',None))=='ironball': return True
    effects=getattr(mon,'effects',{})
    if any(has(effects,e) for e in ('smackdown','ingrain','roost')): return True
    return ('flying' not in {token(t) for t in mon.types} and ability(mon)!='levitate'
            and token(getattr(mon,'item',None))!='airballoon'
            and not any(has(effects,e) for e in ('magnetrise','telekinesis')))


def move_priority(move,user,fields):
    if token(getattr(move,'id',None))=='grassyglide':
        return int(has(fields,'grassyterrain') and grounded(user,fields))
    return priority(move)


def blocked_priority(move,user,target,foes,fields):
    if target is None or move_priority(move,user,fields)<=0: return False
    if any(hp(p)>0 and ability(p) in BLOCKERS for p in foes): return True
    return has(fields,'psychicterrain') and grounded(target,fields)


def protect_chance(mon):
    # poke-env's counter counts consecutive Protect-like uses, not the divisor.
    count=max(0,min(6,int(getattr(mon,'protect_counter',0) or 0)))
    return 3.**(-count)


@dataclass(frozen=True)
class Action:
    evaluation: DamageEvaluation
    kind: str='other'
    target: int=-1
    chance: float=0.
    reason: str=''


class TacticalContext:
    def __init__(self,battle,champions,move_class):
        self.allies=battle.active_pokemon; self.foes=battle.opponent_active_pokemon
        self.remaining=tuple(hp(p) for p in self.foes)
        self.fields=getattr(battle,'fields',{})
        self.tr=has(self.fields,'trickroom')
        self.a_speed=[speeds(p,champions,True,has(getattr(battle,'side_conditions',{}),'tailwind')) for p in self.allies]
        self.f_speed=[speeds(p,champions,False,has(getattr(battle,'opponent_side_conditions',{}),'tailwind')) for p in self.foes]
        self.threats=[predict_threat(p,self.allies,champions) for p in self.foes]
        self.threat_moves=[(getattr(p,'moves',{}) or {}).get(t.move) for p,t in zip(self.foes,self.threats)]
        self.incoming=[[outcome(d,ZERO,hp(p)) for d,p in zip(t.rolls,self.allies)] for t in self.threats]
        self.move_class=move_class; self.cache={}

    def action(self,order,evaluation,slot):
        key=slot,id(order)
        if key not in self.cache: self.cache[key]=self._action(order,evaluation,slot)
        return self.cache[key]

    def _action(self,order,evaluation,slot):
        user=self.allies[slot]; move=order.order
        if not isinstance(move,self.move_class) or hp(user)<=0: return Action(evaluation)
        mid=token(move.id); target=order.move_target-1 if order.move_target in (1,2) else -1
        foe=self.foes[target] if target>=0 else None
        if mid in PROTECT:
            # Remove the baseline arbitrary +.035 Protect/Detect bonus; utility is threat-based.
            e=DamageEvaluation(utility=evaluation.utility-(.035 if mid in ('protect','detect') else 0.))
            return Action(e,'protect',chance=protect_chance(user))
        if mid=='wideguard': return Action(evaluation,'wideguard',chance=1.)
        if target>=0 and blocked_priority(move,user,foe,self.foes,self.fields):
            return Action(DamageEvaluation(utility=-.10),'failed',target,reason='known priority blocker')
        if mid=='firstimpression' and getattr(user,'first_turn',None) is False:
            return Action(DamageEvaluation(utility=-.10),'failed',target,reason='not first active turn')
        if mid!='fakeout': return Action(evaluation)
        if getattr(user,'first_turn',None) is False:
            return Action(DamageEvaluation(utility=-.10),'failed',target,reason='not first active turn')
        if target<0 or hp(foe)<=0: return Action(evaluation)
        if foe.damage_multiplier(move.type)<=0:
            return Action(DamageEvaluation(utility=-.10),'failed',target,reason='type immunity')
        if ability(foe) in ('innerfocus','shielddust') or token(getattr(foe,'item',None))=='covertcloak':
            return Action(evaluation,'fakeout',target,reason='known flinch immunity')
        acc=1. if move.accuracy is True else float(move.accuracy)
        if acc>1: acc/=100
        # Confidence in the flinch is reduced for unknown first-turn state and possible Protect/switches.
        chance=.8*max(0.,min(1.,acc))*(1. if getattr(user,'first_turn',None) is True else .35)
        chance*=before(self.a_speed[slot],move_priority(move,user,self.fields),self.f_speed[target],self.threats[target].priority,self.tr)
        return Action(evaluation,'fakeout',target,chance)

    def components(self,o1,o2,a,b):
        actions=[self.action(o1,a,0),self.action(o2,b,1)]
        base=damage_score(actions[0].evaluation,actions[1].evaluation,self.remaining)
        blocked=0.
        for j,t in enumerate(self.threats):
            move=self.threat_moves[j]
            spread=move is not None and token(getattr(move,'target',None)) in SPREAD
            breaks=bool(getattr(move,'breaks_protect',False)) if move is not None else False
            flinch=1.
            for act in actions:
                if act.kind=='fakeout' and act.target==j: flinch*=1-act.chance
            for i,act in enumerate(actions):
                # Do not double-count a predicted attack blocked by multiple actions.
                guard=1.
                if not breaks:
                    if act.kind=='protect' and t.priority<4: guard*=1-act.chance
                    if spread and t.priority<3 and any(x.kind=='wideguard' for x in actions): guard=0.
                useful,ko=self.incoming[j][i]
                blocked+=(1-flinch*guard)*t.confidence*(useful+.25*ko)
        bonus=min(CAP,.8*blocked)
        stall=.12 if all(x.kind in ('protect','wideguard') for x in actions) else 0.
        return actions,base,bonus,stall

    def score(self,o1,o2,a,b):
        _,base,bonus,stall=self.components(o1,o2,a,b)
        return base+bonus-stall

    def details(self,o1,o2,a,b):
        acts,base,bonus,stall=self.components(o1,o2,a,b)
        return {'tactics':[{'kind':x.kind,'target_slot':x.target+1 if x.target>=0 else None,
                            'estimated_success':round(x.chance,4),'reason':x.reason} for x in acts],
                'predicted_foe_moves':[t.move for t in self.threats],
                'adjusted_damage_score':base,'tactical_bonus':bonus,'double_guard_penalty':stall,
                'final_score':base+bonus-stall}


def make_tactical_player_class(battle_format):
    champions=battle_format.startswith('gen9champions')
    def evaluator(*args): return evaluate_damage(*args,champions=champions)
    def context(battle,move_class): return TacticalContext(battle,champions,move_class)
    return make_player_class(evaluator,damage_score,'TacticalPlayer',describe,context)
