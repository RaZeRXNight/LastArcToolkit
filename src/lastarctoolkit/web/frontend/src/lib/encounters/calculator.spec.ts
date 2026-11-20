import { describe, expect, it } from 'vitest';
import {
	advanceTurn,
	applyCombatantDelta,
	buildCombatantsFromRoster,
	createEmptyDifficulty,
	parseStatInt,
	rollAllInitiatives,
	sortCombatantsByInitiative
} from './calculator.js';

describe('Encounter Tracker & Client Helpers', () => {
	it('extracts integer values from stat strings', () => {
		expect(parseStatInt('+5', 0)).toBe(5);
		expect(parseStatInt('-2', 0)).toBe(-2);
		expect(parseStatInt('52 HP', 10)).toBe(52);
		expect(parseStatInt(undefined, 12)).toBe(12);
	});

	it('creates baseline empty difficulty state for a party', () => {
		const empty = createEmptyDifficulty(5, [3, 3, 3, 3, 3]);
		expect(empty.player_count).toBe(5);
		expect(empty.average_party_level).toBe(3);
		expect(empty.party_size_adjustment).toBe(1);
		expect(empty.effective_apl).toBe(4);
		expect(empty.total_monsters).toBe(0);
		expect(empty.difficulty).toBe('trivial');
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

		const rerolled = rollAllInitiatives(combatants, () => 10);
		expect(rerolled[0].initiative).toBe(15);

		const sorted = sortCombatantsByInitiative(rerolled);
		expect(sorted[0].name).toBe('Valen');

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
