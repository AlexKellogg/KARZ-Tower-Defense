from dataclasses import dataclass

from karz.backend import CHECKPOINT_VERSION, RunResult
from karz.economy import Economy

# Placeholder wave, lives, and scoring values, tune after playtesting.
STARTING_LIVES = 20
TOTAL_WAVES = 5  # Legacy Easy-map default; each difficulty now supplies its own clear wave.
FIRST_WAVE_DELAY = 2.0
WAVE_BREAK = 3.0
SPAWN_GAP = 0.8
BASE_HP = 20
HP_PER_WAVE = 4
BASE_SPEED = 80
POINTS_PER_KILL = 10
MONEY_PER_KILL = 5
WAVE_CLEAR_BONUS = 20


def wave_clear_bonus(wave):
    return WAVE_CLEAR_BONUS + 5*max(0,wave-1)


STARTING_CASH = {'Easy':150, 'Medium':150, 'Hard':180, 'Impossible':200}
POINTS_PER_LIFE_LEFT = 25
# the speeds the speed button cycles through
SPEEDS = (1, 2, 3)


# what the next wave preview shows you how many cars plus their health and speed
@dataclass(frozen=True)
class WavePreview:
    wave: int
    count: int
    hp: int
    speed: float


@dataclass(frozen=True)
class DifficultyRules:
    hp_multiplier: float
    speed_multiplier: float
    score_multiplier: float
    clear_wave: int


# Placeholder difficulty multipliers, tune after playtesting.
RULES = {
    'Easy': DifficultyRules(1.0, 1.0, 1.0, 5),
    'Medium': DifficultyRules(1.4, 1.1, 1.5, 7),
    'Hard': DifficultyRules(1.6, 1.1, 2.0, 10),
    'Impossible': DifficultyRules(1.6, 1.1, 3.0, 10),
}


IMPOSSIBLE_PROGRESSION = (
    (24,72), (28,74), (34,78), (42,82), (52,88),
    (60,90), (70,92), (82,94), (96,96), (112,98),
)


def regular_enemy_stats(difficulty, wave):
    if difficulty == 'Impossible':
        hp,speed = IMPOSSIBLE_PROGRESSION[max(0,min(wave-1,9))]
        extra = max(0,wave-10)
        return hp+30*extra,min(140,speed+2*extra)
    rules = RULES[difficulty]
    return round((BASE_HP+HP_PER_WAVE*wave)*rules.hp_multiplier),BASE_SPEED*rules.speed_multiplier


def wave_size(wave):
    return 6+2*wave


def spawn_gap(wave, difficulty='Easy'):
    # Keep each same-lane pair 36-44 pixels apart. Caldera alternates pairs,
    # giving the opposite lane a short recovery window without extra traffic.
    spacing = 40 if wave <= 2 else (36,44,40)[(wave-1)%3]
    _,speed = regular_enemy_stats(difficulty,wave)
    return spacing/speed


def spawn_lane_for(index, lanes, boss=False):
    return index % lanes if boss else (index//2) % lanes


def format_time(seconds):
    seconds = int(seconds)
    return f'{seconds//60}:{seconds % 60:02d}'


class GameSession:
    def __init__(self, difficulty, sandbox=False, manual_start=False):
        self.difficulty = difficulty
        self.sandbox = sandbox
        self.rules = RULES[difficulty]
        self.economy = Economy(sandbox=sandbox,starting_money=STARTING_CASH[difficulty],
                               sell_rate=.75 if difficulty in ('Easy','Medium') else .5)
        self.awaiting_start = manual_start
        self.clear_wave = self.rules.clear_wave
        self.lives = STARTING_LIVES
        self.wave = 0
        self.waves_cleared = 0
        self.to_spawn = 0
        self.spawn_timer = 0.0
        self.break_timer = FIRST_WAVE_DELAY
        self.elapsed = 0.0
        self.kills = 0
        self.leaked = 0
        self.status = 'playing'

    # rebuilds a game from a save so you start right after the last wave you cleared
    # if the save is from an old version or the wave makes no sense we throw it out
    @classmethod
    def resume(cls, difficulty, state, sandbox=False):
        session = cls(difficulty, sandbox=sandbox)
        wave = int(state['wave'])
        if state.get('version') != CHECKPOINT_VERSION or wave < 1 or (not sandbox and wave >= session.clear_wave):
            raise ValueError('This saved game cannot be resumed.')
        session.wave = session.waves_cleared = wave
        session.lives = int(state['lives'])
        session.kills = int(state['kills'])
        session.leaked = int(state['leaked'])
        session.elapsed = float(state['elapsed'])
        if not sandbox:
            session.economy.money = int(state['money'])
            session.economy.earned = int(state.get('earned',0))
            session.economy.spent = int(state.get('spent',0))
        session.break_timer = WAVE_BREAK
        return session

    # packs up everything needed to continue later after you clear a wave
    def snapshot(self):
        return {'version': CHECKPOINT_VERSION, 'wave': self.waves_cleared, 'lives': self.lives, 'kills': self.kills,
                'leaked': self.leaked, 'money': self.economy.money, 'elapsed': round(self.elapsed, 2),
                'earned':self.economy.earned, 'spent':self.economy.spent}

    def start_first_wave(self):
        if self.awaiting_start and not self.finished:
            self.awaiting_start = False
            self.break_timer = 0.0

    def upgrade_unlock_wave(self, tower):
        return 0 if self.sandbox or not tower.can_upgrade else (2,4)[tower.level]

    def can_upgrade(self, tower):
        return tower.can_upgrade and self.waves_cleared >= self.upgrade_unlock_wave(tower)

    @property
    def sell_rate(self):
        return 1.0 if self.wave == 0 else self.economy.sell_rate

    def tower_refund(self, tower):
        return self.economy.tower_refund(tower,rate=self.sell_rate)

    @property
    def finished(self):
        return self.status != 'playing'

    @property
    def between_waves(self):
        return not self.finished and self.to_spawn == 0 and self.wave == self.waves_cleared

    def enemy_stats(self, wave=None, boss=False):
        wave = self.wave if wave is None else wave
        if boss:
            return round((BASE_HP+HP_PER_WAVE*wave)*self.rules.hp_multiplier),BASE_SPEED*self.rules.speed_multiplier
        return regular_enemy_stats(self.difficulty,wave)

    # info for the wave preview or None if theres no next wave
    def next_wave(self):
        upcoming = self.wave+1
        if self.finished or (not self.sandbox and upcoming > self.clear_wave):
            return None
        hp, speed = self.enemy_stats(upcoming)
        return WavePreview(upcoming, wave_size(upcoming), hp, speed)

    def update(self, dt, enemies_alive):
        if self.finished or self.awaiting_start:
            return []
        self.elapsed += dt
        spawns = []
        if self.to_spawn > 0:
            self.spawn_timer -= dt
            while self.to_spawn > 0 and self.spawn_timer <= 0:
                spawns.append(self.enemy_stats())
                self.to_spawn -= 1
                self.spawn_timer += spawn_gap(self.wave,self.difficulty)
        elif enemies_alive == 0:
            if self.wave > self.waves_cleared:
                self.waves_cleared = self.wave
                if not self.sandbox:
                    # Completion grants recovery money, not kill-earned achievement progress.
                    self.economy.money += wave_clear_bonus(self.wave)
                self.break_timer = WAVE_BREAK
                if not self.sandbox and self.waves_cleared == self.clear_wave:
                    self.status = 'won'
                    return []
            self.break_timer -= dt
            if self.break_timer <= 0:
                self.wave += 1
                self.to_spawn = wave_size(self.wave)
                self.spawn_timer = 0.0
        return spawns

    def enemy_killed(self, reward=MONEY_PER_KILL):
        if not self.finished:
            self.kills += 1
            self.economy.earn(reward)

    def skip_break(self):
        self.start_first_wave()
        if self.between_waves:
            self.break_timer = 0.0

    def enemy_leaked(self, boss=False):
        if self.finished:
            return
        self.leaked += 1
        if self.sandbox:
            return
        self.lives = 0 if boss else max(0, self.lives-1)
        if self.lives == 0:
            self.status = 'lost'

    @property
    def score(self):
        points = self.kills*POINTS_PER_KILL
        if self.status == 'won':
            points += self.lives*POINTS_PER_LIFE_LEFT
        return round(points*self.rules.score_multiplier)

    def result(self):
        return RunResult(self.difficulty, self.status == 'won', self.score, round(self.elapsed, 1),
                         self.leaked, self.waves_cleared, self.kills, sandbox=self.sandbox)


# handles pause and speed
# at 2x or 3x we just run the same game update 2 or 3 times a frame so nothing gets skipped
class GameClock:
    def __init__(self):
        self.paused = False
        self.speed = SPEEDS[0]

    def toggle_pause(self):
        self.paused = not self.paused

    def cycle_speed(self):
        self.speed = SPEEDS[(SPEEDS.index(self.speed)+1) % len(SPEEDS)]

    def steps(self, dt):
        if self.paused:
            return []
        return [dt]*self.speed
