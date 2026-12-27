"""Experimental bounded Speed influence; keeps the original agents unchanged."""
from .damage import damage_score, evaluate_damage, describe
from .speed import TurnContext
from .strategy import make_player_class

WEIGHT = .25
MAX_ADJUSTMENT = .08


def bounded_adjustment(base, predicted):
    """Limit speculative turn-order corrections in either direction."""
    return max(-MAX_ADJUSTMENT, min(MAX_ADJUSTMENT, WEIGHT * (predicted - base)))


class SafeTurnContext(TurnContext):
    def components(self, first_order, second_order, a, b):
        base = damage_score(a, b, self.remaining)
        predicted = super().score(first_order, second_order, a, b)
        adjustment = bounded_adjustment(base, predicted)
        return base, predicted, adjustment

    def score(self, first_order, second_order, a, b):
        base, _, adjustment = self.components(first_order, second_order, a, b)
        return base + adjustment

    def details(self, first_order, second_order, a, b):
        record = super().details(first_order, second_order, a, b)
        base, predicted, adjustment = self.components(first_order, second_order, a, b)
        record.update({'base_damage_score': base, 'original_speed_score': predicted,
                       'bounded_speed_adjustment': adjustment, 'final_score': base + adjustment,
                       'speed_weight': WEIGHT, 'speed_adjustment_cap': MAX_ADJUSTMENT})
        return record


def make_safe_speed_player_class(battle_format):
    champions = battle_format.startswith('gen9champions')
    def evaluator(*args):
        return evaluate_damage(*args, champions=champions)
    def context(battle, move_class):
        return SafeTurnContext(battle, champions, move_class)
    return make_player_class(evaluator, damage_score, 'SafeSpeedPlayer', describe, context)
