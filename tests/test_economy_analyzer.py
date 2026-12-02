
import unittest

from tools.economy_analyzer import WaveStats, analyze_wave


class TestEconomyAnalyzer(unittest.TestCase):

    def setUp(self):
        self.stats = WaveStats(
            wave=1,
            starting_cash=200,
            kill_income=60,
            round_reward=50,
            money_spent=150,
            refunds=0,
            lives_remaining=20
        )

    def test_total_income(self):
        self.assertEqual(self.stats.total_income, 110)

    def test_ending_cash(self):
        self.assertEqual(self.stats.ending_cash, 160)

    def test_net_income(self):
        self.assertEqual(self.stats.net_income, -40)

    def test_refund(self):
        self.stats.refunds = 50
        self.assertEqual(self.stats.ending_cash, 210)

    def test_spending_ratio(self):
        self.assertAlmostEqual(
            self.stats.spending_ratio,
            150 / 310
        )

    def test_zero_available_cash(self):
        stats = WaveStats(1, 0, 0, 0, 0, 0, 20)
        self.assertEqual(stats.spending_ratio, 0)

    def test_negative_cash(self):
        self.stats.money_spent = 400

        self.assertIn(
            "Negative ending cash",
            analyze_wave(self.stats)
        )

    def test_low_cash(self):
        self.stats.money_spent = 300

        self.assertIn(
            "Low remaining cash",
            analyze_wave(self.stats)
        )

    def test_high_spending(self):
        self.stats.money_spent = 300

        self.assertIn(
            "High spending ratio",
            analyze_wave(self.stats)
        )

    def test_low_spending(self):
        self.stats.money_spent = 5

        self.assertIn(
            "Low spending ratio",
            analyze_wave(self.stats)
        )

    def test_player_defeated(self):
        self.stats.lives_remaining = 0

        self.assertIn(
            "Player defeated",
            analyze_wave(self.stats)
        )

    def test_balanced_wave(self):
        self.assertEqual(analyze_wave(self.stats), [])


if __name__ == "__main__":
    unittest.main()
