import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame
from karz.backend import checkpoint_json, AccountError
from karz.enemy import PlaceholderEnemy
from karz.tower import Tower, TARGET_PRIORITIES, TOWER_TYPES
from karz.game_screen import GameScreen, DIFFICULTIES


def enemy(length, progress, speed=90):
    e = PlaceholderEnemy([(0,0),(length,0)], hp=100, speed=speed)
    e.progress = progress
    return e


class TargetingTests(unittest.TestCase):
    def test_priorities_compare_route_distance_and_tower_distance(self):
        # Different lane lengths and speeds must not turn First into fastest.
        a,b,c = enemy(200,90,1),enemy(400,100,500),enemy(150,10)
        expected = {'first':a, 'last':b, 'near':c, 'far':b}
        for kind in TOWER_TYPES:
            t = Tower(0,0,tower_type=kind)
            for mode,wanted in expected.items():
                t.priority = mode
                self.assertIs(t.pick_target([a,b,c]),wanted)

    def test_every_mode_excludes_dead_out_of_range_and_blocked(self):
        valid,blocked,dead,distant = enemy(200,20),enemy(200,30),enemy(200,40),enemy(500,300)
        dead.hp = 0
        for mode in TARGET_PRIORITIES:
            t = Tower(0,0,priority=mode)
            self.assertIs(t.pick_target([dead,blocked,distant,valid],lambda e:e is not blocked),valid)
            self.assertIsNone(t.pick_target([dead,blocked,distant],lambda e:e is not blocked))

    def test_random_rolls_per_shot_and_keeps_aim_between_shots(self):
        a,b = enemy(200,20),enemy(200,30)
        t = Tower(0,0,priority='random')
        with patch('karz.tower.random.choice',side_effect=[a,b]) as choose:
            self.assertIs(t.update(.01,[a,b]),a)
            self.assertIsNone(t.update(.1,[a,b]))
            self.assertIs(t.target,a)
            self.assertIs(t.update(1,[a,b]),b)
            self.assertEqual(choose.call_count,2)

    def test_ui_and_save_roundtrip_with_legacy_default(self):
        pygame.init()
        pygame.display.set_mode((960,780))
        try:
            g = GameScreen(DIFFICULTIES[2],on_exit=lambda:None)
            g.towers = [Tower(72,72),Tower(120,72,tower_type='cryo')]
            g.selected = g.towers[0]
            for mode,rect in g.priority_buttons.items():
                g.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=rect.center))
                self.assertEqual(g.selected.priority,mode)
                self.assertEqual(g.towers[1].priority,'first')
            saved=[]
            g.on_checkpoint=saved.append
            g.session.wave=g.session.waves_cleared=1
            g.checkpoint()
            checkpoint_json('Hard','regular',saved[0])
            g.restart(saved[0])
            self.assertEqual(g.towers[0].priority,'weakest')
            self.assertEqual(GameScreen.rebuild_tower({'x':72,'y':72,'level':0}).priority,'first')
            saved[0]['towers'][0]['priority']='invalid'
            with self.assertRaises(AccountError):checkpoint_json('Hard','regular',saved[0])
        finally:
            pygame.quit()


if __name__ == '__main__':unittest.main()
