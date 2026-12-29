import { afterEach, describe, expect, it, vi } from 'vitest';
import { authState } from '#lib/auth/client.svelte.js';
import {
	CR_XP_TABLE,
	advanceTurn,
	applyCombatantDelta,
	buildCombatantsFromRoster,
	buildPartyCharacters,
	calculateEncounterApi,
	calculateEncounterLocally,
	createEmptyDifficulty,
	formatInitDie,
	parseInitDie,
	parseStatInt,
	parseXpValue,
	resolveStatInput,
	resolveTrackerLaunchStrategy,
	rollAllInitiatives,
	shouldAbortAfterAsyncTrackerStep,
	sortCombatantsByInitiative,
	startEncounterStateApi,
	syncCombatantsWithPartyAndRoster,
	updateEncounterStateApi
} from './calculator.js';

describe('Encounter Tracker & Client Helpers', () => {
	it('builds party characters for standalone parties and user characters', () => {
		const standalone = buildPartyCharacters({
			playerCount: 4,
			playerLevels: [2, 3, 4, 5],
			partyLevel: 2
		});
		expect(standalone).toHaveLength(4);
		expect(standalone.map((c) => c.name)).toEqual(['Player 1', 'Player 2', 'Player 3', 'Player 4']);
		expect(standalone.map((c) => c.level)).toEqual([2, 3, 4, 5]);
		expect(standalone[0].init_bonus).toBe('d8');

		const withUserChars = buildPartyCharacters({
			playerCount: 3,
			playerLevels: [4, 4, 4],
			partyLevel: 4,
			userCharacters: [
				{ id: 'u-1', name: 'Ramza', level: 4, max_hp: 40, max_mp: 15, init_bonus: 'd6' }
			]
		});
		expect(withUserChars).toHaveLength(3);
		expect(withUserChars[0].name).toBe('Ramza');
		expect(withUserChars[1].name).toBe('Player 2');
		expect(withUserChars[2].name).toBe('Player 3');

		const synced = syncCombatantsWithPartyAndRoster([], [], withUserChars);
		expect(synced).toHaveLength(3);
		expect(synced.some((c) => c.name === 'Ramza' && c.type === 'character')).toBe(true);
	});

	it('extracts integer values from stat strings and parses Last Arc initiative dice', () => {
		expect(parseStatInt('+5', 0)).toBe(5);
		expect(parseStatInt('-2', 0)).toBe(-2);
		expect(parseStatInt('52 HP', 10)).toBe(52);
		expect(parseStatInt(undefined, 12)).toBe(12);

		expect(parseInitDie('d6')).toBe(6);
		expect(parseInitDie('1d8.')).toBe(8);
		expect(parseInitDie('d10')).toBe(10);
		expect(parseInitDie('d12')).toBe(12);
		expect(parseInitDie('Bards have an initiative of 1d6.')).toBe(6);
		expect(parseInitDie('d20')).toBe(12);
		expect(formatInitDie('1d10')).toBe('d10');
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

	it('builds numbered combatant instances with lowest-is-fastest initiative and Agi tie-breaking', () => {
		const combatants = buildCombatantsFromRoster(
			[
				{
					monster_id: 1,
					count: 2,
					monster: {
						id: 1,
						source_id: 'book-1',
						name: 'Goblin Scout',
						header: { cr: '1/2', hp: '12', mp: '4', init: 'd10' },
						defence: { ref: '+4', fort: '+1', will: '+0', dr: '0' },
						statistics: { attributes: { agi: '14' } }
					}
				}
			],
			[{ id: 'char-1', name: 'Valen', level: 3, max_hp: 32, max_mp: 14, init_bonus: '1d6.' }],
			{ rollInitiative: false }
		);

		expect(combatants).toHaveLength(3);
		// Valen has d6 (midpoint 3), Goblins have d10 (midpoint 5) -> lowest goes first
		expect(combatants[0].name).toBe('Valen');
		expect(combatants[0].init_die).toBe('d6');
		expect(combatants[0].initiative).toBe(3);
		expect(combatants[1].name).toBe('Goblin Scout #1');
		expect(combatants[1].init_die).toBe('d10');
		expect(combatants[1].initiative).toBe(5);
		expect(combatants[1].agi).toBe(14);
		expect(combatants[2].name).toBe('Goblin Scout #2');

		// When all roll 4 on their dice, higher Agi (Goblin Agi 14 vs Valen Agi 0) acts first
		const rerolled = rollAllInitiatives(combatants, () => 4);
		expect(rerolled.every((c) => c.initiative === 4)).toBe(true);
		expect(rerolled[0].name).toBe('Goblin Scout #1');
		expect(rerolled[1].name).toBe('Goblin Scout #2');
		expect(rerolled[2].name).toBe('Valen');

		const sorted = sortCombatantsByInitiative(rerolled);
		expect(sorted[0].name).toBe('Goblin Scout #1');

		// Group initiative uses the largest monster die in the group (d6 vs d10 -> d10)
		const mixedGroupCombatants = buildCombatantsFromRoster(
			[
				{
					monster_id: 1,
					count: 1,
					monster: {
						id: 1,
						source_id: 'book-1',
						name: 'Goblin Scout',
						header: { cr: '1/2', hp: '12', mp: '4', init: 'd10' },
						defence: { ref: '+4', fort: '+1', will: '+0', dr: '0' },
						statistics: { attributes: { agi: '14' } }
					}
				},
				{
					monster_id: 2,
					count: 1,
					monster: {
						id: 2,
						source_id: 'book-1',
						name: 'Owlbear',
						header: { cr: '4', hp: '52', mp: '10', init: 'd6' },
						defence: { ref: '+4', fort: '+8', will: '+3', dr: '0' },
						statistics: { attributes: { agi: '12' } }
					}
				}
			],
			[{ id: 'char-1', name: 'Valen', level: 3, max_hp: 32, max_mp: 14, init_bonus: '1d6.' }],
			{ rollInitiative: false }
		);
		const groupRoller = vi.fn((sides: number) => sides);
		const groupRerolled = rollAllInitiatives(mixedGroupCombatants, groupRoller, {
			groupInitiative: true
		});
		// Roller called once for monster group (d10) and once for character Valen (d6)
		expect(groupRoller).toHaveBeenCalledTimes(2);
		expect(groupRoller).toHaveBeenNthCalledWith(1, 10);
		expect(groupRoller).toHaveBeenNthCalledWith(2, 6);
		// Valen rolls max on d6 (6), both monsters receive the d10 roll result (10)
		expect(groupRerolled[0].name).toBe('Valen');
		expect(groupRerolled[0].initiative).toBe(6);
		expect(groupRerolled[1].name).toBe('Goblin Scout');
		expect(groupRerolled[1].initiative).toBe(10);
		expect(groupRerolled[2].name).toBe('Owlbear');
		expect(groupRerolled[2].initiative).toBe(10);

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

	it('resolves direct numbers, relative deltas, and arithmetic expressions for HP/MP inputs', () => {
		expect(resolveStatInput(24, 30, '18')).toBe(18);
		expect(resolveStatInput(24, 30, '-5')).toBe(19);
		expect(resolveStatInput(24, 30, '+4')).toBe(28);
		expect(resolveStatInput(24, 30, '24-7')).toBe(17);
		expect(resolveStatInput(10, 30, '10 + 8 - 3')).toBe(15);
		expect(resolveStatInput(24, 30, '+20')).toBe(30);
		expect(resolveStatInput(5, 30, '-12')).toBe(0);
		expect(resolveStatInput(24, 30, '10++5')).toBe(24);
		expect(resolveStatInput(24, 30, 'invalid')).toBe(24);
		expect(resolveStatInput(24, 30, '')).toBe(24);
	});

	it('retains form-added custom-prefixed combatants regardless of role while removing deleted roster entries', () => {
		const existing = [
			{
				instance_id: 'custom-101',
				type: 'monster' as const,
				name: 'Summoned Imp',
				initiative: 4,
				init_die: 'd8',
				init_modifier: 0,
				agi: 10,
				hp_current: 15,
				hp_max: 15,
				mp_current: 5,
				mp_max: 5,
				conditions: [],
				notes: '',
				is_defeated: false
			},
			{
				instance_id: 'monster-99-1',
				type: 'monster' as const,
				ref_id: 99,
				name: 'Removed Skeleton',
				initiative: 6,
				init_die: 'd8',
				init_modifier: 0,
				agi: 10,
				hp_current: 20,
				hp_max: 20,
				mp_current: 0,
				mp_max: 0,
				conditions: [],
				notes: '',
				is_defeated: false
			}
		];
		const synced = syncCombatantsWithPartyAndRoster(
			existing,
			[],
			[{ id: 'p1', name: 'Player 1', level: 1 }],
			{ preserveExisting: true }
		);
		expect(synced.map((c) => c.name)).toContain('Summoned Imp');
		expect(synced.map((c) => c.name)).not.toContain('Removed Skeleton');
	});

	it('propagates calculateEncounterApi failures for populated rosters and returns empty difficulty for empty rosters', async () => {
		const emptyDiff = await calculateEncounterApi({
			player_count: 4,
			player_levels: [2, 2, 2, 2],
			monsters: []
		});
		expect(emptyDiff.total_monsters).toBe(0);

		vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(JSON.stringify({ detail: 'Calculation error' }), { status: 500 })
		);
		await expect(
			calculateEncounterApi({
				player_count: 4,
				player_levels: [2, 2, 2, 2],
				monsters: [{ monster_id: 1, count: 1 }]
			})
		).rejects.toThrow('Calculation error');
	});

	it('isolates campaign characters from unrelated user characters and caps standalone party size', () => {
		const campaignParty = buildPartyCharacters({
			playerCount: 2,
			playerLevels: [3, 3],
			campaignCharacters: [
				{ id: 'c1', name: 'Agrias', level: 3 },
				{ id: 'c2', name: 'Ramza', level: 3 }
			],
			userCharacters: [
				{ id: 'u1', name: 'Unrelated Hero 1', level: 5 },
				{ id: 'u2', name: 'Unrelated Hero 2', level: 5 }
			]
		});
		expect(campaignParty.map((c) => c.name)).toEqual(['Agrias', 'Ramza']);

		const standaloneParty = buildPartyCharacters({
			playerCount: 2,
			playerLevels: [4, 4],
			userCharacters: [
				{ id: 'u1', name: 'Hero 1', level: 4 },
				{ id: 'u2', name: 'Hero 2', level: 4 },
				{ id: 'u3', name: 'Hero 3', level: 4 }
			]
		});
		expect(standaloneParty.map((c) => c.name)).toEqual(['Hero 1', 'Hero 2']);
	});

	afterEach(() => {
		vi.restoreAllMocks();
	});

	it('retains user and session state when sign-out request fails and clears on success', async () => {
		authState.user = {
			id: 'u-1',
			name: 'Ramza',
			email: 'ramza@ivalice.org',
			email_verified: false,
			image: null,
			created_at: null,
			updated_at: null
		};
		authState.session = {
			id: 's-1',
			user_id: 'u-1',
			expires_at: null,
			ip_address: null,
			user_agent: null,
			created_at: null,
			updated_at: null
		};

		vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(JSON.stringify({ detail: 'Server unavailable' }), { status: 503 })
		);

		await expect(authState.signOut()).rejects.toThrow('Server unavailable');
		expect(authState.user?.id).toBe('u-1');
		expect(authState.session?.id).toBe('s-1');
		expect(authState.error).toBe('Server unavailable');

		const fetchSpy = vi
			.spyOn(globalThis, 'fetch')
			.mockResolvedValueOnce(new Response(JSON.stringify({ success: true }), { status: 200 }));

		await authState.signOut();
		expect(fetchSpy).toHaveBeenCalledWith(
			'/v1/api/auth/sign-out',
			expect.objectContaining({ method: 'POST', credentials: 'include' })
		);
		expect(authState.user).toBeNull();
		expect(authState.session).toBeNull();
		expect(authState.error).toBeNull();
	});

	it('serializes startEncounterStateApi and updateEncounterStateApi writes per encounter and forwards revision', async () => {
		const callOrder: string[] = [];
		let resolveStart!: (res: Response) => void;
		const startDeferred = new Promise<Response>((resolve) => {
			resolveStart = resolve;
		});

		const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
			const url = String(input);
			const body = init?.body ? JSON.parse(String(init.body)) : {};
			if (url.endsWith('/state/start')) {
				callOrder.push(`start:rev=${body.revision}`);
				return startDeferred;
			}
			callOrder.push(`put:rev=${body.revision}`);
			return Promise.resolve(
				new Response(
					JSON.stringify({
						encounter_id: 'enc-1',
						status: 'active',
						round_number: 2,
						active_turn_index: 1,
						revision: body.revision,
						combatants: [],
						log: []
					}),
					{ status: 200 }
				)
			);
		});

		const startPromise = startEncounterStateApi('enc-1', {
			include_campaign_characters: true,
			roll_initiative: true,
			revision: 3
		});
		const putPromise = updateEncounterStateApi('enc-1', {
			status: 'active',
			round_number: 2,
			active_turn_index: 1,
			revision: 4
		});

		// Only the first request should have started while startDeferred is still pending
		await Promise.resolve();
		expect(callOrder).toEqual(['start:rev=3']);
		expect(fetchSpy).toHaveBeenCalledTimes(1);

		resolveStart(
			new Response(
				JSON.stringify({
					encounter_id: 'enc-1',
					status: 'active',
					round_number: 1,
					active_turn_index: 0,
					revision: 3,
					combatants: [],
					log: []
				}),
				{ status: 200 }
			)
		);

		const [startRes, putRes] = await Promise.all([startPromise, putPromise]);
		expect(callOrder).toEqual(['start:rev=3', 'put:rev=4']);
		expect(startRes.revision).toBe(3);
		expect(putRes.revision).toBe(4);
		expect(putRes.round_number).toBe(2);
	});

	it('calculates Last Arc APL and CR/3 encounter difficulty locally as an offline fallback', () => {
		const diff = calculateEncounterLocally({
			player_count: 4,
			player_levels: [3, 3, 3, 3],
			monsters: [
				{
					monster_id: 1,
					count: 3,
					monster: {
						id: 1,
						source_id: 'book-1',
						name: 'Skeleton Knight',
						header: { cr: '4', level: '4', xp: '600' }
					}
				}
			]
		});
		expect(diff.effective_apl).toBe(3);
		expect(diff.total_cr).toBe(12);
		expect(diff.encounter_score).toBe(4);
		expect(diff.is_balanced).toBe(true);
		expect(diff.difficulty).toBe('moderate');
		expect(diff.total_xp).toBe(1800);

		const overleveled = calculateEncounterLocally({
			player_count: 4,
			player_levels: [1, 1, 1, 1],
			monsters: [
				{
					monster_id: 2,
					count: 1,
					monster: {
						id: 2,
						source_id: 'book-1',
						name: 'Ancient Wyrm',
						header: { cr: '9', level: '10', xp: '3200' }
					}
				}
			]
		});
		expect(overleveled.is_balanced).toBe(false);
		expect(overleveled.difficulty).toBe('deadly');
		expect(overleveled.overleveled_enemies).toContain('Ancient Wyrm (Lv 10)');
	});

	it('maintains backend parity for offline encounter difficulty (overleveled, clamped thresholds, comma/CR XP, underleveled warnings, effective_cr/floor/padding)', () => {
		// 1. Overleveled enemy forces difficulty = 'deadly' even when encounter_score <= deadly_score
		const overleveled = calculateEncounterLocally({
			player_count: 4,
			player_levels: [1, 1, 1, 1],
			monsters: [
				{
					monster_id: 10,
					count: 1,
					monster: {
						id: 10,
						source_id: 'book-1',
						name: 'Ancient Wyrm',
						header: { cr: '9', level: '10', xp: '1,800' }
					}
				}
			]
		});
		expect(overleveled.encounter_score).toBe(3);
		expect(overleveled.effective_cr).toBe(3);
		expect(overleveled.difficulty).toBe('deadly');
		expect(overleveled.is_balanced).toBe(false);
		expect(overleveled.warnings.some((w) => w.includes('APL + 5'))).toBe(true);

		// 2. Clamped thresholds & totalCr <= 0 guard for low effective_apl (1x Lv1 -> effective_apl = -2)
		const zeroCr = calculateEncounterLocally({
			player_count: 1,
			player_levels: [1],
			monsters: [
				{
					monster_id: 11,
					count: 1,
					monster: {
						id: 11,
						source_id: 'book-1',
						name: 'Harmless Slime',
						header: { cr: '0', level: '0', xp: '0' }
					}
				}
			]
		});
		expect(zeroCr.effective_apl).toBe(-2);
		expect(zeroCr.difficulty).toBe('trivial');

		const lowHalfCr = calculateEncounterLocally({
			player_count: 1,
			player_levels: [1],
			monsters: [
				{
					monster_id: 12,
					count: 1,
					monster: {
						id: 12,
						source_id: 'book-1',
						name: 'Rat',
						header: { cr: '1/2', level: '1', xp: '' }
					}
				}
			]
		});
		// score = 0.5 / 3 = 0.17 < easyScore(max(0.25, -3) = 0.25) -> trivial
		expect(lowHalfCr.difficulty).toBe('trivial');
		expect(lowHalfCr.total_xp).toBe(CR_XP_TABLE['1/2']);

		const lowEasyCr = calculateEncounterLocally({
			player_count: 1,
			player_levels: [1],
			monsters: [
				{
					monster_id: 13,
					count: 1,
					monster: {
						id: 13,
						source_id: 'book-1',
						name: 'Goblin',
						header: { cr: '1', level: '1' }
					}
				}
			]
		});
		// score = 1 / 3 = 0.33 >= 0.25 and < 0.5 -> easy
		expect(lowEasyCr.difficulty).toBe('easy');

		// 3. Comma-formatted integers in parseStatInt and CR_XP_TABLE fallback when xp_value/header.xp missing or 0
		expect(parseStatInt('1,200', 0)).toBe(1200);
		expect(parseStatInt('12,500 XP', 0)).toBe(12500);
		expect(parseXpValue('1,200', '6')).toBe(1200);
		expect(parseXpValue('', '6')).toBe(1200);
		expect(parseXpValue(0, '1/3')).toBe(65);
		expect(parseXpValue(undefined, 0.25)).toBe(50);
		expect(parseXpValue(undefined, '30')).toBe(6000);

		const xpFallback = calculateEncounterLocally({
			player_count: 4,
			player_levels: [6, 6, 6, 6],
			monsters: [
				{
					monster_id: 14,
					count: 1,
					monster: {
						id: 14,
						source_id: 'book-1',
						name: 'Comma Dragon',
						header: { cr: '6', level: '6', xp: '1,200' }
					}
				},
				{
					monster_id: 15,
					count: 1,
					monster: {
						id: 15,
						source_id: 'book-1',
						name: 'No-XP Dragon',
						xp_value: 0,
						header: { cr: '6', level: '6', xp: '' }
					}
				}
			]
		});
		expect(xpFallback.total_xp).toBe(2400);

		// 4. Underleveled threshold is effective_apl - 3 and emits warning only when ALL enemies are underleveled
		const allUnderleveled = calculateEncounterLocally({
			player_count: 4,
			player_levels: [6, 6, 6, 6],
			monsters: [
				{
					monster_id: 16,
					count: 2,
					monster: {
						id: 16,
						source_id: 'book-1',
						name: 'Goblin',
						header: { cr: '1', level: '2' }
					}
				}
			]
		});
		expect(allUnderleveled.underleveled_enemies).toEqual(['Goblin (Lv 2)']);
		expect(allUnderleveled.warnings).toContain(
			"All enemies are significantly below the party's APL and may offer little challenge."
		);

		const mixedLevels = calculateEncounterLocally({
			player_count: 4,
			player_levels: [6, 6, 6, 6],
			monsters: [
				{
					monster_id: 16,
					count: 1,
					monster: {
						id: 16,
						source_id: 'book-1',
						name: 'Goblin',
						header: { cr: '1', level: '2' }
					}
				},
				{
					monster_id: 17,
					count: 1,
					monster: {
						id: 17,
						source_id: 'book-1',
						name: 'Hobgoblin Captain',
						header: { cr: '5', level: '5' }
					}
				}
			]
		});
		expect(mixedLevels.underleveled_enemies).toEqual(['Goblin (Lv 2)']);
		expect(mixedLevels.warnings.some((w) => w.includes('significantly below'))).toBe(false);

		// 5. effective_cr equals encounter_score, xp_per_player uses Math.floor, short player_levels are padded
		const floorAndEffectiveCr = calculateEncounterLocally({
			player_count: 3,
			player_levels: [3, 3, 3],
			monsters: [
				{
					monster_id: 18,
					count: 1,
					monster: {
						id: 18,
						source_id: 'book-1',
						name: 'Dire Wolf',
						header: { cr: '3', level: '3', xp: '200' }
					}
				}
			]
		});
		expect(floorAndEffectiveCr.total_cr).toBe(3);
		expect(floorAndEffectiveCr.encounter_score).toBe(1);
		expect(floorAndEffectiveCr.effective_cr).toBe(1);
		expect(floorAndEffectiveCr.xp_per_player).toBe(66);

		const paddedEmpty = createEmptyDifficulty(4, [2, 6]);
		expect(paddedEmpty.player_levels).toEqual([2, 6, 6, 6]);
		expect(paddedEmpty.average_party_level).toBe(5);
		expect(paddedEmpty.effective_apl).toBe(5);
	});

	it('launches combat tracker locally for guests and offline users and guards authenticated saves by local edits', () => {
		// Guest online in building state -> skips cloud save and launches local tracker
		expect(
			resolveTrackerLaunchStrategy({
				combatantCount: 4,
				status: 'building',
				isAuthenticated: false,
				isOffline: false
			})
		).toBe('local_only');

		// Authenticated offline in building state -> skips cloud save and launches local tracker
		expect(
			resolveTrackerLaunchStrategy({
				combatantCount: 4,
				status: 'building',
				isAuthenticated: true,
				isOffline: true
			})
		).toBe('local_only');

		// Guest with empty active tracker -> populates locally
		expect(
			resolveTrackerLaunchStrategy({
				combatantCount: 0,
				status: 'active',
				isAuthenticated: false,
				isOffline: false
			})
		).toBe('local_only');

		// Authenticated online in building state -> saves and starts on server
		expect(
			resolveTrackerLaunchStrategy({
				combatantCount: 4,
				status: 'building',
				isAuthenticated: true,
				isOffline: false
			})
		).toBe('save_and_start_cloud');

		// Already active tracker with combatants -> switches directly without re-saving
		expect(
			resolveTrackerLaunchStrategy({
				combatantCount: 5,
				status: 'active',
				isAuthenticated: true,
				isOffline: false
			})
		).toBe('already_active');

		// Higher server revision during save (without concurrent local edit) must NOT abort launch
		expect(
			shouldAbortAfterAsyncTrackerStep({
				aborted: false,
				sameAccount: true,
				selectionChanged: false,
				localEditChanged: false
			})
		).toBe(false);

		// Concurrent local user edit during save/start MUST abort cleanly
		expect(
			shouldAbortAfterAsyncTrackerStep({
				aborted: false,
				sameAccount: true,
				selectionChanged: false,
				localEditChanged: true
			})
		).toBe(true);

		// Account switch, selection change, abort, or encounter ID mismatch MUST abort
		expect(
			shouldAbortAfterAsyncTrackerStep({
				aborted: false,
				sameAccount: false,
				selectionChanged: false,
				localEditChanged: false
			})
		).toBe(true);
		expect(
			shouldAbortAfterAsyncTrackerStep({
				aborted: false,
				sameAccount: true,
				selectionChanged: false,
				localEditChanged: false,
				encounterIdMismatch: true
			})
		).toBe(true);
	});
});
