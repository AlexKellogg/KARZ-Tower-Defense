
import csv
import argparse
from dataclasses import dataclass


@dataclass
class WaveStats:
    wave: int
    starting_cash: int
    kill_income: int
    round_reward: int
    money_spent: int
    refunds: int
    lives_remaining: int

    @property
    def total_income(self):
        return self.kill_income + self.round_reward

    @property
    def ending_cash(self):
        return (
            self.starting_cash
            + self.total_income
            + self.refunds
            - self.money_spent
        )

    @property
    def net_income(self):
        return self.total_income + self.refunds - self.money_spent

    @property
    def spending_ratio(self):
        available = self.starting_cash + self.total_income + self.refunds

        if available == 0:
            return 0.0

        return self.money_spent / available


def load_wave_data(filename):
    waves = []

    with open(filename, "r", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            stats = WaveStats(
                wave=int(row["wave"]),
                starting_cash=int(row["starting_cash"]),
                kill_income=int(row["kill_income"]),
                round_reward=int(row["round_reward"]),
                money_spent=int(row["money_spent"]),
                refunds=int(row["refunds"]),
                lives_remaining=int(row["lives_remaining"])
            )

            waves.append(stats)

    return sorted(waves, key=lambda stats: stats.wave)


def analyze_wave(stats):
    warnings = []

    # Check for invalid cash balances
    if stats.ending_cash < 0:
        warnings.append("Negative ending cash")

    # Check if the player is running low on money
    if 0 <= stats.ending_cash < 25:
        warnings.append("Low remaining cash")

    # Check how much available money was spent
    if stats.spending_ratio > 0.90:
        warnings.append("High spending ratio")

    if stats.spending_ratio < 0.10 and stats.total_income > 0:
        warnings.append("Low spending ratio")

    if stats.lives_remaining <= 0:
        warnings.append("Player defeated")

    return warnings


def print_wave_report(waves):
    print("\nKARZ ECONOMY REPORT")
    print("-" * 45)

    for stats in waves:
        print(f"\nWave {stats.wave}")
        print(f"Starting cash: ${stats.starting_cash}")
        print(f"Kill income: ${stats.kill_income}")
        print(f"Round reward: ${stats.round_reward}")
        print(f"Money spent: ${stats.money_spent}")
        print(f"Refunds: ${stats.refunds}")
        print(f"Ending cash: ${stats.ending_cash}")
        print(f"Net income: ${stats.net_income}")
        print(f"Lives remaining: {stats.lives_remaining}")
        print(f"Spending ratio: {stats.spending_ratio:.1%}")

        warnings = analyze_wave(stats)

        for warning in warnings:
            print(f"Warning: {warning}")


def print_summary(waves):
    if not waves:
        print("No wave data available.")
        return

    total_income = sum(w.total_income for w in waves)
    total_spent = sum(w.money_spent for w in waves)
    total_refunds = sum(w.refunds for w in waves)

    average_income = total_income / len(waves)
    average_cash = sum(w.ending_cash for w in waves) / len(waves)

    lowest_cash = min(waves, key=lambda w: w.ending_cash)
    highest_cash = max(waves, key=lambda w: w.ending_cash)

    print("\nOVERALL ECONOMY SUMMARY")
    print("-" * 45)
    print(f"Waves recorded: {len(waves)}")
    print(f"Total income: ${total_income}")
    print(f"Total spent: ${total_spent}")
    print(f"Total refunds: ${total_refunds}")
    print(f"Average income: ${average_income:.2f}")
    print(f"Average ending cash: ${average_cash:.2f}")
    print(f"Lowest cash: Wave {lowest_cash.wave}")
    print(f"Highest cash: Wave {highest_cash.wave}")

    # Compare income between waves
    print("\nIncome changes:")

    for previous, current in zip(waves, waves[1:]):
        difference = current.total_income - previous.total_income

        print(
            f"Wave {previous.wave} to {current.wave}: "
            f"${difference:+d}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Analyze KARZ economy playtesting data"
    )

    parser.add_argument("filename", help="CSV file containing wave data")
    args = parser.parse_args()

    try:
        waves = load_wave_data(args.filename)
        print_wave_report(waves)
        print_summary(waves)

    except (OSError, ValueError, KeyError) as error:
        print(f"Unable to analyze economy data: {error}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
