import os
from dataclasses import asdict
from typing import Optional

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from karz.backend import LEADERBOARD_SIZE, AccessDenied, AccountError, RunResult
from server.sql_backend import DEFAULT_URL, SqlBackend


# these classes are basically the shape of every request the game sends
# fastapi checks them before our code even runs so a too long name or a negative score just gets rejected
class SignUpBody(BaseModel):
    name: str = Field(max_length=100)
    username: str = Field(max_length=40)
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class LogInBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class UpdateBody(BaseModel):
    current_password: str = Field(max_length=200)
    name: str = Field(max_length=100)
    username: str = Field(max_length=40)
    email: str = Field(max_length=254)
    new_password: str = Field('', max_length=200)


class RunBody(BaseModel):
    difficulty: str = Field(max_length=20)
    won: bool
    score: int = Field(ge=0)
    time_seconds: float = Field(ge=0)
    lives_lost: int = Field(ge=0)
    waves_cleared: int = Field(ge=0)
    kills: int = Field(ge=0)
    sandbox: bool = False


# the saved game itself gets checked later by checkpoint_json so here we just make sure its a dict
class CheckpointBody(BaseModel):
    state: dict


class AchievementsBody(BaseModel):
    ids: list[str] = Field(max_length=50)


class RoleBody(BaseModel):
    role: str = Field(max_length=10)


# thrown when theres no token or the token is expired so the game knows to send you back to login
class NotLoggedIn(Exception):
    pass


# every error comes back looking the same so the game can read it the same way every time
# kind tells the game what type of problem it was and detail is the message we actually show the player
def _error(status, kind, detail):
    return JSONResponse(status_code=status, content={'error': kind, 'detail': detail})


# after signup or login we hand back a fresh token plus the account info
# the game keeps that token and sends it with every request after that
def _session(backend, account):
    return {'token': backend.issue_token(account), 'account': asdict(account)}


# this builds the whole server
# tests pass in their own backend and normally it just uses DATABASE_URL so the same code runs on sqlite locally or postgres when hosted
def create_app(backend=None):
    backend = backend or SqlBackend(os.environ.get('DATABASE_URL', DEFAULT_URL))
    app = FastAPI(title='KARZ Tower Defense API')
    app.state.backend = backend

    # these turn our python errors into real http codes
    # 400 means you sent something wrong 403 means youre not allowed and 401 means log in again
    @app.exception_handler(AccountError)
    async def account_error(request: Request, exc: AccountError):
        return _error(400, 'account', str(exc))

    @app.exception_handler(AccessDenied)
    async def access_denied(request: Request, exc: AccessDenied):
        return _error(403, 'access', str(exc))

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc: ValueError):
        return _error(400, 'value', str(exc))

    @app.exception_handler(NotLoggedIn)
    async def not_logged_in(request: Request, exc: NotLoggedIn):
        return _error(401, 'auth', 'Your session expired. Please log in again.')

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, exc: RequestValidationError):
        return _error(422, 'request', 'The game sent a request the server could not understand.')

    # pulls the token out of the Authorization header which looks like Bearer then the token
    def bearer(authorization: Optional[str] = Header(None)):
        if not authorization or not authorization.startswith('Bearer '):
            raise NotLoggedIn()
        return authorization[len('Bearer '):]

    # any route that has this in it needs you logged in
    # it looks the token up in the database and gives back whos making the request
    def current_account(token: str = Depends(bearer)):
        account = backend.account_for_token(token)
        if account is None:
            raise NotLoggedIn()
        return account

    # just a quick check that the server is up
    @app.get('/health')
    def health():
        return {'status': 'ok'}

    # login stuff signup and login both give you a token and logout deletes it on the server so it cant be reused
    @app.post('/auth/signup')
    def sign_up(body: SignUpBody):
        return _session(backend, backend.sign_up(body.name, body.username, body.email, body.password))

    @app.post('/auth/login')
    def log_in(body: LogInBody):
        return _session(backend, backend.log_in(body.email, body.password))

    @app.post('/auth/logout')
    def log_out(token: str = Depends(bearer)):
        backend.revoke_token(token)
        return {'status': 'ok'}

    # everything under me is about whoever is logged in so you can only ever touch your own account
    @app.get('/me')
    def me(account=Depends(current_account)):
        return asdict(account)

    @app.put('/me')
    def update_me(body: UpdateBody, account=Depends(current_account)):
        return asdict(backend.update_account(account, body.current_password, body.name, body.username, body.email,
                                             body.new_password))

    @app.get('/me/unlocked')
    def unlocked(account=Depends(current_account)):
        return {'difficulties': list(backend.unlocked_difficulties(account))}

    # saves a finished game and sends back any maps that just unlocked from it
    @app.post('/me/runs')
    def record_run(body: RunBody, account=Depends(current_account)):
        return {'unlocked': list(backend.record_run(account, RunResult(**body.model_dump())))}

    @app.get('/me/stats')
    def stats(account=Depends(current_account)):
        return asdict(backend.profile_stats(account))

    # the leaderboard is public so no login needed
    # limit is capped at 100 so nobody can ask for the whole table at once
    @app.get('/leaderboard/{kind}')
    def leaderboard(kind: str, difficulty: Optional[str] = None, limit: int = Query(LEADERBOARD_SIZE, ge=1, le=100),
                    mode: str = Query('regular', max_length=10)):
        return [asdict(entry) for entry in backend.leaderboard(kind, difficulty, limit, mode)]

    # checkpoints are the save and continue feature
    # the game saves after every wave you clear and theres one save per map per mode
    @app.get('/me/checkpoints/{difficulty}/{mode}')
    def load_checkpoint(difficulty: str, mode: str, account=Depends(current_account)):
        return {'state': backend.load_checkpoint(account, difficulty, mode)}

    @app.put('/me/checkpoints/{difficulty}/{mode}')
    def save_checkpoint(difficulty: str, mode: str, body: CheckpointBody, account=Depends(current_account)):
        backend.save_checkpoint(account, difficulty, mode, body.state)
        return {'status': 'ok'}

    @app.delete('/me/checkpoints/{difficulty}/{mode}')
    def clear_checkpoint(difficulty: str, mode: str, account=Depends(current_account)):
        backend.clear_checkpoint(account, difficulty, mode)
        return {'status': 'ok'}

    @app.get('/me/achievements')
    def achievements(account=Depends(current_account)):
        return {'achievements': backend.achievements(account)}

    @app.post('/me/achievements')
    def unlock_achievements(body: AchievementsBody, account=Depends(current_account)):
        return {'unlocked': list(backend.unlock_achievements(account, body.ids))}

    # admin routes we dont trust the game here the backend checks your role in the database every single time
    @app.get('/admin/accounts')
    def list_accounts(account=Depends(current_account)):
        return [{**asdict(s), 'unlocked': list(s.unlocked)} for s in backend.list_accounts(account)]

    @app.put('/admin/accounts/{account_id}/role')
    def set_role(account_id: int, body: RoleBody, account=Depends(current_account)):
        return asdict(backend.set_role(account, account_id, body.role))

    return app
