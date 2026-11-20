import { describe, expect, it } from 'vitest';
import {
	advanceTurn,
	applyCombatantDelta,
	buildCombatantsFromRoster,
	calculateEncounterDifficulty,
	parseCrValue,
	parseStatInt,
	parseXpValue
} from './calculator.js';

describe('Encounter Calculator & Tracker Mechanics', () => {
	it('parses fractional and integer CR values accurately', () => {
		expect(parseCrValue('1/2')).toBe(0.5);
		expect(parseCrValue('1/4')).toBe(0.25);
		expect(parseCrValue('4')).toBe(4);
		expect(parseCrValue(8)).toBe(8);
		expect(parseCrValue(null)).toBe(0);
		expect(parseCrValue('')).toBe(0);
	});

	it('parses XP values from statblocks and falls back to CR table', () => {
		expect(parseXpValue('1,200', '4')).toBe(1200);
		expect(parseXpValue(null, '1/2')).toBe(100);
		expect(parseXpValue(undefined, '4')).toBe(800);
		expect(parseXpValue(500)).toBe(500);
	});

	it('extracts integer values from stat strings', () => {
		expect(parseStatInt('+5', 0)).toBe(5);
		expect(parseStatInt('-2', 0)).toBe(-2);
		expect(parseStatInt('52 HP', 10)).toBe(52);
		expect(parseStatInt(undefined, 12)).toBe(12);
	});

	it('calculates Last Arc encounter difficulty and APL adjustments', () => {
		// 4 level-4 players -> Base APL = 4, Effective APL = 4
		// 3 CR-4 monsters -> Total CR = 12, Encounter Score = 12 / 3 = 4.0 -> Moderate
		const moderate = calculateEncounterDifficulty(
			[
				{
					name: 'Owlbear',
					header: { cr: '4', xp: '800', level: '5' },
					count: 3
				}
			],
			{ playerCount: 4, playerLevels: [4, 4, 4, 4] }
		);

		expect(moderate.average_party_level).toBe(4);
		expect(moderate.party_size_adjustment).toBe(0);
		expect(moderate.effective_apl).toBe(4);
		expect(moderate.total_monsters).toBe(3);
		expect(moderate.total_cr).toBe(12);
		expect(moderate.encounter_score).toBe(4);
		expect(moderate.total_xp).toBe(2400);
		expect(moderate.xp_per_player).toBe(600);
		expect(moderate.difficulty).toBe('moderate');
		expect(moderate.is_balanced).toBe(true);

		// Overleveled enemy warning (> APL + 5)
		const deadlyOverleveled = calculateEncounterDifficulty(
			[
				{
					name: 'Ancient Wyrm',
					header: { cr: '12', level: '12' },
					count: 1
				}
			],
			{ playerCount: 4, playerLevels: [4, 4, 4, 4] }
		);
		expect(deadlyOverleveled.difficulty).toBe('deadly');
		expect(deadlyOverleveled.overleveled_enemies).toContain('Ancient Wyrm');
		expect(deadlyOverleveled.is_balanced).toBe(false);
		expect(deadlyOverleveled.warnings.length).toBeGreaterThan(0);

		// Party size adjustment (5 players -> +1 effective APL)
		const fivePlayers = calculateEncounterDifficulty([], {
			playerCount: 5,
			playerLevels: [3, 3, 3, 3, 3]
		});
		expect(fivePlayers.party_size_adjustment).toBe(1);
		expect(fivePlayers.effective_apl).toBe(4);
		expect(fivePlayers.difficulty).toBe('trivial');
	});

	it('builds numbered combatant instances and manages HP/MP/turn order', () => {
		const combatants = buildCombatantsFromRoster(
			[
				{
					monster_id: 1,
					count: 2,
					monster: {
						id: 1,
						source_id: 'book-1',
						name: 'Goblin Scout',
						header: { cr: '1/2', hp: '12', mp: '4', init: '+3' },
						defence: { ref: '+4', fort: '+1', will: '+0', dr: '0' }
					}
				}
			],
			[{ id: 'char-1', name: 'Valen', level: 3, max_hp: 32, max_mp: 14, init_bonus: '+5' }],
			{ rollInitiative: false }
		);

		expect(combatants).toHaveLength(3);
		expect(combatants[0].name).toBe('Valen');
		expect(combatants[0].initiative).toBe(15);
		expect(combatants.map((c) => c.name)).toContain('Goblin Scout #1');
		expect(combatants.map((c) => c.name)).toContain('Goblin Scout #2');

		const damaged = applyCombatantDelta(combatants[1], { hpDelta: -15, mpDelta: -2 });
		expect(damaged.hp_current).toBe(0);
		expect(damaged.mp_current).toBe(2);
		expect(damaged.is_defeated).toBe(true);

		const state = {
			status: 'active' as const,
			round_number: 1,
			active_turn_index: 2,
			combatants,
			log: []
		};
		const next = advanceTurn(state, 1);
		expect(next.round_number).toBe(2);
		expect(next.active_turn_index).toBe(0);
	});
});
