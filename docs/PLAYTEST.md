# Final polish local test

From the repository root, double-click **Play Final Test.cmd**, or run `python -m tools.polish_playtest`. This uses the Python environment in your normal KARZ checkout, but runs this separate copy. No server or login is required. All four maps are unlocked. Choose Normal to test balance; Sandbox has free towers.

Your normal checkout, accounts, saves, and leaderboard are untouched. Test saves and run/checkpoint logs are stored in `.playtest-data/`.

## Trial changes

| Tower | Purchase | Two upgrades | Role |
| --- | ---: | --- | --- |
| Cannon | $50 | $65 / $110 | Reliable single-target damage |
| Cryo | $60 | $45 / $70 | Low damage with a temporary slow; slows do not stack |
| Mortar | $80 | $55 / $85 | Splash damage against visible groups |

All towers have three levels. Cannon and Cryo require line of sight. Mortar targets and splashes over sight blockers, within its existing range and splash radius; all towers still respect protected tunnels. Level 2 unlocks after clearing wave 2; level 3 after clearing wave 4. Sandbox bypasses these gates. Normal games award $20 after wave 1, increasing by $5 each wave ($65 after wave 10).

Cannon now deals 7/11/17 damage at 1.5/1.8/2.2 shots per second, with 120/140/160 range. Cryo stats and tower prices are unchanged. Mortar levels deal 14/22/32 damage at .75/.9/1 shots per second. Its first upgrade changes damage and fire rate only; its final upgrade expands blast radius from 48 to 100 pixels (2.5 standard car gaps) and range from 135 to 165. Cannon matches Mortar's base single-target DPS for a lower purchase price; its later levels emphasize single-target damage while Mortar benefits from groups.

Cars face their direction of travel. Red cars reward $4. Blue runners appear from wave 3 with 65% HP, 120% speed and a $3 reward. Purple heavy cars appear from wave 5 with 150% HP, 70% speed and a $7 reward. Caldera sends two cars top, then two bottom, repeating. Each pair remains close enough for base Mortar splash; switching lanes creates a recovery gap. The final twin bosses still use one lane each. Regular escapes cost one life. Waves retain 6+2*wave spawn slots; standard-car spacing is 40 pixels per lane in waves 1-2 and 36/44/40 pixels in the repeating wave pattern thereafter. The spawn interval accounts for speed; Caldera uses the same interval between cars as a single-lane map, avoiding doubled traffic density. Counts and total rewards are unchanged. Run `python -m tools.balance_report` for exact rosters, density and maximum earnings per wave.

## Bosses and selling

- Wave 5: Armored Hauler, 450 HP and 55% base speed; $25 reward.
- Wave 7: Overdrive Racer, 275 HP and 110% base speed (twice the Hauler's base speed); $35 reward. Each 8-second cycle has 5 seconds of normal movement, a 1-second yellow warning, then a 2-second burst at 1.7x its speed.
- Wave 10: Siege Convoy, 6x HP and 45% speed; $50 reward. Extreme sends two at 250 HP each, one on each lane; Hard retains one at 6x HP (576 HP). These bosses occupy the last regular spawn slots rather than increasing the wave count.
- Any boss escaping instantly loses a normal game, regardless of remaining lives. Sandbox remains non-losing. Bosses receive 40% of normal slowing strength for half the duration. They have monster-truck sprites and a prominent health bar; upcoming boss waves are announced.
- Before wave 1 begins, selling returns 100% on every map. Afterward, Easy/Medium sell for 75% of total money invested; Hard/Extreme sell for 50%, rounded down to whole dollars. Actual investment is saved. Older saves infer the old upgrade prices so they do not gain inflated refunds.

Artwork-aligned movement, tunnel mouths and Medium/Caldera build bounds are in [`maps/visual_geometry.json`](../maps/visual_geometry.json). Hard and Easy retain their already-aligned tiled build zones; sight blockers remain unchanged. Caldera uses rectangular build zones, with right-side pads moved clear of rocks. Canyon's top-middle zone includes its upper section while excluding the boulder. The B overlay and placement checks use the same bounds. The entire tower footprint must fit, including where rectangular sections join. Update these coordinates if the artwork changes. Grid exports do not overwrite this file.

Hard starts with $180 and retains 88 enemy speed and a 1.6 HP multiplier. Extreme (called Impossible in the UI) starts with $200 and uses a gentler opening followed by accelerating regular-car scaling:

| Wave | Base HP | Base speed |
| --- | ---: | ---: |
| 1 | 24 | 72 |
| 2 | 28 | 74 |
| 3 | 34 | 78 |
| 4 | 42 | 82 |
| 5 | 52 | 88 |
| 6 | 60 | 90 |
| 7 | 70 | 92 |
| 8 | 82 | 94 |
| 9 | 96 | 96 |
| 10 | 112 | 98 |

Car-type modifiers still apply. Spawn timing follows these speeds to preserve Mortar-friendly pair spacing. The final Extreme bosses have 250 HP each; their speed, rewards, starting cash and lane order are unchanged. Sandbox adds 30 HP and 2 speed per wave beyond 10 (speed capped at 140). Easy/Medium are unchanged. Clear-wave targets remain 5/7/10/10. These settings need human playtesting.

## Controls

- Choose a tower card or press 1 / 2 / 3, then click a build zone.
- Press Enter or click Start wave 1 when your defenses are ready.
- Click a placed tower to inspect it. Q upgrades; Z sells only the selected tower at the displayed refund. E cycles targeting backward; R cycles forward, wrapping at either end.
- Select a placed tower, then use the Target buttons: First/Last compare remaining road distance to the exit; Near/Far compare distance from the tower; Random chooses an eligible enemy per shot; Strongest/Weakest compare current remaining HP. Each tower saves its own preference; old saves default to First. All modes require range and respect tunnels; Mortar can shoot over sight blockers.
- Right-click cancels placement; B shows build zones.
- Space pauses; F changes speed.

Please note the map, wave, tower mix, cash, and whether a loss felt caused by insufficient damage, reach, or income. Try an ordinary stationary defense first; repeated pause/sell/rebuild should not be required for the intended normal-game experience.

Start a fresh run for this balance pass. Old checkpoints load but carry earlier income and may contain towers at positions or upgrade levels no longer available in a fresh game. These trial numbers are not a guarantee of balanced difficulty.

The launcher records completed results and wave checkpoints in `.playtest-data/runs.jsonl`. Closing mid-wave resumes from the last saved wave checkpoint, not the exact closing instant.

## Final visual polish

No-lives-lost normal wins retain the existing Untouchable achievement and now show a gold-bordered Flawless Victory screen. Leaderboard names have a gold border when the listed run is a victory with zero lives lost; this is per run, not a permanent badge applied to every score. Existing recorded flawless wins qualify automatically. Sandbox runs do not qualify. Both local and server leaderboards supply this marker; older servers default to no marker until updated.

Cryo levels gain crystal fins and an outer ice ring. Mortar levels progress from a single tube to twin tubes and a large reinforced barrel. Their combat stats are unchanged by this visual pass.
