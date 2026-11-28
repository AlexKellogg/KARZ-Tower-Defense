import os
import unittest
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import pygame
from karz.enemy import PlaceholderEnemy, encounter_type, REWARDS
from karz.game_session import GameSession,wave_size,spawn_lane_for
from karz.game_screen import GameScreen,DIFFICULTIES
from karz.tower import Tower
from tools.balance_report import wave_budget
from karz.map_runtime import GameMap


class BalanceTests(unittest.TestCase):
    def test_polygon_placement_checks_full_footprint_and_concave_cutout(self):
        polygon=[(100,100),(220,100),(220,160),(160,160),(160,220),(100,220)]
        m=GameMap(20,12,48,[0]*240,[(0,0),(100,0)],None,build_polygons=[polygon])
        self.assertTrue(m.can_place(130,130))
        self.assertTrue(m.can_place(200,130))
        self.assertFalse(m.can_place(200,200))
        self.assertFalse(m.can_place(155,155))
        self.assertFalse(m.can_place(110,130))
        self.assertFalse(m.can_place(130,130,towers=[(140,130,16)]))
        self.assertEqual(m.build_outlines(),[polygon])

    def test_final_boss_hp_in_actual_game_spawns(self):
        pygame.init();pygame.display.set_mode((960,780))
        try:
            for difficulty,expected in [(DIFFICULTIES[2],[576]),(DIFFICULTIES[3],[250,250])]:
                g=GameScreen(difficulty,on_exit=lambda:None)
                g.session.wave=g.spawn_wave=10
                g.spawn_lane=24;g.session.to_spawn=2;g.session.spawn_timer=0
                g.step(.01);g.step(.5)
                bosses=[e for e in g.enemies if e.is_boss]
                self.assertEqual([e.max_hp for e in bosses],expected)
                if len(bosses)==2:
                    self.assertEqual([e.waypoints for e in bosses],g.map.routes)
        finally:pygame.quit()

    def test_impossible_has_gentle_opening_and_accelerating_late_growth(self):
        s=GameSession('Impossible');hard=GameSession('Hard')
        values=[s.enemy_stats(w) for w in range(1,11)]
        self.assertEqual(values[0],(24,72))
        self.assertEqual(values[-1],(112,98))
        for wave in (1,2,3,4):
            self.assertLess(s.enemy_stats(wave)[0],hard.enemy_stats(wave)[0])
            self.assertLess(s.enemy_stats(wave)[1],hard.enemy_stats(wave)[1])
        for a,b in zip(values,values[1:]):
            self.assertGreater(b[0],a[0]);self.assertGreater(b[1],a[1])
        self.assertGreater(values[9][0]-values[8][0],values[1][0]-values[0][0])
        for wave in (5,7,10):
            self.assertEqual(s.enemy_stats(wave,boss=True),hard.enemy_stats(wave,boss=True))

    def test_setup_refund_and_fixed_boss_stats(self):
        for name,rate in [('Easy',.75),('Medium',.75),('Hard',.5),('Impossible',.5)]:
            s=GameSession(name,manual_start=True);t=Tower(0,0)
            self.assertEqual(s.tower_refund(t),50)
            s.start_first_wave();s.update(.01,0)
            self.assertEqual(s.tower_refund(t),int(50*rate))
            s.wave=s.waves_cleared=2
            self.assertEqual(s.tower_refund(t),int(50*rate))
        for hp in (40,64,100):
            a=PlaceholderEnemy([(0,0),(100,0)],hp=hp,speed=88,car_type='hauler')
            b=PlaceholderEnemy([(0,0),(100,0)],hp=hp,speed=88,car_type='overdrive')
            self.assertEqual((a.hp,b.hp),(450,275))
            self.assertEqual(b.speed,2*a.speed)
        self.assertEqual([spawn_lane_for(i,2) for i in range(8)],[0,0,1,1,0,0,1,1])
        self.assertEqual([spawn_lane_for(i,2,boss=True) for i in (24,25)],[0,1])

    def test_real_spawn_spacing_supports_two_then_three_mortar_hits(self):
        for difficulty in ('Easy','Medium','Hard','Impossible'):
            s=GameSession(difficulty);s.break_timer=0
            lanes=[[],[]] if difficulty=='Impossible' else [[]]
            spawned=0
            for _ in range(800):
                for hp,speed in s.update(.01,sum(len(l) for l in lanes)):
                    lanes[spawn_lane_for(spawned,len(lanes))].append(PlaceholderEnemy([(0,0),(10000,0)],hp=1000,speed=speed))
                    spawned+=1
                for lane in lanes:
                    for e in lane:e.update(.01)
                if min(map(len,lanes))>=3:break
            for lane in lanes:
                first,second,third=lane[:3]
                self.assertAlmostEqual(first.progress-second.progress,40,delta=1)
                t=Tower(first.pos[0],20,tower_type='mortar')
                t.update(.01,lane)
                self.assertEqual(t.last_hits,[first,second])
                t.upgrade();self.assertEqual(t.stats.splash_radius,48)
                t.upgrade();t.cooldown=0;t.update(.01,lane)
                self.assertEqual(t.last_hits,[first,second] if len(lanes)==2 else [first,second,third])

    def test_only_mortar_fires_over_blockers_but_not_into_tunnels(self):
        pygame.init();pygame.display.set_mode((960,780))
        try:
            for kind in ('cannon','cryo','mortar'):
                g=GameScreen(DIFFICULTIES[2],on_exit=lambda:None)
                roles=[0]*240;roles[1]=3;roles[22]=4
                g.map=GameMap(20,12,48,roles,[(0,0),(200,0)],None)
                exposed=PlaceholderEnemy([(120,24),(200,24)],hp=30,speed=0)
                splash=PlaceholderEnemy([(130,24),(200,24)],hp=30,speed=0)
                hidden=PlaceholderEnemy([(120,60),(200,60)],hp=30,speed=0)
                distant=PlaceholderEnemy([(300,24),(400,24)],hp=30,speed=0)
                g.enemies=[exposed,splash,hidden,distant]
                g.towers=[Tower(24,24,tower_type=kind)]
                g.session.wave=1;g.session.to_spawn=1;g.session.spawn_timer=100
                g.step(.01)
                self.assertEqual(exposed.hp,16 if kind=='mortar' else 30)
                self.assertEqual(splash.hp,16 if kind=='mortar' else 30)
                self.assertEqual(hidden.hp,30)
                self.assertEqual(distant.hp,30)
        finally:pygame.quit()

    def test_boss_leak_is_immediate_loss_except_sandbox(self):
        for difficulty in ('Easy','Medium','Hard','Impossible'):
            s=GameSession(difficulty);s.enemy_leaked(boss=True)
            self.assertEqual((s.lives,s.status,s.leaked),(0,'lost',1))
        s=GameSession('Hard',sandbox=True);s.enemy_leaked(boss=True)
        self.assertEqual((s.lives,s.status,s.leaked),(20,'playing',1))

    def test_roster_counts_boss_schedule_and_payout(self):
        for difficulty,final in [('Easy',5),('Medium',7),('Hard',10),('Impossible',10)]:
            for wave in range(1,final+1):
                roster,rewards,bonus=wave_budget(difficulty,wave)
                self.assertEqual(sum(roster.values()),wave_size(wave))
                bosses=sum(roster.get(k,0) for k in ('hauler','overdrive','siege'))
                self.assertEqual(bosses,2 if wave==10 and difficulty=='Impossible' else int(wave in (5,7,10)))
                s=GameSession(difficulty)
                for i in range(wave_size(wave)):
                    e=PlaceholderEnemy([(0,0),(100,0)],car_type=encounter_type(wave,i,wave_size(wave),difficulty))
                    s.enemy_killed(e.reward)
                self.assertEqual(s.economy.money,GameSession(difficulty).economy.money+rewards)
                self.assertEqual(bonus,20+5*(wave-1))

    def test_boss_slow_resistance_and_overdrive_time_steps(self):
        route=[(0,0),(10000,0)]
        a=PlaceholderEnemy(route,car_type='hauler');a.apply_slow(.5,2)
        self.assertAlmostEqual(a.slow_factor,.8);self.assertEqual(a.slow_remaining,1)
        a=PlaceholderEnemy(route,car_type='overdrive');b=PlaceholderEnemy(route,car_type='overdrive')
        a.apply_slow(.5,2);b.apply_slow(.5,2)
        a.update(16)
        for _ in range(1600):b.update(.01)
        self.assertAlmostEqual(a.progress,b.progress,places=5)

    def test_upgrade_gates_and_sell_by_investment(self):
        for difficulty,rate in [('Easy',.75),('Medium',.75),('Hard',.5),('Impossible',.5)]:
            s=GameSession(difficulty);t=Tower(0,0)
            self.assertFalse(s.can_upgrade(t))
            s.waves_cleared=2;self.assertTrue(s.can_upgrade(t));t.upgrade()
            self.assertFalse(s.can_upgrade(t))
            s.waves_cleared=4;self.assertTrue(s.can_upgrade(t));t.upgrade()
            self.assertEqual(s.economy.tower_refund(t),int(225*rate))
        self.assertTrue(GameSession('Hard',sandbox=True).can_upgrade(Tower(0,0)))

    def test_placement_union_allows_joins_but_not_outside_or_overlap(self):
        m=GameMap(20,12,48,[0]*240,[(0,0),(100,0)],None,build_rects=[[100,100,150,200],[150,100,200,200]])
        self.assertTrue(m.can_place(150,150))
        self.assertTrue(m.can_place(116,150))
        self.assertFalse(m.can_place(115,150))
        self.assertFalse(m.can_place(150,150,towers=[(151,150,16)]))

    def test_game_hotkeys_and_boss_escape(self):
        pygame.init();pygame.display.set_mode((960,780))
        try:
            g=GameScreen(DIFFICULTIES[2],on_exit=lambda:None)
            t=Tower(72,72);other=Tower(120,72);g.towers=[t,other];g.selected=t
            key=lambda k:g.handle(pygame.event.Event(pygame.KEYDOWN,key=k))
            cash=g.session.economy.money;key(pygame.K_q)
            self.assertEqual((t.level,g.session.economy.money),(0,cash))
            g.session.waves_cleared=2;key(pygame.K_q)
            self.assertEqual(t.level,1)
            key(pygame.K_e);self.assertEqual(t.priority,'weakest')
            key(pygame.K_r);self.assertEqual(t.priority,'first')
            g.session.wave=2
            key(pygame.K_z);self.assertEqual(g.towers,[other])
            self.assertEqual(g.session.economy.money,cash-65+57)
            key(pygame.K_z);self.assertEqual(g.towers,[other])
            boss=PlaceholderEnemy([(0,0),(1,0)],car_type='hauler');g.enemies=[boss]
            g.session.wave=5;g.session.to_spawn=1;g.session.spawn_timer=100
            g.step(1)
            self.assertTrue(g.session.finished);self.assertFalse(g.result.won)
        finally:pygame.quit()


if __name__=='__main__':unittest.main()
