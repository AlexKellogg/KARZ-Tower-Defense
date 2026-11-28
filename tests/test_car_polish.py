import unittest
from karz.enemy import PlaceholderEnemy, car_type_for
from karz.game_session import GameSession, wave_clear_bonus
from karz.tower import Tower, TOWER_TYPES


class CarPolishTests(unittest.TestCase):
    def test_wave_bonus_scales_once_per_clear_and_resume(self):
        s=GameSession('Hard')
        for wave in range(1,10):
            before=s.economy.money
            s.wave=wave;s.to_spawn=0
            s.update(.01,0)
            self.assertEqual(s.economy.money-before,20+(wave-1)*5)
            s.update(.01,0)
            self.assertEqual(s.economy.money-before,wave_clear_bonus(wave))
            s=GameSession.resume('Hard',s.snapshot())
            s.update(.01,0)
            self.assertEqual(s.economy.money-before,wave_clear_bonus(wave))

    def test_car_types_and_pairing(self):
        route=[(0,0),(100,0),(100,100)]
        a=PlaceholderEnemy(route,hp=100,speed=100,car_type='runner')
        b=PlaceholderEnemy(route,hp=100,speed=100,car_type='heavy')
        self.assertEqual((a.hp,a.speed),(65,120))
        self.assertEqual((b.hp,b.speed),(150,70))
        self.assertEqual(a.heading,(1,0));a.progress=110
        self.assertEqual(a.heading,(0,1))
        for wave in range(1,11):
            for i in range(0,26,2):
                self.assertEqual(car_type_for(wave,i),car_type_for(wave,i+1))
        self.assertEqual({car_type_for(2,i) for i in range(20)},{'standard'})
        self.assertEqual({car_type_for(5,i) for i in range(20)},{'standard','runner','heavy'})

    def test_strength_uses_current_hp_and_cannon_has_single_target_role(self):
        a=PlaceholderEnemy([(0,0),(200,0)],hp=100)
        b=PlaceholderEnemy([(0,0),(200,0)],hp=50)
        t=Tower(0,20,priority='strongest')
        self.assertIs(t.pick_target([a,b]),a)
        a.hp=10
        self.assertIs(t.pick_target([a,b]),b)
        t.priority='weakest'
        self.assertIs(t.pick_target([a,b]),a)
        for cannon,mortar in zip(TOWER_TYPES['cannon'].levels,TOWER_TYPES['mortar'].levels):
            self.assertGreaterEqual(cannon.damage*cannon.fire_rate,mortar.damage*mortar.fire_rate)


if __name__=='__main__':unittest.main()
