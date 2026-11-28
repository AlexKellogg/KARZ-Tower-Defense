from math import hypot


# Color, HP multiplier, speed multiplier; introduce variety without immunities.
CAR_TYPES = {
    'standard': ((224,75,57),1.0,1.0),
    'runner': ((66,164,244),.65,1.2),
    'heavy': ((166,98,213),1.5,.7),
    'hauler': ((226,172,58),4.0,.55),
    'overdrive': ((231,96,42),5.5,1.1),
    'siege': ((174,72,91),6.0,.45),
}
REWARDS = {'standard':4, 'runner':3, 'heavy':7, 'hauler':25, 'overdrive':35, 'siege':50}
BOSS_NAMES = {'hauler':'Armored Hauler', 'overdrive':'Overdrive Racer', 'siege':'Siege Convoy'}


def encounter_type(wave, index, count, difficulty):
    kind = {5:'hauler',7:'overdrive',10:'siege'}.get(wave)
    bosses = 2 if wave == 10 and difficulty == 'Impossible' else 1
    return kind if kind and index >= count-bosses else car_type_for(wave,index)


def wave_description(wave, difficulty):
    boss = {5:'Armored Hauler',7:'Overdrive Racer',10:'Siege Convoy'}.get(wave)
    if boss:
        return ('Twin ' if wave == 10 and difficulty == 'Impossible' else '') + boss + ': escape = defeat'
    return ('Dense convoy', 'Spaced traffic', 'Mixed traffic')[(wave-1)%3]


def car_type_for(wave, index):
    # Paired spawns give both Caldera lanes the same mix.
    slot = index//2
    if wave >= 5 and slot % 6 == 4:
        return 'heavy'
    if wave >= 3 and slot % 4 == 2:
        return 'runner'
    return 'standard'


# Placeholder enemy, replace with the real KARZ enemy later.
class PlaceholderEnemy:
    # Placeholder hp, speed, and reward values, change later.
    def __init__(self, waypoints, hp=30, speed=90, reward=None, car_type='standard', boss_hp=None):
        if len(waypoints) < 2:
            raise ValueError('An enemy route needs at least two waypoints.')
        self.waypoints = [tuple(p) for p in waypoints]
        self.lengths = [hypot(bx-ax, by-ay) for (ax, ay), (bx, by) in zip(self.waypoints, self.waypoints[1:])]
        self.total = sum(self.lengths)
        self.car_type = car_type
        self.color, hp_factor, speed_factor = CAR_TYPES[car_type]
        self.max_hp = max(1,round(hp*hp_factor))
        if car_type in ('hauler','overdrive'):
            self.max_hp = 450 if car_type == 'hauler' else 275
        if car_type in BOSS_NAMES and boss_hp is not None:
            self.max_hp = boss_hp
        self.hp = self.max_hp
        self.speed = speed*speed_factor
        self.reward = REWARDS[car_type] if reward is None else reward
        self.is_boss = car_type in BOSS_NAMES
        self.age = 0.0
        self.progress = 0.0
        self.reached_end = False
        self.slow_factor = 1.0
        self.slow_remaining = 0.0

    def apply_slow(self, factor, duration):
        if self.is_boss:
            factor = 1-(1-factor)*.4
            duration *= .5
        # Strongest effect wins; equal-strength hits refresh, never multiply slows.
        if self.slow_remaining <= 0 or factor < self.slow_factor:
            self.slow_factor, self.slow_remaining = factor, duration
        elif factor == self.slow_factor:
            self.slow_remaining = max(self.slow_remaining,duration)

    @property
    def alive(self):
        return self.hp > 0 and not self.reached_end

    @property
    def pos(self):
        remaining = self.progress
        for (ax, ay), (bx, by), length in zip(self.waypoints, self.waypoints[1:], self.lengths):
            if remaining <= length:
                t = remaining/length if length else 0
                return ax+(bx-ax)*t, ay+(by-ay)*t
            remaining -= length
        return self.waypoints[-1]

    @property
    def heading(self):
        remaining = self.progress
        for (ax,ay),(bx,by),length in zip(self.waypoints,self.waypoints[1:],self.lengths):
            if remaining <= length and length:
                return ((bx-ax)/length,(by-ay)/length)
            remaining -= length
        ax,ay = self.waypoints[-2]
        bx,by = self.waypoints[-1]
        length = hypot(bx-ax,by-ay) or 1
        return ((bx-ax)/length,(by-ay)/length)

    def update(self, dt):
        if not self.alive:
            return
        # Split at slow expiry and Overdrive phase boundaries for frame-rate independence.
        distance, remaining = 0.0, dt
        while remaining > 1e-9:
            phase = self.age % 8
            boundary = (5 if phase < 5 else 6 if phase < 6 else 8)-phase
            step = min(remaining,boundary) if self.car_type == 'overdrive' else remaining
            if self.slow_remaining > 0:
                step = min(step,self.slow_remaining)
            boost = 1.7 if self.car_type == 'overdrive' and phase >= 6 else 1
            distance += self.speed*boost*(self.slow_factor if self.slow_remaining > 0 else 1)*step
            self.age += step
            self.slow_remaining = max(0,self.slow_remaining-step)
            remaining -= step
        if self.slow_remaining == 0:
            self.slow_factor = 1.0
        self.progress = min(self.total, self.progress+distance)
        if self.progress >= self.total:
            self.reached_end = True

    def take_damage(self, amount):
        if not self.alive:
            return False
        self.hp = max(0, self.hp-amount)
        return self.hp == 0

