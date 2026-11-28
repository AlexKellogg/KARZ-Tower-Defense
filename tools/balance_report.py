"""Print the actual wave roster and maximum income; no assumed flat reward."""
from collections import Counter
from karz.enemy import encounter_type, REWARDS
from karz.game_session import RULES, STARTING_CASH, wave_size, wave_clear_bonus, spawn_gap


def wave_budget(difficulty,wave):
    count=wave_size(wave)
    roster=Counter(encounter_type(wave,i,count,difficulty) for i in range(count))
    kills=sum(REWARDS[kind]*n for kind,n in roster.items())
    return roster,kills,wave_clear_bonus(wave)


if __name__=='__main__':
    for difficulty,rules in RULES.items():
        total=STARTING_CASH[difficulty]
        print('\n'+difficulty+' (income ceiling; no spending or leaks)')
        for wave in range(1,rules.clear_wave+1):
            roster,kills,bonus=wave_budget(difficulty,wave)
            total+=kills+bonus
            print(f'Wave {wave:2}: {dict(roster)} | gap {spawn_gap(wave,difficulty):.2f}s | kills ${kills}, clear ${bonus}, cumulative ${total}')
