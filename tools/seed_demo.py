# fills a karz database with fake players scores and achievements so the leaderboards arent empty for demos
import argparse
import os
import random

from karz.backend import DIFFICULTY_NAMES, AccountError, RunResult
from karz.game_session import POINTS_PER_KILL, POINTS_PER_LIFE_LEFT, RULES, wave_size

FIRST = ('Ava', 'Liam', 'Mia', 'Noah', 'Zoe', 'Ethan', 'Lily', 'Mason', 'Chloe', 'Lucas', 'Ella', 'Logan', 'Grace', 'Owen',
         'Aria', 'Caleb', 'Nora', 'Jack', 'Ruby', 'Leo', 'Ivy', 'Dylan', 'Maya', 'Wyatt', 'Sofia', 'Eli', 'Hazel', 'Isaac',
         'Layla', 'Hudson', 'Stella', 'Ryan', 'Violet', 'Miles', 'Aubrey', 'Jonah', 'Paige', 'Theo', 'Quinn', 'Asher')
LAST = ('Rivera', 'Chen', 'Patel', 'Nguyen', 'Garcia', 'Kim', 'Brooks', 'Diaz', 'Foster', 'Hughes', 'Lopez', 'Morgan',
        'Price', 'Reyes', 'Santos', 'Torres', 'Walsh', 'Young', 'Bennett', 'Carter', 'Ellis', 'Hayes', 'Jensen', 'Ortiz')
TAGS = ('dune', 'turbo', 'cannon', 'cryo', 'mortar', 'nitro', 'canyon', 'desert', 'piston', 'tread', 'sandstorm', 'rally',
        'hauler', 'convoy', 'boost', 'gear', 'ridge', 'caldera', 'mirage', 'outlaw')
SUFFIX = ('rider', 'king', 'queen', 'ace', 'builder', 'wall', 'boss', 'pilot', 'hero', 'tactician', 'sniper', 'warden')
LIVES = 20
DEFAULT_PASSWORD = 'karzdemo123'


# makes random names and usernames and skips any username we already used
def people(count, rng):
    seen = set()
    while len(seen) < count:
        first, last = rng.choice(FIRST), rng.choice(LAST)
        username = f'{rng.choice(TAGS)}_{rng.choice(SUFFIX)}{rng.randint(1, 99)}'
        if username.lower() in seen:
            continue
        seen.add(username.lower())
        yield f'{first} {last}', username, f'{username.lower()}@example.com'


# fakes one game based on how good the player is
# harder maps make it tougher to win and the score uses the same math as the real game
def play(difficulty, skill, rng, sandbox=False):
    rules = RULES[difficulty]
    challenge = DIFFICULTY_NAMES.index(difficulty)*0.18
    if sandbox:
        waves = max(1, round(rules.clear_wave*(0.8+skill*1.6)+rng.randint(-2, 4)))
        kills = sum(wave_size(w) for w in range(1, waves+1))
        score = round(kills*POINTS_PER_KILL*rules.score_multiplier)
        return RunResult(difficulty, False, score, round(waves*rng.uniform(32, 48), 1), rng.randint(0, waves*3), waves, kills, True)
    reach = skill-challenge+rng.uniform(-0.15, 0.2)
    if reach >= 0.55:
        waves = rules.clear_wave
        lives_lost = 0 if rng.random() < 0.06 else min(LIVES-1, rng.randint(1, max(1, round((1.25-reach)*14))))
        won = True
    else:
        waves = max(0, min(rules.clear_wave-1, round(rules.clear_wave*max(0.0, reach+0.35))))
        lives_lost = LIVES
        won = False
    kills = sum(wave_size(w) for w in range(1, waves+1))
    if not won:
        kills += rng.randint(0, wave_size(waves+1)-1)
    points = kills*POINTS_PER_KILL+(LIVES-lives_lost)*POINTS_PER_LIFE_LEFT*won
    seconds = round((waves+(not won)*0.5)*rng.uniform(34, 52), 1)
    return RunResult(difficulty, won, round(points*rules.score_multiplier), seconds, lives_lost, waves, kills)


# gives out achievements that match the games they played like first win if they won something
def earned(runs, skill, rng):
    regular = [r for r in runs if not r.sandbox]
    ids = []
    if any(r.won for r in regular):
        ids.append('first_win')
    if any(r.won and r.lives_lost == 0 for r in regular):
        ids.append('flawless')
    if any(r.won and r.difficulty in ('Hard', 'Impossible') for r in regular):
        ids.append('hard_win')
    if any(r.waves_cleared >= 5 for r in regular):
        ids.append('survivor')
    for achievement, chance in (('builder', 0.6), ('fully_loaded', 0.7), ('gold_rush', 0.5), ('big_spender', 0.55)):
        if rng.random() < skill*chance+0.1:
            ids.append(achievement)
    return ids


# players go through the maps in order just like real people and stop when they hit a locked one
# running it again just logs into the same players instead of making copies
def seed(backend, count=120, password=DEFAULT_PASSWORD, seed_value=31):
    rng = random.Random(seed_value)
    made = runs_saved = unlocked = 0
    for name, username, email in people(count, rng):
        try:
            account = backend.sign_up(name, username, email, password)
            made += 1
        except AccountError:
            account = backend.log_in(email, password)
        skill = rng.betavariate(2.2, 2.0)
        runs = []
        for difficulty in DIFFICULTY_NAMES:
            if difficulty not in backend.unlocked_difficulties(account):
                break
            for _ in range(rng.randint(1, 3)):
                runs.append(play(difficulty, skill, rng))
                backend.record_run(account, runs[-1])
            if rng.random() < 0.35:
                runs.append(play(difficulty, skill, rng, sandbox=True))
                backend.record_run(account, runs[-1])
        runs_saved += len(runs)
        unlocked += len(backend.unlock_achievements(account, earned(runs, skill, rng)))
    return made, runs_saved, unlocked


def main():
    parser = argparse.ArgumentParser(description='Add sample players with scores and achievements to a KARZ database.')
    parser.add_argument('--server', action='store_true', help='Seed the server database (DATABASE_URL) instead of this computer')
    parser.add_argument('--count', type=int, default=120, help='How many sample players to add (default 120)')
    parser.add_argument('--password', default=DEFAULT_PASSWORD, help='Password given to every sample player')
    args = parser.parse_args()
    if args.server:
        from server.sql_backend import DEFAULT_URL, SqlBackend
        backend = SqlBackend(os.environ.get('DATABASE_URL', DEFAULT_URL))
    else:
        from karz.local_backend import LocalBackend
        backend = LocalBackend()
    try:
        made, runs, unlocked = seed(backend, args.count, args.password)
    finally:
        backend.close()
    print(f'Added {made} sample players, {runs} games, and {unlocked} achievements.')
    print(f'Every sample player can log in with their email and the password {args.password}.')


if __name__ == '__main__':
    main()
