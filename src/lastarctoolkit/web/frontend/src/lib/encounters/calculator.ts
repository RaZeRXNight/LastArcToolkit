import { authFetch, onAuthStateCleared } from '#lib/auth/client.svelte.js';
import { QueryCache } from '#lib/cache/queryCache.js';
import { fetchCompendiumBooks, type CompendiumFetchOptions } from '#lib/compendium/types.js';
import {
	DEFAULT_INIT_DIE,
	DIE_PATTERN,
	INT_PATTERN,
	MAX_INIT_DIE,
	MAX_MONSTER_COUNT,
	MIN_INIT_DIE,
	PAGE_SIZE,
	VALID_INIT_DICE
} from '#lib/constants.js';
import type {
	BookSource,
	BuilderMonsterEntry,
	CombatantInstance,
	EncounterDifficulty,
	EncounterMonsterItem,
	EncounterRecord,
	EncounterStateData
} from './types.js';

export { DEFAULT_INIT_DIE, MAX_INIT_DIE, MAX_MONSTER_COUNT, MIN_INIT_DIE, VALID_INIT_DICE };

export const CR_XP_TABLE: Record<string, number> = {
	'1/8': 25,
	'1/4': 50,
	'1/3': 65,
	'1/2': 100,
	'1': 200,
	'2': 400,
	'3': 600,
	'4': 800,
	'5': 1000,
	'6': 1200,
	'7': 1400,
	'8': 1600,
	'9': 1800,
	'10': 2000,
	'11': 2200,
	'12': 2400,
	'13': 2600,
	'14': 2800,
	'15': 3000,
	'16': 3200,
	'17': 3400,
	'18': 3600,
	'19': 3800,
	'20': 4000,
	'21': 4200,
	'22': 4400,
	'23': 4600,
	'24': 4800,
	'25': 5000
};

const STANDARD_PARTY_SIZE = 4;
const MAX_PARTY_SIZE = 20;
const MAX_CHARACTER_LEVEL = 25;
const ENCOUNTER_CR_DIVISOR = 3;
const MAX_BALANCED_APL_DELTA = 3;
const MAX_ENEMY_LEVEL_ABOVE_APL = 5;
const MIN_ENEMY_LEVEL_BELOW_APL = 3;
const XP_PER_CR = 200;

const FRACTIONAL_CR_KEYS: readonly [number, string][] = [
	[1 / 8, '1/8'],
	[1 / 4, '1/4'],
	[1 / 3, '1/3'],
	[1 / 2, '1/2']
];

function round2(value: number): number {
	return Math.round(value * 100) / 100 || 0;
}

export function parseStatInt(
	raw: string | number | null | undefined,
	defaultValue: number = 0
): number {
	if (raw === null || raw === undefined) return defaultValue;
	if (typeof raw === 'number' && Number.isFinite(raw)) return Math.trunc(raw);
	const cleaned = String(raw).replace(/,/g, '');
	const match = INT_PATTERN.exec(cleaned);
	return match ? Number.parseInt(match[0], 10) : defaultValue;
}

export function parseInitDie(
	raw: string | number | null | undefined,
	defaultValue: number = DEFAULT_INIT_DIE
): number {
	if (raw === null || raw === undefined) return defaultValue;
	if (typeof raw === 'number' && Number.isFinite(raw)) {
		const trunc = Math.trunc(raw);
		return trunc > 0 ? Math.min(MAX_INIT_DIE, Math.max(MIN_INIT_DIE, trunc)) : defaultValue;
	}
	const text = String(raw).trim();
	if (!text) return defaultValue;

	const dieMatch = DIE_PATTERN.exec(text);
	if (dieMatch) {
		const sides = Number.parseInt(dieMatch[1], 10);
		return sides > 0 ? Math.min(MAX_INIT_DIE, Math.max(MIN_INIT_DIE, sides)) : defaultValue;
	}

	if (text.startsWith('+') || text.startsWith('-')) return defaultValue;

	const intMatch = INT_PATTERN.exec(text);
	if (intMatch) {
		const val = Number.parseInt(intMatch[0], 10);
		if (val > 0) return Math.min(MAX_INIT_DIE, Math.max(MIN_INIT_DIE, val));
	}

	return defaultValue;
}

export function formatInitDie(
	raw: string | number | null | undefined,
	defaultValue: number = DEFAULT_INIT_DIE
): string {
	return `d${parseInitDie(raw, defaultValue)}`;
}

export function rollInitDie(
	raw: string | number | null | undefined,
	options: { rollInitiative?: boolean; rollFn?: (sides: number) => number } = {}
): number {
	const sides = parseInitDie(raw);
	if (options.rollInitiative ?? true) {
		if (options.rollFn) {
			return Math.min(sides, Math.max(1, Math.trunc(options.rollFn(sides))));
		}
		return Math.floor(Math.random() * sides) + 1;
	}
	return Math.max(1, Math.floor(sides / 2));
}

export function extractAgiScore(
	attributes: Record<string, string | number> | null | undefined,
	defaultValue: number = 0
): number {
	if (!attributes) return defaultValue;
	for (const [key, val] of Object.entries(attributes)) {
		const clean = key.trim().toLowerCase();
		if ((clean === 'agi' || clean === 'agility') && val !== null && val !== undefined) {
			return parseStatInt(val, defaultValue);
		}
	}
	return defaultValue;
}

function resolvePartyMetrics(
	playerCount: number = STANDARD_PARTY_SIZE,
	playerLevels: number[] = [1, 1, 1, 1]
): {
	count: number;
	levels: number[];
	baseApl: number;
	adj: number;
	effectiveApl: number;
} {
	const count = Math.min(
		MAX_PARTY_SIZE,
		Math.max(1, Math.trunc(playerCount || STANDARD_PARTY_SIZE))
	);
	const sanitized = (playerLevels ?? [])
		.slice(0, MAX_PARTY_SIZE)
		.filter((lv): lv is number => typeof lv === 'number' && Number.isFinite(lv))
		.map((lv) => Math.min(MAX_CHARACTER_LEVEL, Math.max(1, Math.trunc(lv))));

	let levels: number[];
	if (sanitized.length === 0) {
		levels = Array.from({ length: count }, () => 1);
	} else if (sanitized.length < count) {
		const padLevel = sanitized[sanitized.length - 1];
		levels = [...sanitized, ...Array.from({ length: count - sanitized.length }, () => padLevel)];
	} else {
		levels = sanitized.slice(0, count);
	}

	const baseApl = levels.reduce((s, l) => s + l, 0) / levels.length;
	const adj = count - STANDARD_PARTY_SIZE;
	const effectiveApl = baseApl + adj;
	return { count, levels, baseApl, adj, effectiveApl };
}

function buildDifficultyThresholds(effectiveApl: number) {
	const easyScore = Math.max(0.25, effectiveApl - 1);
	const moderateScore = Math.max(0.5, effectiveApl);
	const hardScore = Math.max(1.0, effectiveApl + 1.5);
	const deadlyScore = Math.max(1.5, effectiveApl + MAX_BALANCED_APL_DELTA);

	const easyCr = round2(easyScore * ENCOUNTER_CR_DIVISOR);
	const modCr = round2(moderateScore * ENCOUNTER_CR_DIVISOR);
	const hardCr = round2(hardScore * ENCOUNTER_CR_DIVISOR);
	const deadlyCr = round2(deadlyScore * ENCOUNTER_CR_DIVISOR);

	return {
		easyScore,
		moderateScore,
		hardScore,
		deadlyScore,
		cr_thresholds: {
			easy: easyCr,
			moderate: modCr,
			hard: hardCr,
			deadly: deadlyCr
		},
		thresholds: {
			easy: Math.round(easyCr * XP_PER_CR),
			moderate: Math.round(modCr * XP_PER_CR),
			hard: Math.round(hardCr * XP_PER_CR),
			deadly: Math.round(deadlyCr * XP_PER_CR)
		}
	};
}

export function createEmptyDifficulty(
	playerCount: number = 4,
	playerLevels: number[] = [1, 1, 1, 1]
): EncounterDifficulty {
	const { count, levels, baseApl, adj, effectiveApl } = resolvePartyMetrics(
		playerCount,
		playerLevels
	);
	const roundedAvg = round2(baseApl);
	const roundedEffectiveApl = round2(effectiveApl);
	const maxBalancedScore = round2(effectiveApl + MAX_BALANCED_APL_DELTA);
	const { cr_thresholds, thresholds } = buildDifficultyThresholds(effectiveApl);

	return {
		player_count: count,
		player_levels: levels,
		average_party_level: roundedAvg,
		party_size_adjustment: adj,
		effective_apl: roundedEffectiveApl,
		total_monsters: 0,
		total_cr: 0,
		encounter_score: 0,
		effective_cr: 0,
		apl_delta: round2(-effectiveApl),
		max_balanced_score: maxBalancedScore,
		is_balanced: false,
		max_enemy_level: 0,
		min_enemy_level: 0,
		overleveled_enemies: [],
		underleveled_enemies: [],
		warnings: [],
		total_xp: 0,
		xp_per_player: 0,
		difficulty: 'trivial',
		cr_thresholds,
		thresholds
	};
}

function parseCrNumeric(raw: string | number | null | undefined): number {
	if (raw === null || raw === undefined) return 0;
	if (typeof raw === 'number') return Number.isFinite(raw) ? Math.max(0, raw) : 0;
	const cleaned = raw.trim();
	if (!cleaned) return 0;
	const frac = /^(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)$/.exec(cleaned);
	if (frac) {
		const num = Number.parseFloat(frac[1]);
		const denom = Number.parseFloat(frac[2]);
		return denom > 0 ? Math.max(0, num / denom) : 0;
	}
	const parsed = Number.parseFloat(cleaned);
	if (Number.isFinite(parsed)) return Math.max(0, parsed);
	const intMatch = INT_PATTERN.exec(cleaned.replace(/,/g, ''));
	return intMatch ? Math.max(0, Number.parseInt(intMatch[0], 10)) : 0;
}

function normalizeCrTableKey(cr: string | number): string | null {
	const crKey = String(cr).trim();
	if (Object.hasOwn(CR_XP_TABLE, crKey)) {
		return crKey;
	}
	const numericCr = parseCrNumeric(cr);
	if (numericCr <= 0) return null;
	for (const [fracVal, fracKey] of FRACTIONAL_CR_KEYS) {
		if (Math.abs(numericCr - fracVal) <= 1e-2) {
			return fracKey;
		}
	}
	const nearestInt = Math.round(numericCr);
	if (nearestInt >= 1 && Math.abs(numericCr - nearestInt) <= 1e-6) {
		const intKey = String(nearestInt);
		if (Object.hasOwn(CR_XP_TABLE, intKey)) {
			return intKey;
		}
	}
	return null;
}

export function parseXpValue(
	xp: string | number | null | undefined,
	cr?: string | number | null
): number {
	if (typeof xp === 'number' && Number.isFinite(xp)) {
		const val = Math.max(0, Math.trunc(xp));
		if (val > 0) return val;
	} else if (typeof xp === 'string' && xp.trim()) {
		const parsed = parseStatInt(xp, -1);
		if (parsed > 0) return parsed;
	}

	if (cr !== null && cr !== undefined) {
		const tableKey = normalizeCrTableKey(cr);
		if (tableKey !== null) {
			return CR_XP_TABLE[tableKey];
		}
		const numericCr = parseCrNumeric(cr);
		if (numericCr > 0) {
			return Math.round(numericCr * XP_PER_CR);
		}
	}
	return 0;
}

export function calculateEncounterLocally(params: {
	player_count: number;
	player_levels: number[];
	monsters: EncounterMonsterItem[];
}): EncounterDifficulty {
	const { count, levels, baseApl, adj, effectiveApl } = resolvePartyMetrics(
		params.player_count,
		params.player_levels
	);
	const thresholdData = buildDifficultyThresholds(effectiveApl);
	const roundedAvg = round2(baseApl);
	const roundedEffectiveApl = round2(effectiveApl);
	const maxBalancedScore = round2(effectiveApl + MAX_BALANCED_APL_DELTA);
	const base: EncounterDifficulty = {
		player_count: count,
		player_levels: levels,
		average_party_level: roundedAvg,
		party_size_adjustment: adj,
		effective_apl: roundedEffectiveApl,
		total_monsters: 0,
		total_cr: 0,
		encounter_score: 0,
		effective_cr: 0,
		apl_delta: round2(-effectiveApl),
		max_balanced_score: maxBalancedScore,
		is_balanced: false,
		max_enemy_level: 0,
		min_enemy_level: 0,
		overleveled_enemies: [],
		underleveled_enemies: [],
		warnings: [],
		total_xp: 0,
		xp_per_player: 0,
		difficulty: 'trivial',
		cr_thresholds: thresholdData.cr_thresholds,
		thresholds: thresholdData.thresholds
	};
	if (params.monsters.length === 0) return base;

	let totalMonsters = 0;
	let totalCr = 0;
	let totalXp = 0;
	let maxEnemyLevel = 0;
	let minEnemyLevel: number | null = null;
	let activeEntryCount = 0;
	let underleveledEntryCount = 0;
	const overleveled: string[] = [];
	const underleveled: string[] = [];

	for (const item of params.monsters) {
		const qty = Math.min(MAX_MONSTER_COUNT, Math.max(0, Math.trunc(item.count || 0)));
		if (qty <= 0) continue;

		const rawCr = item.monster?.header?.cr ?? item.monster?.cr_value;
		const cr =
			typeof item.monster?.cr_value === 'number' && Number.isFinite(item.monster.cr_value)
				? Math.max(0, item.monster.cr_value)
				: parseCrNumeric(item.monster?.header?.cr);
		const rawXp =
			typeof item.monster?.xp_value === 'number' &&
			Number.isFinite(item.monster.xp_value) &&
			item.monster.xp_value > 0
				? item.monster.xp_value
				: item.monster?.header?.xp;
		const xp = parseXpValue(rawXp, rawCr);

		const rawLevel = item.monster?.header?.level;
		const hasExplicitLevel =
			rawLevel !== null && rawLevel !== undefined && String(rawLevel).trim() !== '';
		const lvl = hasExplicitLevel ? parseCrNumeric(rawLevel) : cr;

		activeEntryCount += 1;
		totalMonsters += qty;
		totalCr += cr * qty;
		totalXp += xp * qty;

		if (lvl > maxEnemyLevel) maxEnemyLevel = lvl;
		if (minEnemyLevel === null || lvl < minEnemyLevel) minEnemyLevel = lvl;

		const label = item.custom_name?.trim() || item.monster?.name || `Monster #${item.monster_id}`;
		const displayLabel = `${label} (Lv ${round2(lvl)})`;
		if (lvl > effectiveApl + MAX_ENEMY_LEVEL_ABOVE_APL) {
			if (!overleveled.includes(displayLabel)) {
				overleveled.push(displayLabel);
			}
		} else if (lvl < effectiveApl - MIN_ENEMY_LEVEL_BELOW_APL) {
			underleveledEntryCount += 1;
			if (!underleveled.includes(displayLabel)) {
				underleveled.push(displayLabel);
			}
		}
	}

	if (totalMonsters === 0) return base;

	const roundedTotalCr = round2(totalCr);
	const encounterScoreRaw = totalCr / ENCOUNTER_CR_DIVISOR;
	const encounterScore = round2(encounterScoreRaw);
	const aplDelta = round2(encounterScoreRaw - effectiveApl);
	const isBalanced =
		totalMonsters > 0 &&
		encounterScoreRaw <= effectiveApl + MAX_BALANCED_APL_DELTA &&
		overleveled.length === 0;

	let difficulty: EncounterDifficulty['difficulty'];
	if (totalMonsters === 0 || totalCr <= 0) {
		difficulty = 'trivial';
	} else if (encounterScoreRaw > thresholdData.deadlyScore || overleveled.length > 0) {
		difficulty = 'deadly';
	} else if (encounterScoreRaw > thresholdData.hardScore) {
		difficulty = 'hard';
	} else if (encounterScoreRaw >= thresholdData.moderateScore) {
		difficulty = 'moderate';
	} else if (encounterScoreRaw >= thresholdData.easyScore) {
		difficulty = 'easy';
	} else {
		difficulty = 'trivial';
	}

	const warnings: string[] = [];
	if (overleveled.length > 0) {
		warnings.push(
			`Enemy level exceeds APL + ${MAX_ENEMY_LEVEL_ABOVE_APL} cap: ${overleveled.join(', ')}.`
		);
	}
	if (encounterScoreRaw > effectiveApl + MAX_BALANCED_APL_DELTA) {
		warnings.push(
			`Encounter score (${encounterScore}) exceeds adjusted APL (${roundedEffectiveApl}) by more than ${MAX_BALANCED_APL_DELTA}.`
		);
	}
	if (
		underleveled.length > 0 &&
		totalMonsters > 0 &&
		activeEntryCount > 0 &&
		underleveledEntryCount === activeEntryCount
	) {
		warnings.push(
			"All enemies are significantly below the party's APL and may offer little challenge."
		);
	}

	return {
		...base,
		total_monsters: totalMonsters,
		total_cr: roundedTotalCr,
		encounter_score: encounterScore,
		effective_cr: encounterScore,
		apl_delta: aplDelta,
		is_balanced: isBalanced,
		max_enemy_level: round2(maxEnemyLevel),
		min_enemy_level: minEnemyLevel !== null ? round2(minEnemyLevel) : 0,
		overleveled_enemies: overleveled,
		underleveled_enemies: underleveled,
		warnings,
		total_xp: totalXp,
		xp_per_player: count > 0 ? Math.floor(totalXp / count) : 0,
		difficulty
	};
}

export interface PartyCharacterCombatInput {
	id: string;
	name: string;
	level: number;
	max_hp?: number | null;
	max_mp?: number | null;
	init_bonus?: string | null;
	init_die?: string | null;
	agi?: number | null;
}

export function buildPartyCharacters(params: {
	playerCount: number;
	playerLevels: number[];
	partyLevel?: number;
	campaignCharacters?: PartyCharacterCombatInput[];
	userCharacters?: PartyCharacterCombatInput[];
}): PartyCharacterCombatInput[] {
	const count = Math.max(1, Math.trunc(params.playerCount || 4));
	const campaignChars = params.campaignCharacters ?? [];
	const userChars = params.userCharacters ?? [];

	const sourceChars = campaignChars.length > 0 ? campaignChars : userChars.slice(0, count);
	const result: PartyCharacterCombatInput[] = [];
	const seenIds = new Set<string>();

	for (const char of sourceChars) {
		if (seenIds.has(char.id)) continue;
		seenIds.add(char.id);
		result.push(char);
	}

	for (let idx = result.length; idx < count; idx += 1) {
		const level = params.playerLevels[idx] ?? params.partyLevel ?? 1;
		const id = `player-${idx + 1}`;
		if (seenIds.has(id)) continue;
		seenIds.add(id);
		result.push({
			id,
			name: `Player ${idx + 1}`,
			level: Math.max(1, Math.trunc(level)),
			max_hp: 24,
			max_mp: 10,
			init_bonus: `d${DEFAULT_INIT_DIE}`
		});
	}

	return result;
}

export function sortCombatantsByInitiative(
	combatants: CombatantInstance[],
	options: { coinFlip?: boolean } = {}
): CombatantInstance[] {
	const decorated = combatants.map((item) => ({
		item,
		tieKey: options.coinFlip ? Math.random() : 0
	}));
	decorated.sort((a, b) => {
		const initDiff =
			(a.item.initiative ?? DEFAULT_INIT_DIE) - (b.item.initiative ?? DEFAULT_INIT_DIE);
		if (initDiff !== 0) return initDiff;
		const agiDiff = (b.item.agi ?? 0) - (a.item.agi ?? 0);
		if (agiDiff !== 0) return agiDiff;
		if (options.coinFlip) {
			const coinDiff = a.tieKey - b.tieKey;
			if (coinDiff !== 0) return coinDiff;
		}
		return a.item.name.localeCompare(b.item.name);
	});
	return decorated.map((entry) => entry.item);
}

export function syncCombatantsWithPartyAndRoster(
	existingCombatants: CombatantInstance[],
	roster: EncounterMonsterItem[],
	partyCharacters: PartyCharacterCombatInput[],
	options: { rollInitiative?: boolean; groupInitiative?: boolean; preserveExisting?: boolean } = {}
): CombatantInstance[] {
	const fresh = buildCombatantsFromRoster(roster, partyCharacters, {
		rollInitiative: options.rollInitiative ?? false,
		groupInitiative: options.groupInitiative ?? false
	});
	if (!options.preserveExisting || existingCombatants.length === 0) {
		return fresh;
	}

	const existingById = new Map(existingCombatants.map((c) => [c.instance_id, c]));
	const freshIds = new Set(fresh.map((c) => c.instance_id));

	const merged = fresh.map((item) => {
		const prev = existingById.get(item.instance_id);
		if (!prev) return item;
		return {
			...item,
			initiative: options.rollInitiative ? item.initiative : prev.initiative,
			hp_current: Math.min(item.hp_max, prev.hp_current),
			mp_current: Math.min(item.mp_max, prev.mp_current),
			conditions: [...prev.conditions],
			notes: prev.notes || item.notes,
			is_defeated: prev.is_defeated
		};
	});

	const customCombatants = existingCombatants.filter(
		(c) =>
			(c.instance_id.startsWith('custom-') || c.type === 'custom') && !freshIds.has(c.instance_id)
	);

	return sortCombatantsByInitiative([...merged, ...customCombatants]);
}

export function buildCombatantsFromRoster(
	roster: EncounterMonsterItem[],
	partyCharacters: PartyCharacterCombatInput[] = [],
	options: {
		rollInitiative?: boolean;
		groupInitiative?: boolean;
		rollFn?: (sides: number) => number;
	} = {}
): CombatantInstance[] {
	const rollInitiative = options.rollInitiative ?? false;
	const combatants: CombatantInstance[] = [];

	for (const char of partyCharacters) {
		const dieSides = parseInitDie(char.init_die ?? char.init_bonus, DEFAULT_INIT_DIE);
		const initVal = rollInitDie(dieSides, {
			rollInitiative,
			rollFn: options.rollFn
		});
		const agiScore = char.agi ?? 0;
		const hpMax = char.max_hp && char.max_hp > 0 ? char.max_hp : 24;
		const mpMax = char.max_mp !== null && char.max_mp !== undefined ? Math.max(0, char.max_mp) : 10;

		combatants.push({
			instance_id: `character-${char.id}`,
			type: 'character',
			ref_id: char.id,
			name: char.name,
			level: char.level,
			initiative: initVal,
			init_die: `d${dieSides}`,
			init_modifier: 0,
			agi: agiScore,
			hp_current: hpMax,
			hp_max: hpMax,
			mp_current: mpMax,
			mp_max: mpMax,
			conditions: [],
			notes: '',
			is_defeated: false
		});
	}

	const activeMonsterEntries = roster.filter(
		(item) => Math.max(0, Math.trunc(item.count || 0)) > 0 && Boolean(item.monster)
	);

	let groupMonsterInit: number | null = null;
	if (options.groupInitiative && activeMonsterEntries.length > 0) {
		const largestDie = Math.max(
			...activeMonsterEntries.map((item) =>
				parseInitDie(item.monster?.header?.init, DEFAULT_INIT_DIE)
			)
		);
		groupMonsterInit = rollInitDie(largestDie, {
			rollInitiative,
			rollFn: options.rollFn
		});
	}

	for (const item of activeMonsterEntries) {
		const qty = Math.max(0, Math.trunc(item.count || 0));
		const monster = item.monster!;
		const header = monster.header ?? {};
		const def = monster.defence ?? {};
		const baseName = item.custom_name?.trim() || monster.name;
		const hpMax = Math.max(1, parseStatInt(header.hp, 10));
		const mpMax = Math.max(0, parseStatInt(header.mp, 0));
		const dieSides = parseInitDie(header.init, DEFAULT_INIT_DIE);
		const agiScore = extractAgiScore(monster.statistics?.attributes, 0);

		for (let idx = 1; idx <= qty; idx += 1) {
			const displayName = qty > 1 ? `${baseName} #${idx}` : baseName;
			const initVal =
				groupMonsterInit !== null
					? groupMonsterInit
					: rollInitDie(dieSides, {
							rollInitiative,
							rollFn: options.rollFn
						});
			combatants.push({
				instance_id: `monster-${monster.id}-${idx}`,
				type: 'monster',
				ref_id: monster.id,
				name: displayName,
				cr: header.cr ?? null,
				level: header.level ?? null,
				initiative: initVal,
				init_die: `d${dieSides}`,
				init_modifier: 0,
				agi: agiScore,
				hp_current: hpMax,
				hp_max: hpMax,
				mp_current: mpMax,
				mp_max: mpMax,
				defences: {
					ref: def.ref ?? null,
					fort: def.fort ?? null,
					will: def.will ?? null,
					dr: def.dr ?? null
				},
				conditions: [],
				notes: item.notes ?? '',
				is_defeated: false
			});
		}
	}

	return sortCombatantsByInitiative(combatants, {
		coinFlip: rollInitiative && !options.rollFn
	});
}

export function rollAllInitiatives(
	combatants: CombatantInstance[],
	rollFn?: (sides: number) => number,
	options: { groupInitiative?: boolean } = {}
): CombatantInstance[] {
	let groupMonsterInit: number | null = null;
	if (options.groupInitiative) {
		const monsterDice = combatants
			.filter((c) => c.type === 'monster' && !c.is_defeated)
			.map((c) => parseInitDie(c.init_die, DEFAULT_INIT_DIE));
		if (monsterDice.length > 0) {
			const largestDie = Math.max(...monsterDice);
			groupMonsterInit = rollInitDie(largestDie, { rollInitiative: true, rollFn });
		}
	}

	const updated = combatants.map((c) => {
		const dieSides = parseInitDie(c.init_die, DEFAULT_INIT_DIE);
		const initVal =
			options.groupInitiative && c.type === 'monster' && groupMonsterInit !== null
				? groupMonsterInit
				: rollInitDie(dieSides, { rollInitiative: true, rollFn });
		return {
			...c,
			init_die: `d${dieSides}`,
			initiative: initVal
		};
	});
	return sortCombatantsByInitiative(updated, { coinFlip: !rollFn });
}

export function applyCombatantDelta(
	combatant: CombatantInstance,
	delta: { hpDelta?: number; mpDelta?: number }
): CombatantInstance {
	let nextHp = combatant.hp_current;
	let nextMp = combatant.mp_current;

	if (delta.hpDelta !== undefined && Number.isFinite(delta.hpDelta)) {
		nextHp = Math.max(
			0,
			Math.min(combatant.hp_max, combatant.hp_current + Math.trunc(delta.hpDelta))
		);
	}
	if (delta.mpDelta !== undefined && Number.isFinite(delta.mpDelta)) {
		nextMp = Math.max(
			0,
			Math.min(combatant.mp_max, combatant.mp_current + Math.trunc(delta.mpDelta))
		);
	}

	return {
		...combatant,
		hp_current: nextHp,
		mp_current: nextMp,
		is_defeated: nextHp <= 0 ? true : combatant.is_defeated && nextHp <= 0
	};
}

export function resolveStatInput(currentValue: number, maxValue: number, rawInput: string): number {
	const cleaned = rawInput.trim().replace(/\s+/g, '');
	if (!cleaned || !/^[+-]?\d+(?:[+-]\d+)*$/.test(cleaned)) {
		return currentValue;
	}

	const isRelative = cleaned.startsWith('+') || cleaned.startsWith('-');
	const terms = cleaned.match(/[+-]?\d+/g);
	if (!terms) return currentValue;

	const sum = terms.reduce((acc, term) => acc + Number.parseInt(term, 10), 0);
	const rawResult = isRelative ? currentValue + sum : sum;
	return Math.max(0, Math.min(Math.max(0, maxValue), rawResult));
}

export function advanceTurn(
	state: EncounterStateData,
	direction: 1 | -1 = 1
): Pick<EncounterStateData, 'round_number' | 'active_turn_index'> {
	const count = state.combatants.length;
	if (count === 0) {
		return { round_number: state.round_number, active_turn_index: 0 };
	}

	let nextTurn = state.active_turn_index + direction;
	let nextRound = state.round_number;

	if (nextTurn >= count) {
		nextTurn = 0;
		nextRound += 1;
	} else if (nextTurn < 0) {
		if (nextRound > 1) {
			nextRound -= 1;
			nextTurn = count - 1;
		} else {
			nextTurn = 0;
		}
	}

	return {
		round_number: nextRound,
		active_turn_index: nextTurn
	};
}

export type TrackerLaunchStrategy = 'already_active' | 'local_only' | 'save_and_start_cloud';

export function resolveTrackerLaunchStrategy(params: {
	combatantCount: number;
	status: EncounterStateData['status'];
	isAuthenticated: boolean;
	isOffline: boolean;
}): TrackerLaunchStrategy {
	if (params.combatantCount > 0 && params.status !== 'building') {
		return 'already_active';
	}
	if (!params.isAuthenticated || params.isOffline) {
		return 'local_only';
	}
	return 'save_and_start_cloud';
}

export function shouldAbortAfterAsyncTrackerStep(params: {
	aborted: boolean;
	sameAccount: boolean;
	selectionChanged: boolean;
	localEditChanged: boolean;
	encounterIdMismatch?: boolean;
}): boolean {
	return (
		params.aborted ||
		!params.sameAccount ||
		params.selectionChanged ||
		params.localEditChanged ||
		Boolean(params.encounterIdMismatch)
	);
}

// --- API Helpers ---

export async function calculateEncounterApi(
	params: {
		player_count: number;
		player_levels: number[];
		monsters: EncounterMonsterItem[];
	},
	signal?: AbortSignal
): Promise<EncounterDifficulty> {
	if (params.monsters.length === 0) {
		return createEmptyDifficulty(params.player_count, params.player_levels);
	}
	const res = await authFetch('/v1/api/encounters/calculate', {
		method: 'POST',
		signal,
		body: JSON.stringify({
			player_count: params.player_count,
			player_levels: params.player_levels,
			monsters: params.monsters.map((item) => ({
				monster_id: item.monster_id,
				count: item.count,
				name: item.monster?.name,
				header: item.monster?.header
			}))
		})
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to calculate encounter difficulty.'
		);
	}
	return payload as EncounterDifficulty;
}

const BUILDER_MONSTERS_CACHE_TTL_MS = 2 * 60 * 1000;
const builderMonstersCache = new QueryCache<{ count: number; results: BuilderMonsterEntry[] }>({
	ttlMs: BUILDER_MONSTERS_CACHE_TTL_MS,
	maxEntries: 60
});

export function clearBuilderMonstersCache(): void {
	builderMonstersCache.clear();
}

export function invalidateCampaignBuilderMonsters(campaignId?: string | null): void {
	if (!campaignId) {
		builderMonstersCache.deleteWhere((key) => key.includes('campaign_id='));
		return;
	}
	const encoded = `campaign_id=${encodeURIComponent(campaignId)}`;
	builderMonstersCache.deleteWhere((key) => key.includes(encoded));
}

onAuthStateCleared(() => {
	invalidateCampaignBuilderMonsters();
});

export async function fetchBooks(
	signalOrOptions?: AbortSignal | CompendiumFetchOptions
): Promise<BookSource[]> {
	const books = await fetchCompendiumBooks(signalOrOptions);
	return books.map((book) => ({
		uuid: book.uuid,
		name: book.name,
		created_at: book.created_at ?? null,
		last_updated: book.last_updated ?? null
	}));
}

export function fetchBuilderMonsters(
	params: {
		campaign_id?: string | null;
		source_id?: string | null;
		query?: string;
		cr?: string;
		monster_type?: string;
		size?: string;
		alignment?: string;
		level?: string;
		sort_by?: string;
		sort_order?: 'asc' | 'desc';
		limit?: number;
		offset?: number;
		bypassCache?: boolean;
		fetch?: typeof fetch;
	},
	signal?: AbortSignal
): Promise<{ count: number; results: BuilderMonsterEntry[] }> {
	const search = new URLSearchParams();
	if (params.campaign_id) search.set('campaign_id', params.campaign_id);
	if (params.source_id) search.set('source_id', params.source_id);
	if (params.query?.trim()) search.set('query', params.query.trim());
	if (params.cr?.trim()) search.set('cr', params.cr.trim());
	if (params.monster_type?.trim()) search.set('monster_type', params.monster_type.trim());
	if (params.size?.trim()) search.set('size', params.size.trim());
	if (params.alignment?.trim()) search.set('alignment', params.alignment.trim());
	if (params.level?.trim()) search.set('level', params.level.trim());
	if (params.sort_by) search.set('sort_by', params.sort_by);
	if (params.sort_order) search.set('sort_order', params.sort_order);
	search.set('limit', String(params.limit ?? PAGE_SIZE));
	if (params.offset && params.offset > 0) search.set('offset', String(params.offset));

	const url = `/v1/api/encounters/monsters?${search.toString()}`;
	return builderMonstersCache.getOrFetch(
		url,
		async (innerSignal) => {
			const res = await authFetch(url, { signal: innerSignal }, params.fetch);
			if (!res.ok) {
				const payload = await res.json().catch(() => ({}));
				throw new Error(
					payload?.detail ? String(payload.detail) : 'Failed to load bestiary monsters.'
				);
			}
			return (await res.json()) as { count: number; results: BuilderMonsterEntry[] };
		},
		{ signal, bypassCache: params.bypassCache }
	);
}

export async function fetchEncounters(
	campaignId?: string | null,
	signal?: AbortSignal
): Promise<EncounterRecord[]> {
	const search = new URLSearchParams();
	if (campaignId) search.set('campaign_id', campaignId);
	const qs = search.toString();
	const res = await authFetch(qs ? `/v1/api/encounters?${qs}` : '/v1/api/encounters', { signal });
	if (!res.ok) return [];
	const data = (await res.json()) as { count: number; results: EncounterRecord[] };
	return data.results ?? [];
}

export async function fetchEncounterById(
	encounterId: string,
	signal?: AbortSignal
): Promise<EncounterRecord> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}`, { signal });
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Encounter not found.');
	}
	return payload as EncounterRecord;
}

export async function createEncounterApi(
	data: {
		name: string;
		summary?: string;
		player_count: number;
		player_levels: number[];
		campaign_id?: string | null;
		monsters: {
			monster_id: number;
			count: number;
			custom_name?: string | null;
			notes?: string | null;
		}[];
	},
	signal?: AbortSignal
): Promise<EncounterRecord> {
	const res = await authFetch('/v1/api/encounters', {
		method: 'POST',
		signal,
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to create encounter.');
	}
	return payload as EncounterRecord;
}

const encounterStateWriteQueues = new Map<string, Promise<unknown>>();

function enqueueEncounterStateWrite<T>(encounterId: string, task: () => Promise<T>): Promise<T> {
	const prev = encounterStateWriteQueues.get(encounterId);
	const next = prev ? prev.then(task) : task();
	const tracked = next
		.catch(() => undefined)
		.finally(() => {
			if (encounterStateWriteQueues.get(encounterId) === tracked) {
				encounterStateWriteQueues.delete(encounterId);
			}
		});
	encounterStateWriteQueues.set(encounterId, tracked);
	return next;
}

export async function updateEncounterApi(
	encounterId: string,
	data: {
		name?: string;
		summary?: string;
		player_count?: number;
		player_levels?: number[];
		monsters?: {
			monster_id: number;
			count: number;
			custom_name?: string | null;
			notes?: string | null;
		}[];
		state?: Partial<EncounterStateData>;
	},
	signal?: AbortSignal
): Promise<EncounterRecord> {
	const run = async () => {
		const res = await authFetch(`/v1/api/encounters/${encounterId}`, {
			method: 'PUT',
			signal,
			body: JSON.stringify(data)
		});
		const payload = await res.json().catch(() => ({}));
		if (!res.ok) {
			throw new Error(payload?.detail ? String(payload.detail) : 'Failed to save encounter.');
		}
		return payload as EncounterRecord;
	};
	return data.state ? enqueueEncounterStateWrite(encounterId, run) : run();
}

export async function deleteEncounterApi(encounterId: string, signal?: AbortSignal): Promise<void> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}`, {
		method: 'DELETE',
		signal
	});
	if (!res.ok) {
		const payload = await res.json().catch(() => ({}));
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to delete encounter.');
	}
}

export async function startEncounterStateApi(
	encounterId: string,
	options: {
		include_campaign_characters?: boolean;
		roll_initiative?: boolean;
		group_initiative?: boolean;
		revision?: number;
	} = {},
	signal?: AbortSignal
): Promise<EncounterStateData> {
	return enqueueEncounterStateWrite(encounterId, async () => {
		const bodyPayload: Record<string, unknown> = {
			include_campaign_characters: options.include_campaign_characters ?? true,
			roll_initiative: options.roll_initiative ?? false,
			group_initiative: options.group_initiative ?? false
		};
		if (options.revision !== undefined) {
			bodyPayload.revision = options.revision;
		}
		const res = await authFetch(`/v1/api/encounters/${encounterId}/state/start`, {
			method: 'POST',
			signal,
			body: JSON.stringify(bodyPayload)
		});
		const payload = await res.json().catch(() => ({}));
		if (!res.ok) {
			throw new Error(
				payload?.detail ? String(payload.detail) : 'Failed to start encounter state.'
			);
		}
		return payload as EncounterStateData;
	});
}

export async function updateEncounterStateApi(
	encounterId: string,
	state: Partial<EncounterStateData>,
	signal?: AbortSignal
): Promise<EncounterStateData> {
	return enqueueEncounterStateWrite(encounterId, async () => {
		const res = await authFetch(`/v1/api/encounters/${encounterId}/state`, {
			method: 'PUT',
			signal,
			body: JSON.stringify(state)
		});
		const payload = await res.json().catch(() => ({}));
		if (!res.ok) {
			throw new Error(payload?.detail ? String(payload.detail) : 'Failed to update combat state.');
		}
		return payload as EncounterStateData;
	});
}
