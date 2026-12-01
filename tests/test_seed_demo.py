import tempfile
import unittest
from pathlib import Path

from karz.local_backend import LocalBackend
from server.sql_backend import SqlBackend
from tools.seed_demo import seed


class SeedDemoTests(unittest.TestCase):
    def test_local(self):
        with tempfile.TemporaryDirectory() as folder:
            backend = LocalBackend(Path(folder)/'accounts.db')
            try:
                made, runs, unlocked = seed(backend, count=110)
                self.assertEqual(made, 110)
                self.assertGreater(runs, made)
                self.assertGreater(unlocked, 0)
                board = backend.leaderboard('score', 'Easy')
                self.assertEqual(len(board), 25)
                self.assertEqual([e.value for e in board], sorted((e.value for e in board), reverse=True))
                self.assertTrue(backend.leaderboard('waves', 'Easy', mode='sandbox'))
                again, _, _ = seed(backend, count=110)
                self.assertEqual(again, 0)
            finally:
                backend.close()

    def test_server(self):
        with tempfile.TemporaryDirectory() as folder:
            backend = SqlBackend(f'sqlite:///{Path(folder)/"server.db"}')
            try:
                made, runs, _ = seed(backend, count=105)
                self.assertEqual(made, 105)
                self.assertEqual(len(backend.leaderboard('score', 'Easy')), 25)
            finally:
                backend.close()
