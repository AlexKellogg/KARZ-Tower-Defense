import argparse
import os
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--smoke', action='store_true', help='Open every screen for a few frames without a window')
    parser.add_argument('--server', default=os.environ.get('KARZ_SERVER_URL', ''),
                        help='KARZ server URL, e.g. http://127.0.0.1:8000. Leave empty to save on this computer only.')
    parser.add_argument('--offline', action='store_true', help='Ignore KARZ_SERVER_URL and save on this computer only')
    args = parser.parse_args()
    if args.smoke:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
    import pygame
    from karz.backend import RunResult
    from karz.game_screen import DIFFICULTIES
    from karz.local_backend import LocalBackend
    from karz.screens import (AchievementsScreen, AdminScreen, App, HomeScreen, LeaderboardScreen, MapSelectScreen,
                              ProfileScreen, SettingsScreen, SignUpScreen)
    pygame.init()
    try:
        if args.smoke:
            with tempfile.TemporaryDirectory() as tmp:
                backend = LocalBackend(Path(tmp)/'smoke.db')
                app = App(backend)
                app.run(frames=3)
                app.go(SignUpScreen(app))
                app.run(frames=3)
                app.account = backend.sign_up('Smoke Test', 'smoke', 'smoke@example.com', 'password123')
                backend.record_run(app.account, RunResult('Easy', True, 900, 140.0, 2, 5, 60))
                backend.unlock_achievements(app.account, ['first_win', 'builder'])
                for screen in (HomeScreen, SettingsScreen, ProfileScreen, MapSelectScreen, LeaderboardScreen, AchievementsScreen):
                    app.go(screen(app))
                    app.run(frames=3)
                app.play(DIFFICULTIES[0])
                app.run(frames=30)
                app.play(DIFFICULTIES[0], sandbox=True)
                app.run(frames=30)
                app.account = backend.promote_by_email('smoke@example.com')
                for screen in (HomeScreen, AdminScreen, ProfileScreen, MapSelectScreen):
                    app.go(screen(app))
                    app.run(frames=3)
                for difficulty in DIFFICULTIES[1:]:
                    app.play(difficulty)
                    app.run(frames=3)
                    app.play(difficulty, sandbox=True)
                    app.run(frames=3)
                backend.close()
            print('Smoke test complete: every screen rendered.')
        elif args.server and not args.offline:
            from karz.remote_backend import RemoteBackend
            backend = RemoteBackend(args.server)
            try:
                App(backend).run()
            finally:
                backend.close()
        else:
            App(LocalBackend()).run()
    finally:
        pygame.quit()


if __name__ == '__main__':
    main()
