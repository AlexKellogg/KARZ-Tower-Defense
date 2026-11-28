# Server and shared accounts

Run all commands from the repository root. Local offline play does not require this server.

## Online accounts (FastAPI server)

**Quickest way on Windows:** double-click **Play KARZ Online.cmd**. The first time, it creates `.venv` and installs everything. After that it opens the server window and the game together, already connected. Close the server window to stop the server.

If Windows Smart App Control is on, it blocks SQLAlchemy's compiled files and the server would crash with *An Application Control policy has blocked this file*. The launcher detects this and installs SQLAlchemy's plain-Python version automatically. To fix it by hand, run `.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps <the sqlalchemy-2.1.6-py3-none-any.whl link from the launcher>`.

**Saving progress:** the game saves a checkpoint (wave, lives, money, kills, time and every tower) after each cleared wave, and again if you leave between waves. Next time you press Play or Sandbox on that level, it asks whether to continue from the next wave or start a new game. Leaving in the middle of a wave means you replay that wave. Winning or losing removes the checkpoint. Regular and sandbox games are saved separately.

**Sandbox leaderboards:** sandbox games are saved when you leave after clearing at least one wave. They have their own boards (Most waves, Top score) under the Sandbox switch on the leaderboard screen, and never unlock levels or count toward an account's best score.

**Scores while offline:** if the server goes down mid-game, the finished score (and any checkpoint) is saved on your computer (`~/.karz_td/pending_runs.json`) and uploaded automatically the next time you log in, open the level select, or finish another game. Scores the server refuses (for example a level that is locked for that account) are dropped instead of retried forever.

By default the game saves accounts and scores to a SQLite file on your own computer (`karz/local_backend.py`). To share accounts and leaderboards between players and devices, run the server in `server/` and point the game at it. Both use the same `Backend` interface in `karz/backend.py`, so the screens work the same either way.

Install the server requirements (this also installs the game requirements):

```powershell
.\.venv\Scripts\python.exe -m pip install -r server\requirements.txt
```

Start the server locally (it creates `karz_server.db` in the repository folder):

```powershell
.\.venv\Scripts\python.exe -m uvicorn server.app:create_app --factory --port 8000
```

Then, in a second window, start the game against it:

```powershell
.\.venv\Scripts\python.exe main.py --server http://127.0.0.1:8000
```

You can set the `KARZ_SERVER_URL` environment variable instead of passing `--server`. With neither set, or with `--offline`, the game saves locally like before. If the server can't be reached, the game shows a message instead of crashing.

Interactive API docs are at http://127.0.0.1:8000/docs while the server is running.

To make an account an admin on the server database:

```powershell
.\.venv\Scripts\python.exe -m server.make_admin you@example.com
```

### Hosting

Set `DATABASE_URL` to the hosted PostgreSQL connection string (Render and Railway both provide one; `postgres://` URLs are converted automatically). Use this start command:

```
uvicorn server.app:create_app --factory --host 0.0.0.0 --port $PORT
```

Players then launch with `--server https://your-app-url`.

### Database changes (migrations)

The server builds and updates its database with [Alembic](https://alembic.sqlalchemy.org/) migrations in `server/migrations/versions/`. Every time the server starts, it applies any migrations the database doesn't have yet, so existing accounts and scores are kept. Databases created before migrations existed are recognized and upgraded automatically.

To change the database: edit the models in `server/sql_backend.py`, then generate a migration and commit it with your change:

```powershell
.\.venv\Scripts\python.exe -c "from alembic import command; from server.migrate import alembic_config; command.revision(alembic_config(), message='describe the change', autogenerate=True)"
```

Read the generated file before committing. `tests/test_migrations.py` fails if the models and the migrations ever disagree.

### API

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | none | Server is up |
| POST | `/auth/signup` | none | Create account, returns token |
| POST | `/auth/login` | none | Log in, returns token |
| POST | `/auth/logout` | token | Revoke the token |
| GET / PUT | `/me` | token | Read or update your account |
| GET | `/me/unlocked` | token | Difficulties you can play |
| POST | `/me/runs` | token | Save a finished game, returns new unlocks |
| GET | `/leaderboard/{score,time,lives,waves}` | none | Top players, optional `?difficulty=` and `?mode=regular\|sandbox` |
| GET | `/admin/accounts` | admin token | All accounts |
| PUT | `/admin/accounts/{id}/role` | admin token | Change a role |
| GET / PUT / DELETE | `/me/checkpoints/{difficulty}/{regular\|sandbox}` | token | Read, save or remove the game saved after the last cleared wave |

Passwords are hashed with PBKDF2 and a per-account salt. Tokens are random, stored only as SHA-256 hashes, and expire after 30 days. Roles are always checked against the database, never trusted from the client.

