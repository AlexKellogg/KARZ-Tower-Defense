# KARZ Tower Defense

A Python/Pygame tower defense game with four desert-to-volcanic maps, three upgradeable towers, car enemies, monster-truck bosses, accounts, achievements, and leaderboards.

![Desert Highway](maps/desert_highway.png)

## Play on Windows

Install Python 3.12. Open PowerShell in the repository folder and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --offline
```

After setup, double-click **Launch KARZ.cmd** to open the regular offline game. Create an account on the login screen. New accounts are regular players: beat each map to unlock the next. The launcher does not grant admin access.

On macOS/Linux, use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, then `.venv/bin/python main.py --offline`.

For shared accounts and leaderboards, see [server setup](docs/SERVER.md). **Play KARZ Online.cmd** starts a local server and connects the game to it.

## Maps and towers

| Difficulty | Map | Final wave |
| --- | --- | ---: |
| Easy | Desert Highway | 5 |
| Medium | Canyon Crossing | 7 |
| Hard | Razorback Pass | 10 |
| Impossible / Extreme | Caldera's Edge | 10 |

Place **Cannon**, **Cryo**, and **Mortar** freely inside buildable zones. Cannon specializes in single-target damage, Cryo slows cars, and Mortar deals splash damage over sight blockers. Tunnels protect enemies from all towers. Upgrades unlock after clearing waves 2 and 4.

Normal games award money for kills and cleared waves. Selling returns 100% before wave 1, then 75% on Easy/Medium or 50% on Hard/Impossible. A boss escaping ends a normal game immediately. Sandbox has free towers and no defeat from escapes.

## Controls

| Input | Action |
| --- | --- |
| 1 / 2 / 3 | Select Cannon / Cryo / Mortar |
| Left click | Place or select a tower |
| Enter | Start the first wave |
| Q | Upgrade selected tower |
| E / R | Previous / next targeting priority |
| Z | Sell selected tower |
| Right click | Cancel placement / deselect |
| B | Toggle exact build-zone overlay |
| Space or P | Pause / resume |
| F | Cycle 1x / 2x / 3x speed |
| N | Skip the break in Sandbox |
| Esc | Return to the menu |

Target priorities are First, Last, Near, Far, Random, Strongest, and Weakest. No-lives-lost normal wins earn the **Untouchable** achievement, a gold victory screen, and a gold border when that flawless run appears on a leaderboard.

Progress saves after cleared waves. Continuing a checkpoint resumes at the next wave; leaving mid-wave replays that wave. Offline accounts live in `~/.karz_td/accounts.db`, outside the repository. Local accounts and server accounts are separate.

## Profile

Click the person icon in the top-right of the home screen to open your **Profile**. It shows your name, username,
email, role (Player or Admin) and join date, plus your best score, games played, wins and total kills, your best
score on each map (regular games only), and every achievement with the date you unlocked it.
**Edit account** opens the account settings. With the server, the stats come from `GET /me/stats`.

## Repository layout

```text
main.py          Normal game entry point
karz/            Game logic, UI, sprites, and shared account interfaces
maps/            Artwork, Tiled layouts, and approved geometry overrides
server/          Optional FastAPI server and database migrations
tests/           Game, account, server, and migration tests
tools/           Balance report, exporters, admin utility, legacy preview
docs/            Balance, development, map, and server guides
.github/         Automated test workflow
```

- [Development and tests](docs/DEVELOPMENT.md)
- [Maps and editing](docs/MAPS.md)
- [Balance and gameplay reference](docs/BALANCE.md)
- [Server and shared accounts](docs/SERVER.md)


## Team

- **Reagan Moore** — Team lead; map layout and design.
- **Zlata** — Frontend.
- **Alex** — Backend.
- **Kaden** — Contributed to game logic.
