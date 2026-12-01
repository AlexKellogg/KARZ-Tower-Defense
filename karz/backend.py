import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from numbers import Real

from karz.achievements import ACHIEVEMENT_IDS

DIFFICULTY_NAMES = ('Easy', 'Medium', 'Hard', 'Impossible')
ROLES = ('user', 'admin')
LEADERBOARD_KINDS = ('score', 'time', 'lives', 'waves')
# every game is either regular which counts for unlocks or sandbox which is just for fun
MODES = ('regular', 'sandbox')
LEADERBOARD_SIZE = 25


class AccountError(ValueError):
    pass


class AccessDenied(PermissionError):
    pass


# means the server was down so the score got saved on your computer to upload later
class ScoreQueued(AccountError):
    pass


@dataclass(frozen=True)
class Account:
    id: int
    name: str
    username: str
    email: str
    role: str = 'user'

    @property
    def is_admin(self):
        return self.role == 'admin'


@dataclass(frozen=True)
class RunResult:
    difficulty: str
    won: bool
    score: int
    time_seconds: float
    lives_lost: int
    waves_cleared: int
    kills: int
    sandbox: bool = False

    # turns the sandbox true or false into the word we save in the database
    @property
    def mode(self):
        return 'sandbox' if self.sandbox else 'regular'


@dataclass(frozen=True)
class AccountSummary:
    account: Account
    unlocked: tuple
    best_score: int
    games_played: int
    joined: str


@dataclass(frozen=True)
class ProfileStats:
    best_score: int
    best_by_difficulty: dict
    games_played: int
    wins: int
    total_kills: int
    joined: str


@dataclass(frozen=True)
class LeaderboardEntry:
    rank: int
    username: str
    value: float
    difficulty: str
    played_at: str
    flawless: bool = False


# limits for saved games so nobody can send the server a massive or broken save
# if we ever change what a save looks like we bump the version and old saves just wont load
CHECKPOINT_VERSION = 1
MAX_CHECKPOINT_BYTES = 20_000
MAX_CHECKPOINT_TOWERS = 300
CHECKPOINT_NUMBERS = {'wave': (1, 1000), 'lives': (0, 1000), 'kills': (0, 10**7), 'leaked': (0, 10**7),
                      'money': (0, 10**9), 'elapsed': (0, 10**7)}


# checks a saved game before it gets stored and gives it back as json text
# every number has to be in range and every tower has to be a real tower type inside the map
# the local version and the server version both use this so they reject the exact same stuff
def checkpoint_json(difficulty, mode, state):
    if difficulty not in DIFFICULTY_NAMES:
        raise AccountError('Unknown difficulty.')
    if mode not in MODES:
        raise AccountError('Unknown mode.')
    invalid = AccountError('Saved game is invalid.')
    if not isinstance(state, dict) or state.get('version') != CHECKPOINT_VERSION:
        raise invalid
    for key, (low, high) in CHECKPOINT_NUMBERS.items():
        value = state.get(key)
        if isinstance(value, bool) or not isinstance(value, Real) or not low <= value <= high:
            raise invalid
    towers = state.get('towers')
    if not isinstance(towers, list) or len(towers) > MAX_CHECKPOINT_TOWERS:
        raise invalid
    for tower in towers:
        if not isinstance(tower, dict) or not {'x','y','level'} <= set(tower) or set(tower)-{'x','y','level','type','priority','invested'}:
            raise invalid
        invested = tower.get('invested',0)
        if isinstance(invested,bool) or not isinstance(invested,int) or not 0 <= invested <= 100000:
            raise invalid
        if tower.get('priority','first') not in ('first','last','near','far','random','strongest','weakest'):
            raise invalid
        if tower.get('type','cannon') not in ('cannon','cryo','mortar'):
            raise invalid
        if not all(isinstance(tower[k], Real) and not isinstance(tower[k], bool) for k in ('x','y','level')):
            raise invalid
        if not (0 <= tower['x'] <= 960 and 0 <= tower['y'] <= 576 and 0 <= tower['level'] <= 10):
            raise invalid
    for key in ('earned','spent'):
        value = state.get(key,0)
        if isinstance(value,bool) or not isinstance(value,int) or not 0 <= value <= 10**9:
            raise invalid
    text = json.dumps(state, sort_keys=True)
    if len(text) > MAX_CHECKPOINT_BYTES:
        raise invalid
    return text


def achievement_ids(ids):
    """Checks a list of achievement ids sent by the game and returns them without duplicates, in order."""
    if isinstance(ids, str) or not all(isinstance(i, str) for i in ids):
        raise AccountError('Achievement ids must be a list of names.')
    unknown = [i for i in ids if i not in ACHIEVEMENT_IDS]
    if unknown:
        raise AccountError(f'Unknown achievement: {unknown[0]}')
    return tuple(dict.fromkeys(ids))


def unlocked_for(role, highest_won_index):
    if role == 'admin':
        return DIFFICULTY_NAMES
    return DIFFICULTY_NAMES[:min(len(DIFFICULTY_NAMES), highest_won_index+2)]


class Backend(ABC):
    @abstractmethod
    def sign_up(self, name, username, email, password):
        """Create a regular user. Returns Account. Raises AccountError."""

    @abstractmethod
    def log_in(self, email, password):
        """Returns Account. Raises AccountError."""

    @abstractmethod
    def update_account(self, account, current_password, name, username, email, new_password=''):
        """Returns the updated Account. Raises AccountError."""

    @abstractmethod
    def unlocked_difficulties(self, account):
        """Returns the difficulty names this account may play, in order."""

    @abstractmethod
    def record_run(self, account, result):
        """Saves a finished game. Returns the names of difficulties newly unlocked by it. Raises AccessDenied."""

    @abstractmethod
    def profile_stats(self, account):
        """Returns ProfileStats for this account. Best scores count regular games only; games played counts both modes."""

    @abstractmethod
    def leaderboard(self, kind, difficulty=None, limit=LEADERBOARD_SIZE, mode='regular'):
        """kind is 'score', 'time', 'lives' or 'waves'; mode is 'regular' or 'sandbox'. One entry per player (their best)."""

    @abstractmethod
    def list_accounts(self, requester):
        """Admins only. Returns list of AccountSummary. Raises AccessDenied for regular users."""

    @abstractmethod
    def set_role(self, requester, account_id, role):
        """Admins only. Returns the updated Account. Raises AccessDenied."""

    @abstractmethod
    def save_checkpoint(self, account, difficulty, mode, state):
        """Keeps the game state reached after a cleared wave, replacing any earlier one for that level and mode."""

    @abstractmethod
    def load_checkpoint(self, account, difficulty, mode):
        """Returns the saved state dict, or None."""

    @abstractmethod
    def clear_checkpoint(self, account, difficulty, mode):
        """Removes the saved state for that level and mode, if any."""

    @abstractmethod
    def achievements(self, account):
        """Returns {achievement id: unlocked_at} for everything this account has unlocked."""

    @abstractmethod
    def unlock_achievements(self, account, ids):
        """Saves unlocked achievements. Ids already unlocked are ignored. Returns the ids that were new."""
