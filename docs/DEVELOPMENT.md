# Development and verification

Run commands from the repository root. Examples use `python`; on Windows substitute `.\.venv\Scripts\python.exe` if the environment is not activated.

## Setup and tests

```powershell
python -m pip install -r server/requirements.txt
python -m unittest discover -s tests -t . -v
python main.py --smoke
```

The server requirements include the game and test dependencies. Most tests use temporary SQLite databases. PostgreSQL tests require `KARZ_TEST_POSTGRES_URL`; use a disposable test database because the suite resets it. GitHub Actions supplies PostgreSQL and runs these checks on pushes to main and pull requests.

For a focused test: `python -m unittest tests.test_balance_pass`.

## Utilities

| Command | Purpose |
| --- | --- |
| `python -m tools.balance_report` | Actual wave rosters and maximum income |
| `python -m tools.preview --smoke` | Legacy Easy-map preview smoke check |
| `python -m tools.make_admin EMAIL` | Promote an existing local account |
| `python -m server.make_admin EMAIL` | Promote an existing server account |
| `python -m tools.seed_demo` | Add 120 sample players with scores and achievements to this computer |
| `python -m tools.seed_demo --server` | Add the same sample data to the server database (`DATABASE_URL`) |

Use module commands (`-m tools...`) rather than running utility files directly. The normal game remains `python main.py`; shared hosting remains `uvicorn server.app:create_app --factory`.

Regular accounts remain in `~/.karz_td/`; the server database location is unchanged. Private playtest scripts and data are ignored and are not distributed with the game.

## Code boundaries

- `karz/` contains the existing game modules. Import shared code as `from karz.tower import Tower`, for example.
- `server/` uses the same account contracts but owns online persistence and migrations.
- `tests/` is a Python package; shared fixtures use `from tests...` imports.
- `tools/` contains development-only entry points. Map exporters are documented in [MAPS.md](MAPS.md).

This organization changes module locations, not balance settings or save formats. Keep local databases, generated screenshots, and test logs out of the game's public assets.
