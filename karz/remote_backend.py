import json
from dataclasses import asdict
from pathlib import Path

import httpx

from karz.backend import (LEADERBOARD_SIZE, AccessDenied, Account, AccountError, AccountSummary, Backend,
                          LeaderboardEntry, ProfileStats, RunResult, ScoreQueued)

# the messages the player sees when the server is down or their login ran out
# anything that couldnt upload gets saved in pending_runs json in your home folder
OFFLINE = "Can't reach the KARZ server. Check your connection and try again."
QUEUED = 'Server unreachable. Your score is saved on this computer and will upload when you are back online.'
EXPIRED = 'Your login expired. Your score is saved on this computer and will upload next time you log in.'
DEFAULT_PENDING = Path.home()/'.karz_td'/'pending_runs.json'


# the server couldnt be reached at all
class Offline(AccountError):
    pass


# the server said your token is missing or expired
class NotLoggedIn(AccountError):
    pass


# this is what the game uses when you play online
# it follows the exact same Backend interface as the offline version so the screens literally dont know the difference
# every method just turns into an http request to the server
class RemoteBackend(Backend):
    def __init__(self, base_url, client=None, timeout=8.0, pending_path=DEFAULT_PENDING):
        self.base_url = base_url.rstrip('/')
        self.client = client or httpx.Client(base_url=self.base_url, timeout=timeout)
        self.tokens = {}
        self.pending_path = Path(pending_path)

    # when the game closes we log everyone out so the tokens stop working
    def close(self):
        for token in list(self.tokens.values()):
            try:
                self.client.post('/auth/logout', headers={'Authorization': f'Bearer {token}'})
            except httpx.HTTPError:
                pass
        self.tokens.clear()
        self.client.close()

    # every request goes through here
    # if theres an account we attach its token then we turn whatever the server sends back into the right python error
    # 403 is AccessDenied 401 means log in again and if the request never makes it we throw Offline
    def _call(self, method, path, account=None, **kwargs):
        headers = {}
        if account is not None:
            token = self.tokens.get(account.id)
            if token is None:
                raise NotLoggedIn('Please log in again.')
            headers['Authorization'] = f'Bearer {token}'
        try:
            response = self.client.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError:
            raise Offline(OFFLINE) from None
        if response.status_code < 400:
            return response.json()
        try:
            body = response.json()
        except ValueError:
            body = {}
        detail = body.get('detail') if isinstance(body, dict) else None
        if not isinstance(detail, str):
            detail = f'Server error ({response.status_code}). Try again later.'
        kind = body.get('error') if isinstance(body, dict) else None
        if response.status_code == 403:
            raise AccessDenied(detail)
        if response.status_code == 401 and account is not None:
            self.tokens.pop(account.id, None)
            raise NotLoggedIn(detail)
        if kind == 'value':
            raise ValueError(detail)
        raise AccountError(detail)

    # right after you log in we save your token and upload anything that was waiting
    def _start_session(self, data):
        account = Account(**data['account'])
        self.tokens[account.id] = data['token']
        self._flush(account)
        return account

    # reads the waiting list from the file
    # if the file is missing or broken we just treat it like nothing is waiting
    def _load_pending(self):
        try:
            entries = json.loads(self.pending_path.read_text())
        except (OSError, ValueError):
            return []
        return entries if isinstance(entries, list) else []

    # writes to a temp file first then swaps it in
    # that way if the game crashes halfway through writing the list doesnt get corrupted
    def _save_pending(self, entries):
        self.pending_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.pending_path.with_suffix('.tmp')
        tmp.write_text(json.dumps(entries, indent=1))
        tmp.replace(self.pending_path)

    # the waiting list can have stuff from different accounts or servers so this checks if an entry is yours
    def _mine(self, entry, account):
        return entry.get('server') == self.base_url and entry.get('account_id') == account.id

    def pending_runs(self, account):
        return [RunResult(**e['result']) for e in self._load_pending()
                if self._mine(e, account) and e.get('kind', 'run') == 'run']

    def pending_checkpoints(self, account):
        return [e for e in self._load_pending() if self._mine(e, account) and e.get('kind') in ('checkpoint', 'clear')]

    # adds something to the end of the waiting list
    def _queue(self, account, entry):
        self._save_pending(self._load_pending()+[{'server': self.base_url, 'account_id': account.id, **entry}])

    # uploads one thing from the waiting list
    # it can be a finished game achievements a checkpoint or deleting a checkpoint
    def _send(self, account, entry):
        kind = entry.get('kind', 'run')
        if kind == 'run':
            return self._call('POST', '/me/runs', account, json=entry['result'])['unlocked']
        if kind == 'achievements':
            self._call('POST', '/me/achievements', account, json={'ids': entry['ids']})
            return []
        path = f"/me/checkpoints/{entry['difficulty']}/{entry['mode']}"
        if kind == 'checkpoint':
            self._call('PUT', path, account, json={'state': entry['state']})
        else:
            self._call('DELETE', path, account)
        return []

    # uploads everything that was waiting oldest first so it happens in the same order you played
    # if the server goes down again halfway we stop and keep the rest for next time
    # if the server says no to something like a locked map we drop it so it doesnt get stuck forever
    def _flush(self, account):
        entries = self._load_pending()
        if not any(self._mine(e, account) for e in entries):
            return ()
        unlocked, keep = [], []
        for i, entry in enumerate(entries):
            if not self._mine(entry, account):
                keep.append(entry)
                continue
            try:
                unlocked += self._send(account, entry)
            except (Offline, NotLoggedIn):
                keep.extend(entries[i:])
                break
            except (AccountError, AccessDenied, ValueError):
                continue
        self._save_pending(keep)
        return tuple(unlocked)

    def sign_up(self, name, username, email, password):
        return self._start_session(self._call('POST', '/auth/signup', json={
            'name': name, 'username': username, 'email': email, 'password': password}))

    def log_in(self, email, password):
        return self._start_session(self._call('POST', '/auth/login', json={'email': email, 'password': password}))

    def log_out(self, account):
        token = self.tokens.pop(account.id, None)
        if token is None:
            return
        try:
            self.client.post('/auth/logout', headers={'Authorization': f'Bearer {token}'})
        except httpx.HTTPError:
            pass

    def update_account(self, account, current_password, name, username, email, new_password=''):
        return Account(**self._call('PUT', '/me', account, json={
            'current_password': current_password, 'name': name, 'username': username, 'email': email,
            'new_password': new_password}))

    def unlocked_difficulties(self, account):
        self._flush(account)
        return tuple(self._call('GET', '/me/unlocked', account)['difficulties'])

    # uploads anything waiting first then the new game
    # if the server is down your score goes on the waiting list and ScoreQueued tells the game to show the saved for later message
    def record_run(self, account, result):
        earlier = self._flush(account)
        try:
            return earlier+tuple(self._call('POST', '/me/runs', account, json=asdict(result))['unlocked'])
        except (Offline, NotLoggedIn) as e:
            self._save_pending(self._load_pending()+[
                {'server': self.base_url, 'account_id': account.id, 'result': asdict(result)}])
            raise ScoreQueued(QUEUED if isinstance(e, Offline) else EXPIRED) from None

    def profile_stats(self, account):
        self._flush(account)
        return ProfileStats(**self._call('GET', '/me/stats', account))

    # the leaderboard is public so this one doesnt send a token
    def leaderboard(self, kind, difficulty=None, limit=LEADERBOARD_SIZE, mode='regular'):
        params = {'limit': limit, 'mode': mode}
        if difficulty is not None:
            params['difficulty'] = difficulty
        return [LeaderboardEntry(**row) for row in self._call('GET', f'/leaderboard/{kind}', params=params)]

    def list_accounts(self, requester):
        return [AccountSummary(Account(**row['account']), tuple(row['unlocked']), row['best_score'],
                               row['games_played'], row['joined'])
                for row in self._call('GET', '/admin/accounts', requester)]

    def set_role(self, requester, account_id, role):
        return Account(**self._call('PUT', f'/admin/accounts/{account_id}/role', requester, json={'role': role}))

    # used for saves and clears
    # if older stuff is already waiting the new one has to go behind it so things never upload out of order
    def _send_or_queue(self, account, entry):
        if any(self._mine(e, account) for e in self._load_pending()):
            self._queue(account, entry)
            self._flush(account)
            return
        try:
            self._send(account, entry)
        except (Offline, NotLoggedIn):
            self._queue(account, entry)

    def save_checkpoint(self, account, difficulty, mode, state):
        self._send_or_queue(account, {'kind': 'checkpoint', 'difficulty': difficulty, 'mode': mode, 'state': state})

    def load_checkpoint(self, account, difficulty, mode):
        self._flush(account)
        return self._call('GET', f'/me/checkpoints/{difficulty}/{mode}', account)['state']

    def clear_checkpoint(self, account, difficulty, mode):
        self._send_or_queue(account, {'kind': 'clear', 'difficulty': difficulty, 'mode': mode})

    def achievements(self, account):
        self._flush(account)
        return self._call('GET', '/me/achievements', account)['achievements']

    # same idea as saves if the server is down they get queued and uploaded later
    def unlock_achievements(self, account, ids):
        entry = {'kind': 'achievements', 'ids': list(ids)}
        if any(self._mine(e, account) for e in self._load_pending()):
            self._queue(account, entry)
            self._flush(account)
            return tuple(ids)
        try:
            return tuple(self._call('POST', '/me/achievements', account, json={'ids': list(ids)})['unlocked'])
        except (Offline, NotLoggedIn):
            self._queue(account, entry)
            return tuple(ids)
