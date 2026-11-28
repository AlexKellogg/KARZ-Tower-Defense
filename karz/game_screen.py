from math import cos, pi, sin
from pathlib import Path

import pygame

from karz import ui
from karz.achievements import AchievementTracker
from karz.backend import DIFFICULTY_NAMES, ScoreQueued
from karz.enemy import PlaceholderEnemy, encounter_type, wave_description, BOSS_NAMES
from karz.car_sprites import draw_car
from karz.game_session import GameClock, GameSession, wave_clear_bonus, wave_size, spawn_lane_for, format_time
from karz.map_runtime import load_map
from karz.tower import BASE_TOWER_LEVELS, TOWER_TYPES, TARGET_PRIORITIES, Tower

MAP_DIRECTORY = Path(__file__).resolve().parent.parent/'maps'
MAP_PATH = MAP_DIRECTORY/'desert_highway.tmx'
MAP_IMAGE = MAP_DIRECTORY/'desert_highway.png'

# Map-specific artwork and logic share the same difficulty selection.
DIFFICULTY_STYLE = {
    'Easy': ((56, 160, 110), 'Relaxed waves to learn the basics.'),
    'Medium': ((220, 160, 50), 'Tougher enemies, tighter economy.'),
    'Hard': ((226, 108, 64), 'Fast waves that punish weak setups.'),
    'Impossible': ((150, 70, 170), 'Only for perfect strategies.'),
}
MAPS = {
    'Easy': ('Desert Highway', 'desert_highway'),
    'Medium': ('Canyon Crossing', 'canyon_crossing'),
    'Hard': ('Razorback Pass', 'razorback_pass'),
    'Impossible': ("Caldera's Edge", 'calderas_edge'),
}
DIFFICULTIES = tuple({
    'name': name, 'map_name': MAPS[name][0], 'map_path': MAP_DIRECTORY/f'{MAPS[name][1]}.tmx',
    'map_image': MAP_DIRECTORY/f'{MAPS[name][1]}.png', 'color': DIFFICULTY_STYLE[name][0],
    'blurb': DIFFICULTY_STYLE[name][1],
} for name in DIFFICULTY_NAMES)

SHOT_FLASH = 0.08
TOWER_RADIUS = 16
LEVEL_COLORS = ((133, 185, 209), (120, 200, 140), (235, 190, 80))
MAP_SIZE = (960, 576)
WIN_COLOR = (56, 160, 110)
LOSS_COLOR = (196, 64, 82)
PLACE_OK = (60, 210, 120)
PLACE_BLOCKED = (235, 70, 70)
SANDBOX_COLOR = (62, 132, 196)
TOAST_TIME = 3.5


TOWER_DARK = (44, 64, 80)
TOWER_METAL = (92, 104, 116)


def _barrel(surface, x, y, aim, offset, length, width, color):
    ax, ay = aim
    nx, ny = -ay*offset, ax*offset
    pygame.draw.line(surface, color, (x+nx, y+ny), (x+nx+ax*length, y+ny+ay*length), width)


def _polygon(x, y, radius, sides, turn=0.0):
    return [(x+radius*cos(turn+k*2*pi/sides), y+radius*sin(turn+k*2*pi/sides)) for k in range(sides)]


def draw_tower(surface, tower, selected):
    """Each upgrade level has its own look: a basic turret, a twin-barrel turret, then a gold heavy cannon."""
    P = ui.px
    x, y, r = P(tower.x), P(tower.y), P(tower.radius)
    level = min(tower.level, len(LEVEL_COLORS)-1)
    body = LEVEL_COLORS[level]
    if tower.tower_type != 'cannon':
        color = (96,218,246) if tower.tower_type == 'cryo' else (235,155,83)
        pygame.draw.polygon(surface,TOWER_DARK,_polygon(x,y,r+P(2),6,pi/6))
        pygame.draw.polygon(surface,color,_polygon(x,y,r-P(3),6,pi/6))
        if tower.tower_type == 'cryo':
            if level >= 1:
                for sx in (-1,1):
                    pygame.draw.polygon(surface,(168,241,255),[(x+sx*P(7),y-P(10)),
                        (x+sx*P(12),y-P(3)),(x+sx*P(10),y+P(8)),(x+sx*P(5),y+P(2))])
            if level == 2:
                pygame.draw.circle(surface,(225,251,255),(x,y),P(12),P(2))
                for cx,cy in _polygon(x,y,P(13),4,pi/4):
                    pygame.draw.polygon(surface,(170,232,255),_polygon(cx,cy,P(4),4))
            for k in range(3):
                angle=k*pi/3
                dx,dy=cos(angle)*P(9),sin(angle)*P(9)
                pygame.draw.line(surface,(235,255,255),(x-dx,y-dy),(x+dx,y+dy),P(2))
        else:
            if level == 0:
                pygame.draw.circle(surface,TOWER_DARK,(x,y),P(9))
                pygame.draw.circle(surface,(12,18,24),(x,y-P(2)),P(5))
            elif level == 1:
                for offset in (-6,6):
                    pygame.draw.circle(surface,TOWER_METAL,(x+P(offset),y),P(7))
                    pygame.draw.circle(surface,(12,18,24),(x+P(offset),y-P(2)),P(4))
            else:
                pygame.draw.polygon(surface,(255,206,111),_polygon(x,y,P(15),8,pi/8),P(2))
                pygame.draw.circle(surface,TOWER_METAL,(x,y),P(11))
                pygame.draw.circle(surface,(12,18,24),(x,y-P(2)),P(8))
                for cx,cy in _polygon(x,y,P(14),4,pi/4):
                    pygame.draw.circle(surface,(255,225,154),(cx,cy),P(2))
        for i in range(tower.level+1):
            pygame.draw.circle(surface,(255,245,220),(x+P(i*7-tower.level*3.5),y+r+P(4)),P(2))
        if selected:
            pygame.draw.circle(surface,(255,255,255),(x,y),r+P(5),P(2))
        return
    if level == 0:
        pygame.draw.circle(surface, TOWER_DARK, (x, y), r)
        pygame.draw.circle(surface, body, (x, y), r-P(4))
        _barrel(surface, x, y, tower.aim, 0, r+P(6), P(6), TOWER_DARK)
    elif level == 1:
        pygame.draw.polygon(surface, TOWER_DARK, _polygon(x, y, r+P(1), 8, pi/8))
        pygame.draw.polygon(surface, body, _polygon(x, y, r-P(3), 8, pi/8))
        for side in (-P(4), P(4)):
            _barrel(surface, x, y, tower.aim, side, r+P(7), P(4), TOWER_DARK)
        pygame.draw.circle(surface, TOWER_METAL, (x, y), P(6))
    else:
        pygame.draw.polygon(surface, TOWER_DARK, _polygon(x, y, r+P(3), 4, pi/4))
        pygame.draw.polygon(surface, body, _polygon(x, y, r-P(1), 4, pi/4))
        for cx, cy in _polygon(x, y, r-P(5), 4, pi/4):
            pygame.draw.circle(surface, TOWER_DARK, (cx, cy), P(2))
        _barrel(surface, x, y, tower.aim, 0, r+P(10), P(9), TOWER_DARK)
        _barrel(surface, x, y, tower.aim, 0, r+P(10), P(3), TOWER_METAL)
        pygame.draw.circle(surface, TOWER_DARK, (x, y), P(8))
        pygame.draw.circle(surface, (255, 226, 140), (x, y), P(5))
    for i in range(tower.level+1):
        pygame.draw.circle(surface, (250, 245, 230), (x+P(i*8-tower.level*4), y+r+P(6)), P(3))
    if selected:
        pygame.draw.circle(surface, (255, 255, 255), (x, y), r+P(5), P(2))


def draw_achievement_toast(surface, achievement, remaining):
    """A small card in the top-left corner that slides in, waits, then fades out."""
    shown = TOAST_TIME-remaining
    slide = min(1.0, shown/0.25)
    alpha = max(0.0, min(1.0, remaining/0.4))
    w, h = 300, 58
    x, y = 12-(1-slide)*(w+20), 58
    layer = pygame.Surface((ui.px(w), ui.px(h)), pygame.SRCALPHA)
    ui.rounded(layer, (0, 0, w, h), (30, 50, 104, 235), 12, (255, 214, 120), 2)
    ui.circle(layer, (29, 29), 17, (255, 214, 120))
    ui.icon(layer, 'star', (30, 50, 104), 22, (29, 29))
    ui.text(layer, 'ACHIEVEMENT UNLOCKED', 10, ui.GOLD_TEXT, (56, 11), bold=True, tracking=2)
    ui.text(layer, achievement.name, 15, ui.WHITE, (56, 26), bold=True)
    layer.set_alpha(round(255*alpha))
    surface.blit(layer, (ui.px(x), ui.px(y)))


def draw_range(surface, x, y, rng, color):
    P = ui.px
    overlay = pygame.Surface((P(MAP_SIZE[0]), P(MAP_SIZE[1])), pygame.SRCALPHA)
    pygame.draw.circle(overlay, (*color, 40), (P(x), P(y)), P(rng))
    pygame.draw.circle(overlay, (*color, 140), (P(x), P(y)), P(rng), P(2))
    surface.blit(overlay, (0, 0))


def draw_placement(surface, x, y, ok, tower_type='cannon'):
    P = ui.px
    color = PLACE_OK if ok else PLACE_BLOCKED
    if ok:
        draw_range(surface, x, y, TOWER_TYPES[tower_type].levels[0].range, color)
    overlay = pygame.Surface((P(TOWER_RADIUS*2+8), P(TOWER_RADIUS*2+8)), pygame.SRCALPHA)
    c = overlay.get_width()//2
    pygame.draw.circle(overlay, (*color, 110), (c, c), P(TOWER_RADIUS))
    pygame.draw.circle(overlay, (*color, 255), (c, c), P(TOWER_RADIUS), P(2))
    if not ok:
        d = P(6)
        pygame.draw.line(overlay, (255, 255, 255, 235), (c-d, c-d), (c+d, c+d), P(3))
        pygame.draw.line(overlay, (255, 255, 255, 235), (c-d, c+d), (c+d, c-d), P(3))
    surface.blit(overlay, (P(x)-c, P(y)-c))


class GameScreen:
    def __init__(self, difficulty, on_exit, on_finish=None, sandbox=False, on_checkpoint=None, resume=None,
                 on_achievements=None, achievements=(), manual_start=False):
        self.manual_start = manual_start
        self.difficulty = difficulty
        self.on_achievements = on_achievements
        self.known_achievements = set(achievements)
        self.toasts = []
        self.sandbox = sandbox
        self.on_exit = on_exit
        self.on_finish = on_finish
        self.on_checkpoint = on_checkpoint
        self.map = load_map(difficulty['map_path'])
        self.art = pygame.transform.smoothscale(self.map.artwork, (ui.px(MAP_SIZE[0]), ui.px(MAP_SIZE[1])))
        self.upgrade_button = pygame.Rect(790, 700, 155, 44)
        self.menu_button = pygame.Rect(676, 700, 104, 44)
        self.pause_button = pygame.Rect(564, 700, 50, 44)
        self.speed_button = pygame.Rect(620, 700, 50, 44)
        self.shop_buttons = {kind:pygame.Rect(12+i*242,584,232,56) for i,kind in enumerate(TOWER_TYPES)}
        self.start_button = pygame.Rect(738,584,210,56)
        self.priority_buttons = {mode: pygame.Rect(70+i*83,750,79,26)
                                 for i,mode in enumerate(TARGET_PRIORITIES)}
        self.levels_button = ui.Button((330, 418, 142, 44), 'Levels', 'secondary')
        self.again_button = ui.Button((488, 418, 142, 44), 'Play again')
        self.restart(resume)

    def restart(self, resume=None):
        self.session = GameSession(self.difficulty['name'], sandbox=self.sandbox,manual_start=self.manual_start)
        self.build_type = 'cannon'
        self.feedback = ''
        self.effects = []
        self.towers, self.enemies, self.shots = [], [], []
        self.resumed = False
        if resume is not None:
            try:
                if self.difficulty['name'] == 'Impossible' and resume.get('map_id') != 'calderas_edge-v1':
                    raise ValueError('Saved game belongs to the old placeholder map.')
                self.session = GameSession.resume(self.difficulty['name'], resume, sandbox=self.sandbox)
                self.towers = [self.rebuild_tower(t) for t in resume['towers']]
                self.resumed = True
            except (KeyError, TypeError, ValueError):
                self.session = GameSession(self.difficulty['name'], sandbox=self.sandbox,manual_start=self.manual_start)
                self.towers = []
        self.saved_wave = self.session.waves_cleared
        self.spawn_lane = 0
        self.spawn_wave = self.session.wave
        self.tracker = AchievementTracker(self.known_achievements, enabled=not self.sandbox)
        self.tracked_wave = self.session.waves_cleared
        self.game_achievements = []
        self.clock = GameClock()
        self.selected = None
        self.show_zones = False
        self.result = None
        self.unlocked = ()
        self.save_error = ''
        self.save_note = ''

    @staticmethod
    def rebuild_tower(data):
        tower = Tower(float(data['x']), float(data['y']), TOWER_RADIUS,
                      tower_type=data.get('type','cannon'), priority=data.get('priority','first'))
        for _ in range(int(data['level'])):
            if tower.can_upgrade:
                tower.upgrade()
        # Legacy saves used the previous Cannon upgrade prices.
        legacy_costs = (40,70) if tower.tower_type == 'cannon' else tower.spec.upgrade_costs
        tower.invested = data.get('invested',tower.spec.cost+sum(legacy_costs[:tower.level]))
        return tower

    def checkpoint(self):
        if self.on_checkpoint is None or self.session.waves_cleared == 0 or self.session.finished:
            return
        state = {**self.session.snapshot(),
                 'towers': [{'x': round(t.x, 1), 'y': round(t.y, 1), 'level': t.level,
                            'type':t.tower_type, 'priority':t.priority, 'invested':t.invested} for t in self.towers]}
        if self.difficulty['name'] == 'Impossible':
            state['map_id'] = 'calderas_edge-v1'
        self.saved_wave = self.session.waves_cleared
        try:
            self.on_checkpoint(state)
        except Exception:
            pass

    def footprints(self):
        return [t.footprint for t in self.towers]

    def award(self, found):
        if not found:
            return
        ids = [a.id for a in found]
        self.known_achievements.update(ids)
        self.game_achievements.extend(found)
        self.toasts.extend([a, TOAST_TIME] for a in found)
        if self.on_achievements is not None:
            try:
                self.on_achievements(ids)
            except Exception:
                pass

    def money_changed(self):
        self.award(self.tracker.economy_changed(self.session.economy))

    def try_upgrade(self):
        if self.selected is None:
            return
        if not self.session.can_upgrade(self.selected):
            self.feedback = f'Clear wave {self.session.upgrade_unlock_wave(self.selected)} to unlock this upgrade.'
            return
        cost = self.session.economy.upgrade_cost(self.selected)
        if cost is not None and self.session.economy.spend(cost):
            self.selected.upgrade()
            self.award(self.tracker.tower_upgraded(self.selected))
            self.money_changed()
            self.feedback = f'{self.selected.spec.name} upgraded to level {self.selected.level+1}.'
        elif cost is not None:
            self.feedback = f'Need ${cost} to upgrade; you have ${self.session.economy.money}.'

    def finish(self):
        self.result = self.session.result()
        self.selected = None
        if self.result.won:
            self.award(self.tracker.game_won(self.result.difficulty, self.result.lives_lost))
        if self.on_finish is None or self.sandbox:
            return
        try:
            self.unlocked = tuple(self.on_finish(self.result) or ())
        except ScoreQueued as e:
            self.save_note = str(e)
        except Exception as e:
            self.save_error = f'Score not saved: {e}'
        if self.on_checkpoint is not None:
            try:
                self.on_checkpoint(None)
            except Exception:
                pass

    def leave(self):
        if self.result is None and self.session.between_waves:
            self.checkpoint()
        if self.sandbox and self.result is None and self.on_finish is not None and self.session.waves_cleared > 0:
            try:
                self.on_finish(self.session.result())
            except Exception:
                pass
        self.on_exit()

    def handle(self, event):
        if self.result is not None:
            if self.levels_button.clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                self.on_exit()
            elif self.again_button.clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN):
                self.restart()
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.leave()
            elif event.key in (pygame.K_SPACE, pygame.K_p):
                self.clock.toggle_pause()
            elif event.key == pygame.K_f:
                self.clock.cycle_speed()
            elif event.key == pygame.K_b:
                self.show_zones = not self.show_zones
            elif event.key == pygame.K_q:
                self.try_upgrade()
            elif event.key in (pygame.K_e, pygame.K_r) and self.selected is not None:
                index = TARGET_PRIORITIES.index(self.selected.priority)
                step = -1 if event.key == pygame.K_e else 1
                self.selected.priority = TARGET_PRIORITIES[(index+step) % len(TARGET_PRIORITIES)]
                self.selected.target = None
            elif event.key in (pygame.K_1,pygame.K_2,pygame.K_3):
                self.build_type = tuple(TOWER_TYPES)[event.key-pygame.K_1]
                self.selected = None
                self.feedback = ''
            elif event.key == pygame.K_RETURN:
                self.session.start_first_wave()
            elif event.key == pygame.K_n and self.sandbox:
                self.session.skip_break()
            elif event.key == pygame.K_z and self.selected is not None:
                removed = self.selected
                self.towers.remove(removed)
                self.session.economy.refund(self.session.tower_refund(removed))
                self.money_changed()
                if removed is self.selected:
                    self.selected = None
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.selected = None
            self.build_type = None
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            x, y = event.pos
            if self.selected is not None:
                for mode,rect in self.priority_buttons.items():
                    if rect.collidepoint(x,y):
                        self.selected.priority = mode
                        self.selected.target = None
                        return
            for kind,rect in self.shop_buttons.items():
                if rect.collidepoint(x,y):
                    self.build_type=kind
                    self.selected=None
                    self.feedback=''
                    return
            if self.start_button.collidepoint(x,y):
                self.session.start_first_wave()
                return
            if self.menu_button.collidepoint(x, y):
                self.leave()
            elif self.pause_button.collidepoint(x, y):
                self.clock.toggle_pause()
            elif self.speed_button.collidepoint(x, y):
                self.clock.cycle_speed()
            elif self.upgrade_button.collidepoint(x, y):
                self.try_upgrade()
            else:
                clicked = next((t for t in self.towers if t.contains(x, y)), None)
                if clicked is not None:
                    self.selected = clicked
                elif self.build_type is not None and 0<=x<960 and 0<=y<576:
                    spec=TOWER_TYPES[self.build_type]
                    if not self.map.can_place(x,y,TOWER_RADIUS,self.footprints()):
                        self.feedback='Cannot build here. Use clear build ground; B shows exact zones.'
                    elif not self.session.economy.spend(spec.cost):
                        self.feedback=f'Need ${spec.cost} for {spec.name}; you have ${self.session.economy.money}.'
                    else:
                        self.towers.append(Tower(x,y,TOWER_RADIUS,tower_type=self.build_type))
                        self.selected=None
                        self.feedback=f'{spec.name} built.'
                        self.award(self.tracker.tower_built(len(self.towers)))
                        self.money_changed()
                else:
                    self.selected = None

    def update(self, dt):
        for toast in self.toasts[:1]:
            toast[1] -= dt
        self.toasts = [t for t in self.toasts if t[1] > 0]
        for step in self.clock.steps(dt):
            if self.result is not None:
                return
            self.step(step)

    def step(self, dt):
        for hp, speed in self.session.update(dt, len(self.enemies)):
            if self.spawn_wave != self.session.wave:
                self.spawn_wave = self.session.wave
                self.spawn_lane = 0
            kind = encounter_type(self.session.wave,self.spawn_lane,wave_size(self.session.wave),self.difficulty['name'])
            if kind in BOSS_NAMES:
                hp,speed = self.session.enemy_stats(boss=True)
            route = self.map.routes[spawn_lane_for(self.spawn_lane,len(self.map.routes),boss=kind=='siege')]
            self.spawn_lane += 1
            boss_hp = 250 if kind == 'siege' and self.difficulty['name'] == 'Impossible' else None
            self.enemies.append(PlaceholderEnemy(route, hp=hp, speed=speed,car_type=kind,boss_hp=boss_hp))
        if self.session.waves_cleared > self.tracked_wave:
            self.tracked_wave = self.session.waves_cleared
            self.award(self.tracker.wave_cleared(self.tracked_wave))
            if not self.sandbox:
                self.feedback=f'Wave {self.tracked_wave} cleared: +${wave_clear_bonus(self.tracked_wave)} bonus.'
        if self.session.waves_cleared > self.saved_wave:
            self.checkpoint()
        for enemy in self.enemies:
            enemy.update(dt)
        for tower in self.towers:
            hit = tower.update(dt, self.enemies,
                               lambda enemy, t=tower: self.map.can_target(
                                   t.x, t.y, enemy.pos, indirect=t.tower_type == 'mortar'))
            if hit is not None:
                muzzle = (tower.x+tower.aim[0]*(TOWER_RADIUS+6), tower.y+tower.aim[1]*(TOWER_RADIUS+6))
                if tower.tower_type == 'mortar':
                    self.effects.append([hit.pos,tower.stats.splash_radius,.3,'mortar'])
                else:
                    self.shots.append([muzzle, hit.pos, SHOT_FLASH,
                                       (100,225,255) if tower.tower_type=='cryo' else (255,235,140)])
                for victim in tower.last_hits:
                    if victim.hp == 0:
                        self.session.enemy_killed(victim.reward)
                        self.money_changed()
        for enemy in self.enemies:
            if enemy.reached_end:
                self.session.enemy_leaked(boss=enemy.is_boss)
                if enemy.is_boss and not self.sandbox:
                    self.save_note = 'A boss escaped.'
        self.enemies = [e for e in self.enemies if e.alive]
        for shot in self.shots:
            shot[2] -= dt
        self.shots = [s for s in self.shots if s[2] > 0]
        for effect in self.effects:
            effect[2] -= dt
        self.effects = [e for e in self.effects if e[2]>0]
        if self.session.finished:
            self.finish()

    def draw_map(self, screen):
        P = ui.px
        screen.fill((26, 29, 34))
        screen.blit(self.art, (0, 0))
        if self.show_zones:
            overlay = pygame.Surface((P(MAP_SIZE[0]), P(MAP_SIZE[1])), pygame.SRCALPHA)
            for points in self.map.build_outlines():
                vertices=[(P(x),P(y)) for x,y in points]
                pygame.draw.polygon(overlay,(30,170,100,55),vertices)
                pygame.draw.polygon(overlay,(130,235,175,150),vertices,P(1))
            screen.blit(overlay, (0, 0))
        if self.selected is not None:
            draw_range(screen, self.selected.x, self.selected.y, self.selected.stats.range, (255, 255, 255))
        for enemy in self.enemies:
            if not self.map.enemy_visible(enemy.pos):
                continue
            ex, ey = enemy.pos
            draw_car(screen,enemy,P(960)/960)
            pygame.draw.rect(screen, (60, 20, 20), ui.scaled((ex-9, ey-15, 18, 4)))
            pygame.draw.rect(screen, (90, 220, 110), (P(ex-9), P(ey-15), P(18*enemy.hp/enemy.max_hp), P(4)))
        for tower in self.towers:
            draw_tower(screen, tower, tower is self.selected)
        for (sx, sy), (tx, ty), _, color in self.shots:
            pygame.draw.line(screen, color, (P(sx), P(sy)), (P(tx), P(ty)), P(3))
        for (x,y),radius,remaining,_ in self.effects:
            pygame.draw.circle(screen,(255,180,85),(P(x),P(y)),max(1,P(radius*(1-remaining/.3))),P(2))

    def draw_hud(self, screen, mx, my):
        s = self.session
        ui.rounded(screen,(0,576,960,204),(26,29,34),0)
        colors={'cannon':(133,185,209),'cryo':(96,218,246),'mortar':(235,155,83)}
        for i,(kind,rect) in enumerate(self.shop_buttons.items()):
            spec=TOWER_TYPES[kind]
            affordable=s.economy.can_afford(spec.cost)
            chosen=kind==self.build_type
            fill=(49,68,83) if chosen else (38,42,49)
            ui.rounded(screen,rect,fill,8,colors[kind] if chosen else (70,75,83),2 if chosen else 1)
            demo=Tower(rect.x+25,rect.y+27,tower_type=kind)
            draw_tower(screen,demo,False)
            price='Free' if self.sandbox else f'${spec.cost}'
            ui.text(screen,f'{i+1}  {spec.name}  {price}',16,colors[kind] if affordable else (160,160,160),(rect.x+50,rect.y+8),bold=True)
            tag={'cannon':'Single target','cryo':'Slow + low damage','mortar':'Splash over obstacles'}[kind]
            ui.text(screen,tag if affordable else 'Not enough money',12,(210,210,210),(rect.x+50,rect.y+32))
        ready=s.awaiting_start and self.result is None
        ui.rounded(screen,self.start_button,(57,124,82) if ready else (38,42,49),8)
        ui.text(screen,'Start wave 1 [Enter]' if ready else f'{self.difficulty["name"]}  /  {"Sandbox" if self.sandbox else "Normal"}',14,(240,240,230),self.start_button.center,bold=True,anchor='center')
        if self.sandbox:
            stats = f'Wave {max(1, s.wave)}   Leaked {s.leaked}   Kills {s.kills}   Money ∞'
        else:
            stats = f'Wave {max(1, s.wave)}/{s.clear_wave}   Lives {s.lives}   Kills {s.kills}   Money ${s.economy.money}'
        ui.text(screen, stats, 15, (236, 233, 223), (18, 712), bold=True)
        if self.selected is not None:
            t = self.selected.stats
            info = f'{self.selected.spec.name} L{self.selected.level+1}/3  |  {t.damage:g} damage, {t.fire_rate:g}/sec, range {t.range:g}'
            if t.slow_duration:
                info+=f'  |  {round((1-t.slow_factor)*100)}% slow for {t.slow_duration:g}s'
            if t.splash_radius:
                info+=f'  |  Splash radius {t.splash_radius:g}'
            if self.selected.can_upgrade:
                nxt=self.selected.levels[self.selected.level+1]
                detail=f'Next: {nxt.damage:g} damage, {nxt.fire_rate:g}/sec, range {nxt.range:g}'
                if nxt.slow_duration:detail+=f', {round((1-nxt.slow_factor)*100)}% slow for {nxt.slow_duration:g}s'
                if nxt.splash_radius:detail+=f', splash {nxt.splash_radius:g}'
            else:
                detail='Maximum level reached.'
            if self.selected.can_upgrade and not s.can_upgrade(self.selected):
                detail=f'Upgrade locked until wave {s.upgrade_unlock_wave(self.selected)} is cleared.  '+detail
            detail += f' | Sell: ${s.tower_refund(self.selected)} ({int(s.sell_rate*100)}%)'
        else:
            spec=TOWER_TYPES.get(self.build_type)
            info=f'Building {spec.name}: {spec.description}' if spec else 'Placement canceled. Select a tower type or press 1 / 2 / 3.'
            detail=self.feedback or 'Cars: red standard | blue fast (wave 3+) | purple heavy (wave 5+). Tunnels protect cars.'
        ui.text(screen,info,14,(230,228,220),(18,648))
        ui.text(screen,detail,13,(190,200,210),(18,673))
        if self.selected is not None:
            ui.text(screen,'Target:',13,(210,215,225),(18,756))
            descriptions = {'first':'Closest to exit', 'last':'Farthest from exit',
                            'near':'Closest to tower', 'far':'Farthest from tower',
                            'random':'Random each shot', 'strongest':'Highest current HP',
                            'weakest':'Lowest current HP'}
            for mode,rect in self.priority_buttons.items():
                active = mode == self.selected.priority
                ui.rounded(screen,rect,(54,110,140) if active else (45,49,57),5)
                ui.text(screen,mode.title(),13,(245,245,240),rect.center,anchor='center',bold=active)
            ui.text(screen,descriptions[self.selected.priority],11,(190,200,210),(662,756))
            ui.text(screen,'Q:up  Z:sell  E/R:target',11,(190,200,210),(810,756))
        else:
            ui.text(screen,'1/2/3: tower type   Q: upgrade   Z: sell selected   E/R: target   B: zones   Space: pause   F: speed',12,(180,185,194),(18,754))
        self.draw_controls(screen, mx, my)
        hover = self.menu_button.collidepoint(mx, my)
        ui.rounded(screen, self.menu_button, (78, 82, 92) if hover else (60, 63, 70), 8)
        ui.text(screen, 'Menu', 15, (245, 245, 240), self.menu_button.center, bold=True, anchor='center')
        upgrade_cost = self.session.economy.upgrade_cost(self.selected) if self.selected is not None else None
        locked = self.selected is not None and self.selected.can_upgrade and not s.can_upgrade(self.selected)
        enabled = upgrade_cost is not None and not locked and self.session.economy.can_afford(upgrade_cost)
        hover = self.upgrade_button.collidepoint(mx, my)
        fill = ((70, 150, 95) if hover else (55, 125, 80)) if enabled else (60, 63, 70)
        ui.rounded(screen, self.upgrade_button, fill, 8)
        label = ('Max level' if self.selected is not None and upgrade_cost is None
                 else f'Upgrade (${upgrade_cost})' if upgrade_cost is not None and not self.sandbox
                 else 'Upgrade (free)' if self.selected is not None else 'Select a tower')
        if locked:
            label=f'Clear wave {s.upgrade_unlock_wave(self.selected)}'
        ui.text(screen, label, 15, (245, 245, 240) if enabled else (140, 140, 145), self.upgrade_button.center, bold=True, anchor='center')
        if self.result is not None:
            return
        bosses = [e for e in self.enemies if getattr(e,'is_boss',False) and e.alive]
        if bosses:
            boss = min(bosses,key=lambda e:e.total-e.progress)
            label=f'{BOSS_NAMES[boss.car_type]}  {boss.hp:g}/{boss.max_hp:g} HP | Escape = defeat'
            ui.rounded(screen,(200,48,560,34),(50,22,27),7)
            pygame.draw.rect(screen,(175,53,61),ui.scaled((206,75,548*boss.hp/boss.max_hp,4)))
            ui.text(screen,label,14,ui.WHITE,(480,61),bold=True,anchor='center')
        preview = s.next_wave()
        if s.between_waves:
            banner = 'Place your defenses, then press Enter' if s.awaiting_start else f'Wave {s.wave+1} starting in {max(1, round(s.break_timer+0.49))}'
            if preview is not None:
                banner += f'   ·   {preview.count} cars, base HP {preview.hp}'
            if self.sandbox:
                banner += '   ·   N to start now'
            width = ui.text_width(banner, 15, True)+40
            ui.rounded(screen, (480-width/2, 14, width, 34), (30, 50, 104, 225), 17)
            ui.text(screen, banner, 15, ui.WHITE, (480, 31), bold=True, anchor='center')
            if preview:
                ui.text(screen,wave_description(preview.wave,self.difficulty['name']),14,(255,228,166),(480,60),bold=True,anchor='center')
        elif preview is not None:
            label = f'Next: wave {preview.wave}  ·  {preview.count} cars, base HP {preview.hp}'
            width = ui.text_width(label, 13, True)+28
            ui.rounded(screen, (MAP_SIZE[0]-width-12, 12, width, 28), (30, 50, 104, 200), 14)
            ui.text(screen, label, 13, ui.WHITE, (MAP_SIZE[0]-12-width/2, 26), bold=True, anchor='center')

    def draw_controls(self, screen, mx, my):
        P = ui.px
        paused = self.clock.paused
        for rect, active in ((self.pause_button, paused), (self.speed_button, self.clock.speed > 1)):
            hover = rect.collidepoint(mx, my)
            fill = (215, 160, 50) if active else ((78, 82, 92) if hover else (60, 63, 70))
            ui.rounded(screen, rect, fill, 8)
        cx, cy = self.pause_button.center
        if paused:
            pygame.draw.polygon(screen, (245, 245, 240), [(P(cx-6), P(cy-9)), (P(cx-6), P(cy+9)), (P(cx+9), P(cy))])
        else:
            for dx in (-6, 2):
                pygame.draw.rect(screen, (245, 245, 240), ui.scaled((cx+dx, cy-9, 5, 18)))
        ui.text(screen, f'{self.clock.speed}x', 15, (245, 245, 240), self.speed_button.center, bold=True, anchor='center')

    def draw_result(self, screen):
        r = self.result
        ui.dim(screen, (20, 14, 6, 140))
        ui.card(screen, (300, 120, 360, 364))
        flawless = r.won and r.lives_lost == 0 and not self.sandbox
        if flawless:
            pygame.draw.rect(screen,(199,152,45),ui.scaled((300,120,360,364)),ui.px(3),border_radius=ui.px(14))
        won_color = WIN_COLOR if r.won else LOSS_COLOR
        ui.text(screen, 'Flawless Victory!' if flawless else 'Victory!' if r.won else 'Defeat',
                28 if flawless else 32, (176,128,30) if flawless else won_color, (480, 168), bold=True, anchor='center')
        ui.chip(screen, self.difficulty['name'].upper(), self.difficulty['color'], (480, 196), anchor='midtop')
        rows = (('Score', f'{r.score:,}'), ('Time', format_time(r.time_seconds)), ('Lives lost', str(r.lives_lost)),
                ('Waves survived', f'{r.waves_cleared}/{self.session.clear_wave}'), ('Kills', str(r.kills)))
        for i, (label, value) in enumerate(rows):
            y = 238+i*28
            ui.text(screen, label, 15, ui.MUTED, (340, y))
            ui.text(screen, value, 15, ui.NAVY, (620, y), bold=True, anchor='topright')
        if self.save_error:
            ui.text(screen, self.save_error, 13, ui.ERROR, (480, 390), anchor='center')
        elif self.save_note:
            for i, line in enumerate(ui.wrap(self.save_note, 12, 300)):
                ui.text(screen, line, 12, ui.MUTED, (480, 384+i*15), anchor='center')
        elif self.unlocked:
            ui.rounded(screen, (340, 378, 280, 28), (232, 244, 236), 14)
            ui.text(screen, f'New level unlocked: {", ".join(self.unlocked)}', 13, WIN_COLOR, (480, 392), bold=True, anchor='center')
        if self.game_achievements:
            label = 'Achievements: '+', '.join(a.name for a in self.game_achievements)
            while ui.text_width(label, 12, True) > 330:
                label = label[:-2]+'…'
            ui.text(screen, label, 12, (176, 128, 30), (480, 474), bold=True, anchor='center')
        self.levels_button.draw(screen)
        self.again_button.draw(screen)

    def draw(self, screen):
        self.draw_map(screen)
        mx, my = ui.mouse_pos()
        if self.result is None:
            over_tower = any(t.contains(mx, my) for t in self.towers)
            if self.build_type is not None and 0 <= mx < MAP_SIZE[0] and 0 <= my < MAP_SIZE[1] and not over_tower:
                draw_placement(screen, mx, my, self.map.can_place(mx, my, TOWER_RADIUS, self.footprints())
                               and self.session.economy.can_afford(TOWER_TYPES[self.build_type].cost),self.build_type)
        if self.clock.paused and self.result is None:
            ui.dim(screen, (20, 14, 6, 90))
            ui.rounded(screen, (380, 250, 200, 76), (30, 50, 104, 235), 16)
            ui.text(screen, 'Paused', 26, ui.WHITE, (480, 278), bold=True, anchor='center')
            ui.text(screen, 'Space to resume', 13, (214, 226, 248), (480, 306), anchor='center')
        self.draw_hud(screen, mx, my)
        if self.result is not None:
            self.draw_result(screen)
        if self.toasts:
            achievement, remaining = self.toasts[0]
            draw_achievement_toast(screen, achievement, remaining)
