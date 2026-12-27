import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from strategy import COINS, MAX_COIN_WEIGHT, MAX_GROSS, MAX_NET, coin_score, mppm_gamma10, target_weights


def trending_closes(start, daily_growth, days=80, wobble=0.004):
    closes = []
    price = start
    for day in range(days):
        price *= 1.0 + daily_growth + wobble * math.sin(day * 1.7)
        closes.append(price)
    return closes


def flat_closes(price=100.0, days=80):
    return [price * (1.0 + 0.003 * math.sin(day * 2.3)) for day in range(days)]


class StrategyTests(unittest.TestCase):
    def test_strong_coin_scores_above_weak_coin(self):
        strong, _ = coin_score(trending_closes(100.0, 0.012))
        weak, _ = coin_score(trending_closes(100.0, -0.012))
        self.assertGreater(strong, weak)

    def test_short_history_is_rejected(self):
        with self.assertRaises(ValueError):
            coin_score([100.0] * 10)

    def test_nonpositive_close_is_rejected(self):
        closes = flat_closes()
        closes[-1] = 0.0
        with self.assertRaises(ValueError):
            coin_score(closes)

    def test_weights_respect_caps(self):
        closes = {coin: trending_closes(50.0 + 10 * i, 0.01 - 0.003 * i)
                  for i, coin in enumerate(COINS)}
        weights = target_weights(closes)
        self.assertEqual(set(weights), set(COINS))
        for value in weights.values():
            self.assertLessEqual(abs(value), MAX_COIN_WEIGHT + 1e-9)
        self.assertLessEqual(sum(abs(v) for v in weights.values()), MAX_GROSS + 1e-9)
        self.assertLessEqual(abs(sum(weights.values())), MAX_NET + 1e-9)

    def test_missing_coin_is_rejected(self):
        closes = {coin: flat_closes() for coin in COINS[:-1]}
        with self.assertRaises(ValueError):
            target_weights(closes)

    def test_drawdown_brake_shrinks_book(self):
        closes = {coin: trending_closes(80.0, 0.008 - 0.002 * i)
                  for i, coin in enumerate(COINS)}
        normal = sum(abs(v) for v in target_weights(closes, 0.0).values())
        braked = sum(abs(v) for v in target_weights(closes, 0.06).values())
        self.assertLess(braked, normal * 0.4)

    def test_mppm_rewards_steady_over_swingy(self):
        steady = [0.001] * 8
        swingy = [0.02, -0.018] * 4
        self.assertGreater(mppm_gamma10(steady), 0)
        self.assertGreater(mppm_gamma10(steady), mppm_gamma10(swingy))

    def test_mppm_ruin_floor(self):
        self.assertEqual(mppm_gamma10([0.01, -1.0]), -100.0)


if __name__ == "__main__":
    unittest.main()
