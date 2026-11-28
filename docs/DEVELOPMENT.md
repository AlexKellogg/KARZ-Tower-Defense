# Development and verification

Run commands from the repository root. Examples use `python`; on Windows substitute `.\.venv\Scripts\python.exe` if the environment is not activated.

## Setup and tests

```powershell
python -m pip install -r server/requirements.txt
python -m unittest discover -s tests -t . -v
python main.py --smoke
python -m tools.polish_playtest --smoke
```

The server requirements include the game and test dependencies. Most tests use temporary SQLite databases. PostgreSQL tests require `KARZ_TEST_POSTGRES_URL`; use a disposable test database because the suite resets it. GitHub Actions supplies PostgreSQL and runs these checks on pushes to main and pull requests.

For a focused test: `python -m unittest tests.test_balance_pass`.

## Utilities

| Command | Purpose |
| --- | --- |
| `python -m tools.polish_playtest` | Isolated, all-maps-unlocked test game |
| `python -m tools.balance_report` | Actual wave rosters and maximum income |
| `python -m tools.preview --smoke` | Legacy Easy-map preview smoke check |
| `python -m tools.make_admin EMAIL` | Promote an existing local account |
| `python -m server.make_admin EMAIL` | Promote an existing server account |

Use module commands (`-m tools...`) rather than running utility files directly. The normal game remains `python main.py`; shared hosting remains `uvicorn server.app:create_app --factory`.

The playtest stores its separate accounts and logs in `.playtest-data/` at the repository root. Moving tools into their own folder does not move or reset existing test saves. Regular accounts remain in `~/.karz_td/`; the server database location is unchanged.

## Code boundaries

- `karz/` contains the existing game modules. Import shared code as `from karz.tower import Tower`, for example.
- `server/` uses the same account contracts but owns online persistence and migrations.
- `tests/` is a Python package; shared fixtures use `from tests...` imports.
- `tools/` contains development-only entry points. Map exporters are documented in [MAPS.md](MAPS.md).

This organization changes module locations, not balance settings or save formats. Keep local databases, generated screenshots, and test logs out of the game's public assets.
