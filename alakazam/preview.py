"""V0.4: public-information VGC lineup search, with the unchanged Mega move policy.
Scores are approximate matchup utilities, not simulated win probabilities.
"""
from itertools import combinations
from statistics import mean
from pathlib import Path
import json
from math import sqrt
from .mega import make_mega_player_class, project
from .mechanics import modifiers, ident
from .damage import raw_stat


def strength(mon, foe, champions, own_moves=True):
    """Best estimated single-target attack; preview need not know current HP."""
    moves = list((getattr(mon, 'moves', None) or {}).values()) if own_moves else []
    values = []
    for move in moves:
        category = getattr(move.category, 'name', '')
        if category not in ('PHYSICAL','SPECIAL') or move.base_power <= 0:
            continue
        a,d = ('atk','def') if category == 'PHYSICAL' else ('spa','spd')
        t,p,am,dm,eff = modifiers(mon,move,foe,())
        acc = float(move.accuracy)
        if acc > 1: acc /= 100
        # Spread damage discounted, as two opponents are usually active.
        spread = .75 if getattr(move.target,'name','') in ('ALL_ADJACENT','ALL_ADJACENT_FOES','ALL') else 1.
        score = p/100 * raw_stat(mon,a,champions,own_moves)*am / max(1,raw_stat(foe,d,champions,not own_moves)*dm)
        score *= (1.5 if t in mon.types else 1.) * foe.damage_multiplier(t)*eff * acc * spread
        values.append(score)
    if not values:
        # Public types and base stats only for opposing moves. No hidden set access.
        for t in mon.types:
            if t is None: continue
            ratios = [raw_stat(mon,a,champions,own_moves)/max(1,raw_stat(foe,d,champions,not own_moves)) for a,d in [('atk','def'),('spa','spd')]]
            values.append(.8*1.5*max(ratios)*foe.damage_multiplier(t))
    return min(4.,max(values,default=0.))


def matchup(mon,foe,champions):
    attack = strength(mon,foe,champions)
    threat = strength(foe,mon,champions,False)
    # HP/bulk and Speed are deliberately modest secondary factors.
    bulk = sqrt(raw_stat(mon,'hp',champions,True)/max(1,raw_stat(foe,'hp',champions,False)))
    speed = raw_stat(mon,'spe',champions,True)/max(1,raw_stat(foe,'spe',champions,False))
    return attack - .55*threat/max(.65,bulk) + .12*max(-1.,min(1.,speed-1.))


def score_lineup(matrix, lead, back):
    roster = lead + back
    # Cover all visible foes with at least two options, without assuming which four appear.
    cols = len(matrix[0])
    coverage = mean(sum(w*x for w,x in zip((.7,.3),sorted((matrix[i][j] for i in roster),reverse=True))) for j in range(cols))
    depth = mean(matrix[i][j] for i in roster for j in range(cols))
    # Compare the two leads against all possible opposing lead pairs, allowing either assignment.
    pairs = list(combinations(range(cols),2)) or [(0,0)]
    lead_scores = [max(matrix[lead[0]][x]+matrix[lead[1]][y],matrix[lead[0]][y]+matrix[lead[1]][x])/2 for x,y in pairs]
    return .50*coverage + .15*depth + .25*mean(lead_scores) + .10*min(lead_scores)


def choose(own, foes, champions=True, projector=project):
    if not 4 <= len(own) <= 6 or not 1 <= len(foes) <= 6:
        raise ValueError('Expected 4–6 own and 1–6 visible opposing Pokémon')
    base = [[matchup(p,f,champions) for f in foes] for p in own]
    projections = {}
    if champions:
        for i,p in enumerate(own):
            evolved = projector(p)
            if evolved is not p:
                projections[i] = [matchup(evolved,f,champions) for f in foes]
    # At most one Mega projection per lineup; no claim that the move policy reserves it.
    options = []
    for roster in combinations(range(len(own)),4):
        for preferred in (None,*[i for i in roster if i in projections]):
            matrix = [projections[i] if i==preferred else row for i,row in enumerate(base)]
            for lead in combinations(roster,2):
                back = tuple(i for i in roster if i not in lead)
                score = score_lineup(matrix,lead,back)
                options.append((score,lead+back,preferred))
    best = max(options,key=lambda x:x[0])
    return best,len(options)


def preview_order(battle, projector=project):
    own = list(battle.team.values())
    foes = list(battle.teampreview_opponent_team)
    (score,indices,preferred),count = choose(own,foes,True,projector)
    command = '/team '+''.join(str(i+1) for i in indices)
    record = {'battle_id':battle.battle_tag,'choice':command,'fallback':False,
              'score':round(score,4),'candidates':count,
              'leads':[own[i].species for i in indices[:2]],'back':[own[i].species for i in indices[2:]],
              'preferred_mega':None if preferred is None else own[preferred].species,
              'opponent_species':[p.species for p in foes]}
    # Required by poke-env's teampreview contract.
    for i,p in enumerate(own):
        p._selected_in_teampreview = i in indices
    return command,record


def make_preview_player_class(battle_format):
    base = make_mega_player_class(battle_format)
    class PreviewPlayer(base):
        def teampreview(self,battle):
            if not battle_format.startswith('gen9champions') or 'vgc' not in battle_format:
                return super().teampreview(battle)
            try:
                command,record = preview_order(battle)
            except Exception as exc:
                command = super().teampreview(battle)
                record = {'battle_id':battle.battle_tag,'choice':command,'fallback':True,'error':f'{type(exc).__name__}: {exc}'}
                print('Preview fallback:',record['error'],flush=True)
            if self.decision_path:
                path=Path(self.decision_path).with_name(Path(self.decision_path).name.replace('decisions','preview'))
                try:
                    with path.open('a',encoding='utf-8') as f: f.write(json.dumps(record)+'\n')
                except OSError as exc:
                    print('Preview logging warning:',exc,flush=True)
            return command
    return PreviewPlayer
