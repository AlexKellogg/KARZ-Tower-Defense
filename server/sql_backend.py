import hashlib
import json
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import (Boolean, Float, ForeignKey, Integer, LargeBinary, String, Text, case, create_engine, delete, func,
                        select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool

from karz.backend import (DIFFICULTY_NAMES, LEADERBOARD_KINDS, LEADERBOARD_SIZE, MODES, ROLES, AccessDenied, Account, ProfileStats,
                     AccountError, AccountSummary, Backend, LeaderboardEntry, achievement_ids, checkpoint_json,
                     unlocked_for)
from karz.local_backend import EMAIL_RE, MIN_PASSWORD, _hash
from server.migrate import upgrade_database

# if nobody sets DATABASE_URL we just use a sqlite file next to the server
# tokens expire after 30 days and then you gotta log in again
DEFAULT_URL = 'sqlite:///karz_server.db'
TOKEN_LIFETIME = timedelta(days=30)
TIME_FORMAT = '%Y-%m-%d %H:%M:%S'


def _now():
    return datetime.now(timezone.utc).strftime(TIME_FORMAT)


# hosts like render give a url that starts with postgres
# sqlalchemy needs to know which driver to use so we swap it to postgresql plus psycopg
def normalize_url(url):
    for prefix in ('postgres://', 'postgresql://'):
        if url.startswith(prefix):
            return 'postgresql+psycopg://'+url[len(prefix):]
    return url


# we only ever store a sha256 hash of the token never the real thing
# so even if someone got the whole database they still couldnt log in as anyone
def _token_key(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Base(DeclarativeBase):
    pass


# each of these classes is one table in the database
# username_key is just the username in lowercase so Kaden and kaden count as the same name
# passwords are never saved only a salt and the hash
class AccountRow(Base):
    __tablename__ = 'accounts'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    username: Mapped[str] = mapped_column(String(20))
    username_key: Mapped[str] = mapped_column(String(20), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    salt: Mapped[bytes] = mapped_column(LargeBinary)
    password_hash: Mapped[bytes] = mapped_column(LargeBinary)
    role: Mapped[str] = mapped_column(String(10), default='user')
    created_at: Mapped[str] = mapped_column(String(19))

    def to_account(self):
        return Account(self.id, self.name, self.username, self.email, self.role)


# one row for every game anyone finishes
# mode is regular or sandbox so sandbox games dont mess with the real leaderboards
class RunRow(Base):
    __tablename__ = 'runs'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id'), index=True)
    difficulty: Mapped[str] = mapped_column(String(20), index=True)
    won: Mapped[bool] = mapped_column(Boolean)
    score: Mapped[int] = mapped_column(Integer)
    time_seconds: Mapped[float] = mapped_column(Float)
    lives_lost: Mapped[int] = mapped_column(Integer)
    waves_cleared: Mapped[int] = mapped_column(Integer)
    kills: Mapped[int] = mapped_column(Integer)
    played_at: Mapped[str] = mapped_column(String(19))
    mode: Mapped[str] = mapped_column(String(10), default='regular', server_default='regular')


# one row per logged in session and the key is the hashed token
class TokenRow(Base):
    __tablename__ = 'tokens'
    token_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id'), index=True)
    created_at: Mapped[str] = mapped_column(String(19))


# your saved game for save and continue
# the key is account plus map plus mode so saving again just replaces the old save
class CheckpointRow(Base):
    __tablename__ = 'checkpoints'
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id'), primary_key=True)
    difficulty: Mapped[str] = mapped_column(String(20), primary_key=True)
    mode: Mapped[str] = mapped_column(String(10), primary_key=True)
    state: Mapped[str] = mapped_column(Text)
    saved_at: Mapped[str] = mapped_column(String(19))


class AchievementRow(Base):
    __tablename__ = 'achievements'
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id'), primary_key=True)
    achievement_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    unlocked_at: Mapped[str] = mapped_column(String(19))


# how each leaderboard gets sorted
# its the column we show then the sort order with ties broken left to right then if only wins count
# like the lives board sorts by fewest lives lost and if thats tied the faster time wins
LEADERBOARD_ORDER = {
    'score': ('score', (('score', True),), False),
    'time': ('time_seconds', (('time_seconds', False),), True),
    'lives': ('lives_lost', (('lives_lost', False), ('time_seconds', False)), True),
    'waves': ('waves_cleared', (('waves_cleared', True), ('kills', True), ('time_seconds', False)), False),
}


# this is the server version of the Backend interface Zlata set up
# the local sqlite version and this one follow the same rules so the same tests run against both
class SqlBackend(Backend):
    # sqlite needs a couple extra settings to work with fastapi threads
    # then upgrade_database runs any migrations we havent applied yet so the tables always match the code
    def __init__(self, url=DEFAULT_URL):
        url = normalize_url(url)
        options = {}
        if url.startswith('sqlite'):
            options['connect_args'] = {'check_same_thread': False}
            if url in ('sqlite://', 'sqlite:///:memory:'):
                options['poolclass'] = StaticPool
        self.engine = create_engine(url, **options)
        upgrade_database(self.engine)

    def close(self):
        self.engine.dispose()

    def _session(self):
        return Session(self.engine, expire_on_commit=False)

    def _row(self, db, account_id):
        row = db.get(AccountRow, account_id)
        if row is None:
            raise AccountError('Account not found.')
        return row

    def _get(self, account_id):
        with self._session() as db:
            return self._row(db, account_id).to_account()

    # checks the role that is actually in the database not what the game says
    # so a modded game cant just say its an admin
    def _require_admin(self, db, requester):
        if self._row(db, requester.id).role != 'admin':
            raise AccessDenied('Only admins can do that.')

    # checks everything before we save an account
    # ignore_id is for when youre editing your own account so your own email doesnt count as taken
    def _validate(self, db, name, username, email, password=None, ignore_id=None):
        if not name.strip():
            raise AccountError('Enter your name.')
        if not re.fullmatch(r'[A-Za-z0-9_.]{3,20}', username):
            raise AccountError('Username must be 3-20 letters, numbers, _ or .')
        if not EMAIL_RE.match(email):
            raise AccountError('Enter a valid email address.')
        if password is not None and len(password) < MIN_PASSWORD:
            raise AccountError(f'Password must be at least {MIN_PASSWORD} characters.')
        for label, column, value in (('username', AccountRow.username_key, username.lower()),
                                     ('email', AccountRow.email, email)):
            found = db.scalar(select(AccountRow.id).where(column == value))
            if found is not None and found != ignore_id:
                raise AccountError(f'That {label} is already taken.')

    # hashes the password you typed with your salt and compares it to what we saved
    # compare_digest takes the same time no matter what so nobody can guess it by timing it
    def _check_password(self, row, password):
        return hmac.compare_digest(_hash(password, row.salt), row.password_hash)

    # every account gets its own random salt so two people with the same password still end up with different hashes
    def sign_up(self, name, username, email, password):
        name, username, email = name.strip(), username.strip(), email.strip().lower()
        with self._session() as db:
            self._validate(db, name, username, email, password)
            salt = secrets.token_bytes(16)
            row = AccountRow(name=name, username=username, username_key=username.lower(), email=email, salt=salt,
                             password_hash=_hash(password, salt), role='user', created_at=_now())
            db.add(row)
            db.commit()
            return row.to_account()

    # same error for a wrong email and a wrong password so nobody can use it to check who has an account
    def log_in(self, email, password):
        with self._session() as db:
            row = db.scalar(select(AccountRow).where(AccountRow.email == email.strip().lower()))
            if row is None or not self._check_password(row, password):
                raise AccountError('Incorrect email or password.')
            return row.to_account()

    # you need your current password to change anything
    # if you set a new password you get a new salt too
    def update_account(self, account, current_password, name, username, email, new_password=''):
        with self._session() as db:
            row = self._row(db, account.id)
            if not self._check_password(row, current_password):
                raise AccountError('Current password is incorrect.')
            name, username, email = name.strip(), username.strip(), email.strip().lower()
            self._validate(db, name, username, email, new_password or None, ignore_id=account.id)
            row.name, row.username, row.username_key, row.email = name, username, username.lower(), email
            if new_password:
                row.salt = secrets.token_bytes(16)
                row.password_hash = _hash(new_password, row.salt)
            db.commit()
            return row.to_account()

    # finds the hardest map you ever beat in regular mode
    # sandbox wins dont count or else you could unlock everything without actually trying
    def _highest_won(self, db, account_id):
        won = set(db.scalars(select(RunRow.difficulty).where(RunRow.account_id == account_id, RunRow.won.is_(True),
                                                    RunRow.mode == 'regular')))
        return max((i for i, name in enumerate(DIFFICULTY_NAMES) if name in won), default=-1)

    def _unlocked(self, db, account_id):
        return unlocked_for(self._row(db, account_id).role, self._highest_won(db, account_id))

    def unlocked_difficulties(self, account):
        with self._session() as db:
            return self._unlocked(db, account.id)

    # saves a finished game but only if that map is unlocked for you
    # it checks what was unlocked before and after so we can tell the game what just opened up
    def record_run(self, account, result):
        if result.difficulty not in DIFFICULTY_NAMES:
            raise AccountError('Unknown difficulty.')
        with self._session() as db:
            before = self._unlocked(db, account.id)
            if result.difficulty not in before:
                raise AccessDenied(f'{result.difficulty} is locked for this account.')
            db.add(RunRow(account_id=account.id, difficulty=result.difficulty, won=bool(result.won and not result.sandbox), mode=result.mode,
                          score=int(result.score), time_seconds=float(result.time_seconds),
                          lives_lost=int(result.lives_lost), waves_cleared=int(result.waves_cleared),
                          kills=int(result.kills), played_at=_now()))
            db.commit()
            return tuple(name for name in self._unlocked(db, account.id) if name not in before)

    # adds up your games wins and kills for the profile screen
    # best scores only count regular games
    def profile_stats(self, account):
        with self._session() as db:
            row = self._row(db, account.id)
            played, wins, kills = db.execute(
                select(func.count(RunRow.id), func.coalesce(func.sum(case((RunRow.won.is_(True), 1), else_=0)), 0),
                       func.coalesce(func.sum(RunRow.kills), 0)).where(RunRow.account_id == account.id)).one()
            best = dict(db.execute(
                select(RunRow.difficulty, func.max(RunRow.score))
                .where(RunRow.account_id == account.id, RunRow.mode == 'regular').group_by(RunRow.difficulty)).all())
            return ProfileStats(max(best.values(), default=0), best, played, wins, kills, row.created_at or '')

    # this one is lowkey the trickiest part
    # first we grab every game that fits the filters then row_number picks each players single best game
    # then we sort those best games so everyone only shows up on the board once
    # flawless means you won a regular game without losing a life and that gives you the gold border
    def leaderboard(self, kind, difficulty=None, limit=LEADERBOARD_SIZE, mode='regular'):
        if kind not in LEADERBOARD_KINDS:
            raise ValueError(f'Unknown leaderboard: {kind}')
        if mode not in MODES:
            raise ValueError(f'Unknown mode: {mode}')
        value_name, order, only_wins = LEADERBOARD_ORDER[kind]

        def ordering(table):
            cols = [table.c[name].desc() if desc else table.c[name].asc() for name, desc in order]
            return cols+[table.c.played_at.asc(), table.c.run_id.asc()]

        runs = select(AccountRow.username, RunRow.score, RunRow.time_seconds, RunRow.lives_lost, RunRow.waves_cleared,
                      RunRow.kills, RunRow.difficulty, RunRow.played_at, RunRow.id.label('run_id'),
                      RunRow.account_id, (RunRow.won.is_(True) & (RunRow.lives_lost == 0) &
                                         (RunRow.mode == 'regular')).label('flawless')).where(RunRow.mode == mode).join(
                          AccountRow, AccountRow.id == RunRow.account_id)
        if only_wins:
            runs = runs.where(RunRow.won.is_(True))
        if difficulty is not None:
            runs = runs.where(RunRow.difficulty == difficulty)
        runs = runs.subquery()
        ranked = select(runs, func.row_number().over(partition_by=runs.c.account_id,
                                                     order_by=ordering(runs)).label('pick')).subquery()
        query = (select(ranked.c.username, ranked.c[value_name], ranked.c.difficulty, ranked.c.played_at, ranked.c.flawless)
                 .where(ranked.c.pick == 1).order_by(*ordering(ranked)).limit(limit))
        with self._session() as db:
            rows = db.execute(query).all()
        return [LeaderboardEntry(i+1, *row) for i, row in enumerate(rows)]

    # the admin all accounts screen
    # one query gets every account with their best score and how many games they played with admins listed first
    def list_accounts(self, requester):
        with self._session() as db:
            self._require_admin(db, requester)
            rows = db.execute(
                select(AccountRow, func.coalesce(func.max(case((RunRow.mode == 'regular', RunRow.score))), 0), func.count(RunRow.id))
                .outerjoin(RunRow, RunRow.account_id == AccountRow.id).group_by(AccountRow.id)
                .order_by((AccountRow.role == 'admin').desc(), AccountRow.username_key)).all()
            return [AccountSummary(row.to_account(), unlocked_for(row.role, self._highest_won(db, row.id)), best, played,
                                   row.created_at or '') for row, best, played in rows]

    # admins can promote or demote people
    # you cant demote yourself so theres always at least one admin left
    def set_role(self, requester, account_id, role):
        with self._session() as db:
            self._require_admin(db, requester)
            if role not in ROLES:
                raise AccountError('Unknown role.')
            if account_id == requester.id and role != 'admin':
                raise AccountError('You cannot remove your own admin role.')
            row = self._row(db, account_id)
            row.role = role
            db.commit()
            return row.to_account()

    # checkpoint_json checks the save first so a broken or huge save never makes it into the database
    # merge either adds the save or replaces the one thats already there
    def save_checkpoint(self, account, difficulty, mode, state):
        text = checkpoint_json(difficulty, mode, state)
        with self._session() as db:
            if difficulty not in self._unlocked(db, account.id):
                raise AccessDenied(f'{difficulty} is locked for this account.')
            db.merge(CheckpointRow(account_id=account.id, difficulty=difficulty, mode=mode, state=text, saved_at=_now()))
            db.commit()

    # gives back the saved game as a dict or None if theres no save
    def load_checkpoint(self, account, difficulty, mode):
        with self._session() as db:
            self._row(db, account.id)
            row = db.get(CheckpointRow, (account.id, difficulty, mode))
            return json.loads(row.state) if row else None

    # deletes the save when you finish the map or pick new game
    def clear_checkpoint(self, account, difficulty, mode):
        with self._session() as db:
            db.execute(delete(CheckpointRow).where(CheckpointRow.account_id == account.id,
                                                   CheckpointRow.difficulty == difficulty, CheckpointRow.mode == mode))
            db.commit()

    def achievements(self, account):
        with self._session() as db:
            self._row(db, account.id)
            rows = db.execute(select(AchievementRow.achievement_id, AchievementRow.unlocked_at)
                              .where(AchievementRow.account_id == account.id)).all()
            return dict(rows)

    def unlock_achievements(self, account, ids):
        ids = achievement_ids(ids)
        with self._session() as db:
            self._row(db, account.id)
            have = set(db.scalars(select(AchievementRow.achievement_id).where(AchievementRow.account_id == account.id)))
            new = tuple(i for i in ids if i not in have)
            now = _now()
            db.add_all(AchievementRow(account_id=account.id, achievement_id=i, unlocked_at=now) for i in new)
            db.commit()
            return new

    # only used by the make_admin command to make the very first admin
    def promote_by_email(self, email):
        with self._session() as db:
            row = db.scalar(select(AccountRow).where(AccountRow.email == email.strip().lower()))
            if row is None:
                raise AccountError(f'No account with email {email}.')
            row.role = 'admin'
            db.commit()
            return row.to_account()

    # makes a random token for the game but only the hash of it goes in the database
    def issue_token(self, account):
        token = secrets.token_urlsafe(32)
        with self._session() as db:
            db.add(TokenRow(token_key=_token_key(token), account_id=account.id, created_at=_now()))
            db.commit()
        return token

    # looks up who owns a token
    # if its older than 30 days we delete it and act like it doesnt exist
    def account_for_token(self, token):
        with self._session() as db:
            row = db.get(TokenRow, _token_key(token))
            if row is None:
                return None
            issued = datetime.strptime(row.created_at, TIME_FORMAT).replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc)-issued > TOKEN_LIFETIME:
                db.delete(row)
                db.commit()
                return None
            return self._row(db, row.account_id).to_account()

    # logout just deletes the token so it stops working right away
    def revoke_token(self, token):
        with self._session() as db:
            row = db.get(TokenRow, _token_key(token))
            if row is not None:
                db.delete(row)
                db.commit()

    # only the tests use this to prove we never store plain passwords
    def stored_password_hashes(self):
        with self._session() as db:
            return list(db.scalars(select(AccountRow.password_hash)))
