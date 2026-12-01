import pygame

from karz import ui
from karz.achievements import ACHIEVEMENTS
from karz.backend import CHECKPOINT_VERSION, DIFFICULTY_NAMES, LEADERBOARD_SIZE, AccessDenied, AccountError
from karz.game_screen import DIFFICULTIES, DIFFICULTY_STYLE, GameScreen
from karz.game_session import format_time
from karz.ui import Button, Form, TextInput, Toggle


def pressed_enter(event):
    return event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)


def pressed_escape(event):
    return event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE


class App:
    def __init__(self, backend):
        self.screen, self.present = ui.setup_display('KARZ Tower Defense')
        pygame.key.set_repeat(350, 35)
        pygame.key.start_text_input()
        self.clock = pygame.time.Clock()
        self.backend = backend
        self.account = None
        self.running = True
        self.current = LoginScreen(self)

    def go(self, screen):
        self.current = screen

    def log_in(self, account):
        self.account = account
        self.go(HomeScreen(self))

    def log_out(self):
        if self.account is not None and hasattr(self.backend, 'log_out'):
            self.backend.log_out(self.account)
        self.account = None
        self.go(LoginScreen(self))

    # starts a game and hooks it up to the backend
    # record saves the finished game and checkpoint saves or clears your progress after each wave
    def play(self, difficulty, sandbox=False, resume=None):
        name, mode = difficulty['name'], 'sandbox' if sandbox else 'regular'

        def record(result):
            return self.backend.record_run(self.account, result)

        def checkpoint(state):
            if state is None:
                self.backend.clear_checkpoint(self.account, name, mode)
            else:
                self.backend.save_checkpoint(self.account, name, mode, state)

        def unlock(ids):
            self.backend.unlock_achievements(self.account, ids)

        try:
            known = self.backend.achievements(self.account)
        except (AccountError, AccessDenied):
            known = {}
        self.go(GameScreen(difficulty, on_exit=lambda: self.go(MapSelectScreen(self)), on_finish=record, sandbox=sandbox,
                           on_checkpoint=checkpoint, resume=resume, on_achievements=unlock, achievements=known,
                           manual_start=True))

    def run(self, frames=None):
        count = 0
        while self.running and (frames is None or count < frames):
            dt = min(self.clock.tick(60)/1000, 0.05)
            for event in pygame.event.get():
                ui.track_mouse(event)
                if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                    self.running = False
                else:
                    self.current.handle(event)
            self.current.update(dt)
            self.current.draw(self.screen)
            self.present()
            count += 1


class LoginScreen:
    def __init__(self, app):
        self.app = app
        self.email = TextInput((350, 330, 260, 42), 'Email', 'mail', classic=True)
        self.password = TextInput((350, 384, 260, 42), 'Password', 'lock', secret=True, classic=True)
        self.form = Form([self.email, self.password])
        self.show = Toggle((352, 440), 'Show password')
        self.submit = Button((350, 488, 260, 44), 'Log in', 'classic')
        self.switch = Button((350, 550, 260, 24), 'New here? Create an account', 'link')
        self.error = ''
        self.email.focused = True

    def attempt(self):
        try:
            self.app.log_in(self.app.backend.log_in(self.email.value, self.password.value))
        except AccountError as e:
            self.error = str(e)
            self.password.value = ''

    def handle(self, event):
        if self.show.clicked(event):
            self.password.reveal = self.show.on
        elif self.switch.clicked(event):
            self.app.go(SignUpScreen(self.app))
        elif self.submit.clicked(event) or pressed_enter(event):
            self.attempt()
        else:
            self.form.handle(event)

    def update(self, dt):
        self.form.update(dt)

    def draw(self, screen):
        ui.background(screen)
        ui.card_with_art(screen, (310, 36, 340, 568), 200, 14)
        ui.text(screen, 'KARZ', 40, ui.WHITE, (480, 92), bold=True, anchor='center', tracking=10)
        ui.text(screen, 'TOWER DEFENSE', 11, (255, 246, 226), (480, 124), anchor='center', tracking=4)
        ui.text(screen, 'Welcome back', 26, ui.NAVY, (350, 260), bold=True)
        ui.text(screen, 'Log in to pick up where you left off.', 13, ui.MUTED, (350, 296))
        self.form.draw(screen)
        self.show.draw(screen)
        if self.error:
            ui.text(screen, self.error, 13, ui.ERROR, (480, 472), anchor='center')
        self.submit.draw(screen)
        self.switch.draw(screen)


class SignUpScreen:
    def __init__(self, app):
        self.app = app
        self.fields = [
            TextInput((350, 240, 260, 42), 'Name', 'user', classic=True),
            TextInput((350, 292, 260, 42), 'Username', 'at', classic=True),
            TextInput((350, 344, 260, 42), 'Email', 'mail', classic=True),
            TextInput((350, 396, 260, 42), 'Password (8+ characters)', 'lock', secret=True, classic=True),
        ]
        self.form = Form(self.fields)
        self.show = Toggle((352, 452), 'Show password')
        self.submit = Button((350, 506, 260, 44), 'Sign up', 'classic')
        self.switch = Button((350, 562, 260, 24), 'Already have an account? Log in', 'link')
        self.error = ''
        self.fields[0].focused = True

    def attempt(self):
        try:
            self.app.log_in(self.app.backend.sign_up(*self.form.values()))
        except AccountError as e:
            self.error = str(e)

    def handle(self, event):
        if self.show.clicked(event):
            self.fields[3].reveal = self.show.on
        elif self.switch.clicked(event):
            self.app.go(LoginScreen(self.app))
        elif self.submit.clicked(event) or pressed_enter(event):
            self.attempt()
        elif pressed_escape(event):
            self.app.go(LoginScreen(self.app))
        else:
            self.form.handle(event)

    def update(self, dt):
        self.form.update(dt)

    def draw(self, screen):
        ui.background(screen)
        ui.card_with_art(screen, (310, 36, 340, 568), 112, 14)
        ui.text(screen, 'KARZ', 30, ui.WHITE, (480, 84), bold=True, anchor='center', tracking=8)
        ui.text(screen, 'Create account', 26, ui.NAVY, (350, 170), bold=True)
        ui.text(screen, 'Save your progress across devices.', 13, ui.MUTED, (350, 206))
        self.form.draw(screen)
        self.show.draw(screen)
        if self.error:
            ui.text(screen, self.error, 13, ui.ERROR, (480, 486), anchor='center')
        self.submit.draw(screen)
        self.switch.draw(screen)


class HomeScreen:
    def __init__(self, app):
        self.app = app
        self.settings = Button((888, 22, 46, 46), '', 'ghost', 'gear')
        self.profile = Button((830, 22, 46, 46), '', 'ghost', 'user')
        self.play = Button((350, 312, 260, 64), 'Play', 'hero')
        self.leaderboard = Button((350, 396, 126, 44), 'Leaderboard', 'secondary')
        self.achievements = Button((484, 396, 126, 44), 'Achievements', 'secondary')
        self.accounts = Button((350, 452, 260, 44), 'All accounts', 'secondary') if app.account.is_admin else None

    def handle(self, event):
        if self.settings.clicked(event):
            self.app.go(SettingsScreen(self.app))
        elif self.profile.clicked(event):
            self.app.go(ProfileScreen(self.app))
        elif self.play.clicked(event) or pressed_enter(event):
            self.app.go(MapSelectScreen(self.app))
        elif self.leaderboard.clicked(event):
            self.app.go(LeaderboardScreen(self.app))
        elif self.achievements.clicked(event):
            self.app.go(AchievementsScreen(self.app))
        elif self.accounts is not None and self.accounts.clicked(event):
            self.app.go(AdminScreen(self.app))

    def update(self, dt):
        pass

    def draw(self, screen, interactive=True):
        ui.background(screen)
        ui.text(screen, 'KARZ', 18, ui.ON_BG, (28, 26), bold=True, tracking=5)
        signed_in = ui.text(screen, f'Signed in as {self.app.account.name}', 13, ui.ON_BG_SOFT, (28, 50))
        if self.app.account.is_admin:
            ui.chip(screen, 'ADMIN', ui.BUTTON, (signed_in.right/ui.S+8, 47))
        ui.text(screen, 'KARZ', 84, ui.ON_BG, (480, 194), bold=True, anchor='center', tracking=22)
        ui.text(screen, 'TOWER DEFENSE', 16, ui.ON_BG_SOFT, (480, 252), anchor='center', tracking=8)
        hover = None if interactive else False
        for button in (self.settings, self.profile, self.play, self.leaderboard, self.achievements, self.accounts):
            if button is not None:
                button.draw(screen, hover)


class SettingsScreen:
    def __init__(self, app):
        self.app = app
        self.home = HomeScreen(app)
        account = app.account
        self.name = TextInput((340, 136, 280, 42), 'Name', 'user', value=account.name)
        self.username = TextInput((340, 188, 280, 42), 'Username', 'at', value=account.username)
        self.email = TextInput((340, 240, 280, 42), 'Email', 'mail', value=account.email)
        self.new_password = TextInput((340, 292, 280, 42), 'New password (optional)', 'lock', secret=True)
        self.current_password = TextInput((340, 344, 280, 42), 'Current password', 'lock', secret=True)
        self.form = Form([self.name, self.username, self.email, self.new_password, self.current_password])
        self.cancel = Button((340, 432, 134, 44), 'Cancel', 'secondary')
        self.save = Button((486, 432, 134, 44), 'Save')
        self.logout = Button((340, 516, 280, 30), 'Log out', 'link')
        self.message, self.message_color = '', ui.ERROR

    def attempt(self):
        try:
            self.app.account = self.app.backend.update_account(
                self.app.account, self.current_password.value, self.name.value,
                self.username.value, self.email.value, self.new_password.value)
            self.message, self.message_color = 'Changes saved.', ui.SUCCESS
            self.new_password.value = self.current_password.value = ''
        except AccountError as e:
            self.message, self.message_color = str(e), ui.ERROR

    def handle(self, event):
        if self.cancel.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))
        elif self.save.clicked(event) or pressed_enter(event):
            self.attempt()
        elif self.logout.clicked(event):
            self.app.log_out()
        else:
            self.form.handle(event)

    def update(self, dt):
        self.form.update(dt)

    def draw(self, screen):
        self.home.draw(screen, interactive=False)
        ui.dim(screen, (70, 40, 10, 80))
        ui.card(screen, (300, 40, 360, 524))
        ui.text(screen, 'Account settings', 24, ui.NAVY, (340, 68), bold=True)
        ui.text(screen, 'Enter your current password to save changes.', 13, ui.MUTED, (340, 102))
        self.form.draw(screen)
        if self.message:
            ui.text(screen, self.message, 13, self.message_color, (480, 410), anchor='center')
        self.cancel.draw(screen)
        self.save.draw(screen)
        ui.line(screen, (236, 222, 196), (340, 500), (620, 500))
        self.logout.draw(screen)


class MapSelectScreen:
    def __init__(self, app):
        self.app = app
        self.back = Button((24, 22, 46, 46), '', 'ghost', 'back')
        self.cards = [pygame.Rect(44+i*224, 168, 200, 280) for i in range(len(DIFFICULTIES))]
        self.hint = ''
        try:
            self.unlocked = app.backend.unlocked_difficulties(app.account)
        except AccountError as e:
            self.unlocked = ()
            self.hint = str(e)
        self.thumbs = {}
        self.locked_thumbs = {}
        for difficulty in DIFFICULTIES:
            thumb = ui.load_image(difficulty['map_image'], (176, 106), radius=8)
            self.thumbs[difficulty['name']] = thumb
            locked = thumb.copy()
            locked.fill((120, 110, 100, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.locked_thumbs[difficulty['name']] = locked
        self.prompt = None
        self.new_button = Button((330, 362, 142, 44), 'New game', 'secondary')
        self.continue_button = Button((488, 362, 142, 44), 'Continue')

    # if you have a save for this map we ask if you wanna continue
    # otherwise it just starts a new game
    def start(self, difficulty, sandbox=False):
        mode = 'sandbox' if sandbox else 'regular'
        try:
            saved = self.app.backend.load_checkpoint(self.app.account, difficulty['name'], mode)
        except (AccountError, AccessDenied):
            saved = None
        if isinstance(saved, dict) and saved.get('version') == CHECKPOINT_VERSION:
            self.prompt = (difficulty, sandbox, saved)
        elif sandbox:
            self.app.play(difficulty, sandbox=True)
        else:
            self.app.play(difficulty)

    # continue loads your save and new game deletes it first so the old one doesnt come back
    def handle_prompt(self, event):
        difficulty, sandbox, saved = self.prompt
        if self.continue_button.clicked(event) or pressed_enter(event):
            self.prompt = None
            self.app.play(difficulty, sandbox=sandbox, resume=saved)
        elif self.new_button.clicked(event):
            self.prompt = None
            try:
                self.app.backend.clear_checkpoint(self.app.account, difficulty['name'], 'sandbox' if sandbox else 'regular')
            except (AccountError, AccessDenied):
                pass
            self.app.play(difficulty, sandbox=sandbox)
        elif pressed_escape(event):
            self.prompt = None

    def draw_prompt(self, screen):
        difficulty, sandbox, saved = self.prompt
        ui.dim(screen, (70, 40, 10, 110))
        ui.card(screen, (310, 214, 340, 212))
        ui.text(screen, 'Continue your game?', 22, ui.NAVY, (480, 246), bold=True, anchor='center')
        mode = 'Sandbox' if sandbox else 'Regular'
        ui.text(screen, f"{difficulty['map_name']}  ·  {difficulty['name']}  ·  {mode}", 13, ui.MUTED, (480, 276), anchor='center')
        wave = int(saved['wave'])
        ui.text(screen, f'Wave {wave} cleared. Pick up at wave {wave+1}?', 15, ui.INK, (480, 306), bold=True, anchor='center')
        towers = len(saved.get('towers', []))
        details = f"{saved['lives']} lives  ·  {towers} tower{'s' if towers != 1 else ''}"
        if not sandbox:
            details += f"  ·  ${saved['money']}"
        ui.text(screen, details, 13, ui.MUTED, (480, 332), anchor='center')
        self.new_button.draw(screen)
        self.continue_button.draw(screen)

    def is_open(self, difficulty):
        return difficulty['name'] in self.unlocked

    @staticmethod
    def buttons(rect):
        return pygame.Rect(rect.x+16, rect.y+234, 80, 32), pygame.Rect(rect.x+104, rect.y+234, 80, 32)

    def handle(self, event):
        if self.prompt is not None:
            self.handle_prompt(event)
            return
        if self.back.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (rect, difficulty) in enumerate(zip(self.cards, DIFFICULTIES)):
                if not rect.collidepoint(event.pos):
                    continue
                if not self.is_open(difficulty):
                    if not self.unlocked:
                        return
                    self.hint = f'Beat {DIFFICULTY_NAMES[i-1]} to unlock {difficulty["name"]}.'
                    return
                play, sandbox = self.buttons(rect.move(0, -6))
                if play.collidepoint(event.pos):
                    self.start(difficulty)
                elif sandbox.collidepoint(event.pos):
                    self.start(difficulty, sandbox=True)

    def update(self, dt):
        pass

    def draw(self, screen):
        ui.background(screen)
        self.back.draw(screen)
        ui.text(screen, 'Choose a difficulty', 32, ui.ON_BG, (480, 74), bold=True, anchor='center')
        if self.app.account.is_admin and self.unlocked:
            subtitle = 'Admin: every difficulty is unlocked.'
        else:
            subtitle = self.hint or 'Beat a difficulty to unlock the next one and its sandbox.'
        ui.text(screen, subtitle, 14, ui.ON_BG_SOFT, (480, 112), anchor='center')
        mouse = ui.mouse_pos()
        for i, (rect, difficulty) in enumerate(zip(self.cards, DIFFICULTIES)):
            open_ = self.is_open(difficulty)
            hover = open_ and rect.collidepoint(mouse)
            r = rect.move(0, -6) if hover else rect
            ui.card(screen, r, 12)
            thumb = self.thumbs[difficulty['name']] if open_ else self.locked_thumbs[difficulty['name']]
            ui.blit(screen, thumb, (r.x+12, r.y+12))
            if not open_:
                ui.circle(screen, (r.x+100, r.y+65), 22, (255, 250, 240))
                ui.icon(screen, 'lock', ui.INK, 22, (r.x+100, r.y+64))
            ui.chip(screen, difficulty['name'].upper(), difficulty['color'] if open_ else (178, 166, 150), (r.x+16, r.y+134))
            ui.text(screen, difficulty['map_name'], 17, ui.NAVY if open_ else (150, 136, 118), (r.x+16, r.y+168), bold=True)
            blurb = difficulty['blurb'] if open_ else f'Beat {DIFFICULTY_NAMES[i-1]} to unlock.'
            for j, line in enumerate(ui.wrap(blurb, 13, 168)):
                ui.text(screen, line, 13, ui.MUTED, (r.x+16, r.y+196+j*18))
            if open_:
                play, sandbox = self.buttons(r)
                Button(play, 'Play').draw(screen)
                Button(sandbox, 'Sandbox', 'secondary').draw(screen)
            else:
                Button((r.x+16, r.y+234, 168, 32), 'Locked', 'disabled').draw(screen, False)
        if self.prompt is not None:
            self.draw_prompt(screen)


# regular and sandbox have different leaderboards
# sandbox goes forever so most waves makes more sense there than best time
BOARD_TABS = {
    'regular': (('score', 'Top score'), ('time', 'Best time'), ('lives', 'Fewest lives lost')),
    'sandbox': (('waves', 'Most waves'), ('score', 'Top score')),
}
BOARD_COLUMN = {'score': 'Score', 'time': 'Time', 'lives': 'Lives lost', 'waves': 'Waves'}
MODE_TABS = (('regular', 'Regular'), ('sandbox', 'Sandbox'))
EMPTY_BOARD = {
    'score': 'No games yet. Play one to get on the board!',
    'time': 'No wins yet. Beat a level to get on the board!',
    'lives': 'No wins yet. Beat a level to get on the board!',
    'waves': 'No sandbox games yet. Clear a wave in sandbox, then leave to get on the board!',
}
MEDALS = ((222, 172, 48), (168, 172, 180), (196, 128, 72))


class LeaderboardScreen:
    def __init__(self, app):
        self.app = app
        self.back = Button((24, 22, 46, 46), '', 'ghost', 'back')
        self.filters = [pygame.Rect(270+i*86, 144, 78, 26) for i in range(len(DIFFICULTY_NAMES)+1)]
        self.modes = [pygame.Rect(776+i*86, 40, 80, 30) for i in range(len(MODE_TABS))]
        self.mode, self.kind, self.difficulty = 'regular', 'score', None
        self.load()

    @property
    def board_tabs(self):
        return BOARD_TABS[self.mode]

    @property
    def tabs(self):
        x = 480-(len(self.board_tabs)*164-8)/2
        return [pygame.Rect(x+i*164, 96, 156, 36) for i in range(len(self.board_tabs))]

    def load(self):
        self.error = ''
        try:
            self.entries = self.app.backend.leaderboard(self.kind, self.difficulty, mode=self.mode)
        except AccountError as e:
            self.entries = []
            self.error = str(e)

    def handle(self, event):
        if self.back.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, (mode, _) in zip(self.modes, MODE_TABS):
                if rect.collidepoint(event.pos) and mode != self.mode:
                    self.mode, self.kind = mode, BOARD_TABS[mode][0][0]
                    self.load()
                    return
            for rect, (kind, _) in zip(self.tabs, self.board_tabs):
                if rect.collidepoint(event.pos):
                    self.kind = kind
                    self.load()
            for rect, difficulty in zip(self.filters, (None,)+DIFFICULTY_NAMES):
                if rect.collidepoint(event.pos):
                    self.difficulty = difficulty
                    self.load()

    def update(self, dt):
        pass

    def value(self, entry):
        if self.kind == 'score':
            return f'{int(entry.value):,}'
        if self.kind == 'time':
            return format_time(entry.value)
        return str(int(entry.value))

    def draw(self, screen):
        ui.background(screen)
        self.back.draw(screen)
        ui.text(screen, 'Leaderboard', 30, ui.ON_BG, (480, 58), bold=True, anchor='center')
        mouse = ui.mouse_pos()
        for rect, (mode, label) in zip(self.modes, MODE_TABS):
            active = mode == self.mode
            fill = ui.BUTTON if active else (ui.PAPER_HOVER if rect.collidepoint(mouse) else ui.PAPER)
            ui.rounded(screen, rect, fill, 15, None if active else ui.PAPER_EDGE, 0 if active else 1)
            ui.text(screen, label, 13, ui.WHITE if active else ui.INK, rect.center, bold=True, anchor='center')
        for rect, (kind, label) in zip(self.tabs, self.board_tabs):
            active = kind == self.kind
            fill = ui.BUTTON if active else (ui.PAPER_HOVER if rect.collidepoint(mouse) else ui.PAPER)
            ui.rounded(screen, rect, fill, 18, None if active else ui.PAPER_EDGE, 0 if active else 1)
            ui.text(screen, label, 14, ui.WHITE if active else ui.INK, rect.center, bold=True, anchor='center')
        for rect, difficulty in zip(self.filters, (None,)+DIFFICULTY_NAMES):
            active = difficulty == self.difficulty
            color = DIFFICULTY_STYLE[difficulty][0] if difficulty else ui.BUTTON
            ui.rounded(screen, rect, color if active else (255, 250, 240, 200), 13, None if active else color, 0 if active else 1)
            ui.text(screen, difficulty or 'All', 12, ui.WHITE if active else color, rect.center, bold=True, anchor='center')
        card = pygame.Rect(150, 182, 660, 446)
        ui.card(screen, card, 12)
        columns = ((174, '#'), (214, 'Player'), (470, BOARD_COLUMN[self.kind]), (586, 'Difficulty'), (700, 'Date'))
        for x, label in columns:
            ui.text(screen, label.upper(), 11, ui.MUTED, (x, 194), bold=True, tracking=1)
        ui.line(screen, ui.PAPER_EDGE, (166, 214), (794, 214))
        if self.error:
            ui.text(screen, self.error, 15, ui.ERROR, (480, 400), anchor='center')
        elif not self.entries:
            ui.text(screen, EMPTY_BOARD[self.kind], 15, ui.MUTED, (480, 400), anchor='center')
        for i, entry in enumerate(self.entries):
            y = 220+i*16.2
            mine = entry.username == self.app.account.username
            if mine:
                ui.rounded(screen, (162, y-1, 636, 16), (228, 236, 250), 6)
            if entry.rank <= 3:
                ui.circle(screen, (180, y+7), 7, MEDALS[entry.rank-1])
                ui.text(screen, str(entry.rank), 10, ui.WHITE, (180, y+7), bold=True, anchor='center')
            else:
                ui.text(screen, str(entry.rank), 12, ui.MUTED, (180, y+7), anchor='center')
            if entry.flawless:
                ui.rounded(screen,(209,y-1,min(245,ui.text_width(entry.username,12,True)+12),16),
                           (255,247,214),4,(191,145,42),1)
            ui.text(screen, entry.username, 12, ui.NAVY, (214, y), bold=mine or entry.flawless)
            ui.text(screen, self.value(entry), 12, ui.NAVY, (470, y), bold=True)
            ui.text(screen, entry.difficulty, 12, DIFFICULTY_STYLE[entry.difficulty][0], (586, y), bold=True)
            ui.text(screen, entry.played_at[:10], 12, ui.MUTED, (700, y))
        ui.text(screen, f'Top {LEADERBOARD_SIZE} players, best result each', 11, ui.MUTED, (794, 612), anchor='topright')
        ui.text(screen,'Gold name border: victory with no lives lost',11,(176,128,30),(166,612))


class AchievementsScreen:
    COLUMNS = 2
    CARD = (424, 88)
    GOLD = (255, 214, 120)
    LOCKED = (196, 186, 170)

    def __init__(self, app):
        self.app = app
        self.back = Button((24, 22, 46, 46), '', 'ghost', 'back')
        self.error = ''
        try:
            self.unlocked = self.app.backend.achievements(self.app.account)
        except (AccountError, AccessDenied) as e:
            self.unlocked = {}
            self.error = str(e)

    def handle(self, event):
        if self.back.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))

    def update(self, dt):
        pass

    def card_rect(self, index):
        w, h = self.CARD
        col, row = index % self.COLUMNS, index//self.COLUMNS
        return pygame.Rect(48+col*(w+16), 168+row*(h+14), w, h)

    def draw(self, screen):
        ui.background(screen)
        self.back.draw(screen)
        ui.text(screen, 'Achievements', 30, ui.ON_BG, (480, 58), bold=True, anchor='center')
        done = sum(a.id in self.unlocked for a in ACHIEVEMENTS)
        ui.text(screen, f'{done} of {len(ACHIEVEMENTS)} unlocked', 14, ui.ON_BG_SOFT, (480, 94), anchor='center')
        ui.rounded(screen, (330, 118, 300, 10), (255, 250, 240, 200), 5)
        if done:
            ui.rounded(screen, (330, 118, max(10, 300*done/len(ACHIEVEMENTS)), 10), ui.BUTTON, 5)
        if self.error:
            ui.text(screen, self.error, 13, ui.ERROR, (480, 146), anchor='center')
        else:
            ui.text(screen, 'Achievements unlock in regular games, not sandbox.', 12, ui.ON_BG_SOFT, (480, 146), anchor='center')
        for i, achievement in enumerate(ACHIEVEMENTS):
            rect = self.card_rect(i)
            got = achievement.id in self.unlocked
            ui.card(screen, rect, 12)
            if not got:
                ui.rounded(screen, rect, (246, 240, 230, 110), 12)
            center = (rect.x+44, rect.centery)
            ui.circle(screen, center, 26, self.GOLD if got else self.LOCKED)
            ui.icon(screen, 'star' if got else 'lock', ui.BUTTON if got else (130, 120, 106), 26, center)
            ui.text(screen, achievement.name, 17, ui.NAVY if got else ui.MUTED, (rect.x+86, rect.y+18), bold=True)
            ui.text(screen, achievement.description, 13, ui.INK if got else ui.MUTED, (rect.x+86, rect.y+44))
            status = f'Unlocked {self.unlocked[achievement.id][:10]}' if got else 'Locked'
            ui.text(screen, status, 11, ui.SUCCESS if got else ui.MUTED, (rect.x+86, rect.y+64), bold=got)


def format_joined(created_at):
    try:
        year, month, day = (int(part) for part in created_at[:10].split('-'))
    except ValueError:
        return ''
    months = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
    return f'{months[month-1]} {day}, {year}' if 1 <= month <= 12 else ''


class ProfileScreen:
    GOLD = (255, 214, 120)
    LOCKED = (196, 186, 170)

    def __init__(self, app):
        self.app = app
        self.back = Button((24, 22, 46, 46), '', 'ghost', 'back')
        self.edit = Button((660, 152, 100, 22), 'Edit account', 'link')
        self.error = ''
        self.stats, self.unlocked, self.open_levels = None, {}, DIFFICULTY_NAMES
        try:
            self.stats = self.app.backend.profile_stats(self.app.account)
            self.unlocked = self.app.backend.achievements(self.app.account)
            self.open_levels = self.app.backend.unlocked_difficulties(self.app.account)
        except (AccountError, AccessDenied) as e:
            self.error = str(e)

    def handle(self, event):
        if self.back.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))
        elif self.edit.clicked(event):
            self.app.go(SettingsScreen(self.app))

    def update(self, dt):
        pass

    def draw(self, screen):
        account = self.app.account
        ui.background(screen)
        self.back.draw(screen)
        ui.card_with_art(screen, (160, 36, 640, 568), 88)
        name = ui.text(screen, account.name, 26, ui.NAVY, (200, 148), bold=True)
        if account.is_admin:
            ui.chip(screen, 'ADMIN', ui.BUTTON, (name.right/ui.S+10, 155))
        details = [f'@{account.username}', account.email]
        if self.stats and format_joined(self.stats.joined):
            details.append(f'Joined {format_joined(self.stats.joined)}')
        ui.text(screen, '  ·  '.join(details), 13, ui.MUTED, (200, 186))
        self.edit.draw(screen)
        if self.stats is None:
            ui.text(screen, self.error or 'Profile unavailable.', 15, ui.ERROR, (480, 400), anchor='center')
            return

        numbers = ((f'{self.stats.best_score:,}', 'Best score'), (f'{self.stats.games_played:,}', 'Games'),
                   (f'{self.stats.wins:,}', 'Wins'), (f'{self.stats.total_kills:,}', 'Kills'))
        for i, (value, label) in enumerate(numbers):
            x = 200+i*142
            ui.text(screen, value, 28, ui.NAVY, (x, 230), bold=True)
            ui.text(screen, label.upper(), 10, ui.MUTED, (x, 266), bold=True, tracking=1)

        ui.text(screen, 'BEST SCORES', 10, ui.MUTED, (200, 312), bold=True, tracking=1)
        for i, difficulty in enumerate(DIFFICULTY_NAMES):
            box = pygame.Rect(200+i*142, 334, 134, 64)
            color = DIFFICULTY_STYLE[difficulty][0]
            best = self.stats.best_by_difficulty.get(difficulty)
            ui.rounded(screen, box, (246, 238, 222), 10)
            ui.circle(screen, (box.x+18, box.y+20), 4, color)
            ui.text(screen, difficulty, 12, color, (box.x+28, box.y+20), bold=True, anchor='midleft')
            if best is not None:
                ui.text(screen, f'{best:,}', 18, ui.NAVY, (box.x+14, box.y+44), bold=True, anchor='midleft')
            else:
                label = '—' if difficulty in self.open_levels else 'Locked'
                ui.text(screen, label, 13, ui.MUTED, (box.x+14, box.y+44), anchor='midleft')

        done = sum(a.id in self.unlocked for a in ACHIEVEMENTS)
        ui.text(screen, 'ACHIEVEMENTS', 10, ui.MUTED, (200, 428), bold=True, tracking=1)
        ui.text(screen, f'{done} of {len(ACHIEVEMENTS)}', 12, ui.MUTED, (760, 427), anchor='topright')
        for i, achievement in enumerate(ACHIEVEMENTS):
            col, row = i % 2, i//2
            x, y = 200+col*290, 464+row*34
            got = achievement.id in self.unlocked
            ui.circle(screen, (x+10, y), 10, self.GOLD if got else (236, 228, 214))
            ui.icon(screen, 'star' if got else 'lock', ui.BUTTON if got else (176, 164, 146), 11, (x+10, y))
            ui.text(screen, achievement.name, 13, ui.NAVY if got else (176, 164, 146), (x+28, y), bold=got, anchor='midleft')
            if got:
                ui.text(screen, format_joined(self.unlocked[achievement.id]), 11, ui.MUTED, (x+270, y), anchor='midright')

class AdminScreen:
    ROW = 30
    VISIBLE = 13

    def __init__(self, app):
        self.app = app
        self.back = Button((24, 22, 46, 46), '', 'ghost', 'back')
        self.scroll = 0
        self.message, self.message_color = '', ui.ERROR
        self.load()

    def load(self):
        try:
            self.summaries = self.app.backend.list_accounts(self.app.account)
        except AccessDenied as e:
            self.summaries = []
            self.message = str(e)
        self.scroll = max(0, min(self.scroll, len(self.summaries)-self.VISIBLE))

    def row_button(self, index):
        y = 172+(index-self.scroll)*self.ROW
        return pygame.Rect(812, y+2, 98, 24)

    def handle(self, event):
        if self.back.clicked(event) or pressed_escape(event):
            self.app.go(HomeScreen(self.app))
        elif event.type == pygame.MOUSEWHEEL:
            self.scroll = max(0, min(self.scroll-event.y, max(0, len(self.summaries)-self.VISIBLE)))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i in range(self.scroll, min(len(self.summaries), self.scroll+self.VISIBLE)):
                summary = self.summaries[i]
                if summary.account.id != self.app.account.id and self.row_button(i).collidepoint(event.pos):
                    new_role = 'user' if summary.account.is_admin else 'admin'
                    try:
                        updated = self.app.backend.set_role(self.app.account, summary.account.id, new_role)
                        self.message, self.message_color = f'{updated.username} is now {"an admin" if updated.is_admin else "a user"}.', ui.SUCCESS
                    except (AccessDenied, AccountError) as e:
                        self.message, self.message_color = str(e), ui.ERROR
                    self.load()
                    return

    def update(self, dt):
        pass

    def draw(self, screen):
        ui.background(screen)
        self.back.draw(screen)
        ui.text(screen, 'All accounts', 30, ui.ON_BG, (480, 58), bold=True, anchor='center')
        admins = sum(s.account.is_admin for s in self.summaries)
        ui.text(screen, f'{len(self.summaries)} accounts · {admins} admin{"s" if admins != 1 else ""}', 14, ui.ON_BG_SOFT, (480, 94), anchor='center')
        ui.card(screen, (30, 122, 900, 488), 12)
        columns = ((48, 'Name'), (196, 'Username'), (330, 'Email'), (530, 'Role'), (602, 'Unlocked'), (692, 'Best'), (756, 'Games'), (812, ''))
        for x, label in columns:
            ui.text(screen, label.upper(), 11, ui.MUTED, (x, 136), bold=True, tracking=1)
        ui.line(screen, ui.PAPER_EDGE, (44, 160), (916, 160))
        mouse = ui.mouse_pos()
        for i in range(self.scroll, min(len(self.summaries), self.scroll+self.VISIBLE)):
            s, a = self.summaries[i], self.summaries[i].account
            y = 172+(i-self.scroll)*self.ROW
            me = a.id == self.app.account.id
            if me:
                ui.rounded(screen, (40, y-2, 880, 28), (228, 236, 250), 8)
            ui.text(screen, self.fit(a.name, 13, 140), 13, ui.NAVY, (48, y+6), bold=True)
            ui.text(screen, self.fit(a.username, 13, 126), 13, ui.INK, (196, y+6))
            ui.text(screen, self.fit(a.email, 13, 192), 13, ui.INK, (330, y+6))
            ui.chip(screen, 'ADMIN' if a.is_admin else 'USER', ui.BUTTON if a.is_admin else (150, 140, 126), (530, y+3))
            top = s.unlocked[-1]
            ui.text(screen, top, 13, DIFFICULTY_STYLE[top][0], (602, y+6), bold=True)
            ui.text(screen, f'{s.best_score:,}', 13, ui.INK, (692, y+6))
            ui.text(screen, str(s.games_played), 13, ui.INK, (756, y+6))
            if me:
                ui.text(screen, 'You', 12, ui.MUTED, (861, y+8), anchor='midtop')
            else:
                button = Button(self.row_button(i), 'Make user' if a.is_admin else 'Make admin', 'small')
                button.draw(screen, button.rect.collidepoint(mouse))
        if len(self.summaries) > self.VISIBLE:
            shown = f'{self.scroll+1}-{min(len(self.summaries), self.scroll+self.VISIBLE)} of {len(self.summaries)} · scroll for more'
            ui.text(screen, shown, 12, ui.MUTED, (916, 590), anchor='topright')
        if self.message:
            ui.text(screen, self.message, 13, self.message_color, (48, 590))

    @staticmethod
    def fit(value, size, width):
        if ui.text_width(value, size) <= width:
            return value
        while value and ui.text_width(value+'…', size) > width:
            value = value[:-1]
        return value+'…'
