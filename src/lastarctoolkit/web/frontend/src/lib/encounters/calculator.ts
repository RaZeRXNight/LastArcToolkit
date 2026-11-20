import { authFetch } from '#lib/auth/client.svelte.js';
import type {
	BookSource,
	BuilderMonsterEntry,
	CombatantInstance,
	DifficultyTier,
	EncounterDifficulty,
	EncounterMonsterItem,
	EncounterRecord,
	EncounterStateData
} from './types.js';

export const STANDARD_PARTY_SIZE = 4;
export const ENCOUNTER_CR_DIVISOR = 3.0;
export const MAX_BALANCED_APL_DELTA = 3.0;
export const MAX_ENEMY_LEVEL_ABOVE_APL = 5.0;
export const MIN_ENEMY_LEVEL_BELOW_APL = 3.0;
export const XP_PER_CR = 200;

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

const INT_PATTERN = /[-+]?\d+/;

function round2(value: number): number {
	return Math.round((value + Number.EPSILON) * 100) / 100;
}

export function parseCrValue(cr: string | number | null | undefined): number {
	if (cr === null || cr === undefined) return 0.0;
	if (typeof cr === 'number') return Number.isFinite(cr) ? cr : 0.0;
	const text = String(cr).trim();
	if (!text) return 0.0;
	if (text.includes('/')) {
		const [numPart, denPart] = text.split('/', 2);
		const num = Number.parseFloat(numPart.trim());
		const den = Number.parseFloat(denPart.trim());
		if (Number.isFinite(num) && Number.isFinite(den) && den !== 0) {
			return num / den;
		}
		return 0.0;
	}
	const parsed = Number.parseFloat(text);
	if (Number.isFinite(parsed)) return parsed;
	const match = INT_PATTERN.exec(text);
	return match ? Number.parseFloat(match[0]) : 0.0;
}

export function parseXpValue(
	xp: string | number | null | undefined,
	cr?: string | number | null
): number {
	if (typeof xp === 'number' && Number.isFinite(xp)) {
		return Math.max(0, Math.trunc(xp));
	}
	if (typeof xp === 'string' && xp.trim()) {
		const cleaned = xp.replace(/,/g, '').trim();
		const match = INT_PATTERN.exec(cleaned);
		if (match) {
			return Math.max(0, Number.parseInt(match[0], 10));
		}
	}
	if (cr !== null && cr !== undefined) {
		const crKey = String(cr).trim();
		if (crKey in CR_XP_TABLE) {
			return CR_XP_TABLE[crKey];
		}
		const numericCr = parseCrValue(cr);
		if (numericCr > 0) {
			const roundedKey = String(Math.round(numericCr));
			if (roundedKey in CR_XP_TABLE) {
				return CR_XP_TABLE[roundedKey];
			}
			return Math.round(numericCr * XP_PER_CR);
		}
	}
	return 0;
}

export function parseStatInt(
	raw: string | number | null | undefined,
	defaultValue: number = 0
): number {
	if (raw === null || raw === undefined) return defaultValue;
	if (typeof raw === 'number' && Number.isFinite(raw)) return Math.trunc(raw);
	const match = INT_PATTERN.exec(String(raw));
	return match ? Number.parseInt(match[0], 10) : defaultValue;
}

export interface MonsterCountInput {
	name?: string;
	cr?: string | number | null;
	xp?: string | number | null;
	level?: string | number | null;
	header?: {
		cr?: string;
		xp?: string;
		level?: string;
	};
	monster?: BuilderMonsterEntry;
	count: number;
}

export function calculateEncounterDifficulty(
	monstersWithCounts: MonsterCountInput[],
	options: {
		playerCount?: number;
		playerLevels?: number[];
	} = {}
): EncounterDifficulty {
	const resolvedCount = Math.max(1, Math.trunc(options.playerCount || STANDARD_PARTY_SIZE));
	let levels = (options.playerLevels ?? [])
		.filter((lv) => lv !== null && lv !== undefined && Number.isFinite(Number(lv)))
		.map((lv) => Math.max(1, Math.trunc(Number(lv))));

	if (levels.length === 0) {
		levels = Array.from({ length: resolvedCount }, () => 1);
	} else if (levels.length < resolvedCount) {
		const lastLevel = levels[levels.length - 1];
		while (levels.length < resolvedCount) {
			levels.push(lastLevel);
		}
	} else if (levels.length > resolvedCount) {
		levels = levels.slice(0, resolvedCount);
	}

	const baseApl = levels.reduce((sum, lv) => sum + lv, 0) / levels.length;
	const partySizeAdjustment = resolvedCount - STANDARD_PARTY_SIZE;
	const effectiveApl = baseApl + partySizeAdjustment;

	let totalMonsters = 0;
	let totalXp = 0;
	let totalCr = 0.0;
	let maxEnemyLevel = 0.0;
	let minEnemyLevel: number | null = null;
	const overleveledEnemies: string[] = [];
	const underleveledEnemies: string[] = [];
	const distinctActiveNames = new Set<string>();

	for (const entry of monstersWithCounts) {
		const qty = Math.max(0, Math.trunc(entry.count || 0));
		if (qty <= 0) continue;

		const sourceMonster = entry.monster ?? entry;
		const header = sourceMonster.header ?? {};
		const mName = String(sourceMonster.name ?? entry.name ?? 'Unknown');
		const mCrRaw =
			('cr' in sourceMonster ? sourceMonster.cr : undefined) ?? header.cr ?? entry.cr ?? null;
		const mXpRaw =
			('xp' in sourceMonster ? sourceMonster.xp : undefined) ?? header.xp ?? entry.xp ?? null;
		const mLevelRaw =
			('level' in sourceMonster ? sourceMonster.level : undefined) ??
			header.level ??
			entry.level ??
			null;

		const mCr = parseCrValue(mCrRaw);
		const mXp = parseXpValue(mXpRaw, mCrRaw);
		const mLevel =
			mLevelRaw !== null && mLevelRaw !== undefined && String(mLevelRaw).trim() !== ''
				? parseCrValue(mLevelRaw)
				: mCr;

		distinctActiveNames.add(mName);
		totalMonsters += qty;
		totalCr += mCr * qty;
		totalXp += mXp * qty;

		if (mLevel > maxEnemyLevel) {
			maxEnemyLevel = mLevel;
		}
		if (minEnemyLevel === null || mLevel < minEnemyLevel) {
			minEnemyLevel = mLevel;
		}

		if (mLevel > effectiveApl + MAX_ENEMY_LEVEL_ABOVE_APL) {
			if (!overleveledEnemies.includes(mName)) {
				overleveledEnemies.push(mName);
			}
		} else if (mLevel < effectiveApl - MIN_ENEMY_LEVEL_BELOW_APL) {
			if (!underleveledEnemies.includes(mName)) {
				underleveledEnemies.push(mName);
			}
		}
	}

	const xpPerPlayer = resolvedCount > 0 ? Math.floor(totalXp / resolvedCount) : 0;
	const encounterScore = totalCr / ENCOUNTER_CR_DIVISOR;
	const aplDelta = encounterScore - effectiveApl;

	const easyScore = Math.max(0.25, effectiveApl - 1.0);
	const moderateScore = Math.max(0.5, effectiveApl);
	const hardScore = Math.max(1.0, effectiveApl + 1.5);
	const deadlyScore = Math.max(1.5, effectiveApl + MAX_BALANCED_APL_DELTA);

	let difficulty: DifficultyTier;
	if (totalMonsters === 0 || totalCr <= 0) {
		difficulty = 'trivial';
	} else if (encounterScore > deadlyScore || overleveledEnemies.length > 0) {
		difficulty = 'deadly';
	} else if (encounterScore > hardScore) {
		difficulty = 'hard';
	} else if (encounterScore >= moderateScore) {
		difficulty = 'moderate';
	} else if (encounterScore >= easyScore) {
		difficulty = 'easy';
	} else {
		difficulty = 'trivial';
	}

	const warnings: string[] = [];
	if (overleveledEnemies.length > 0) {
		warnings.push(
			`Enemy level exceeds APL + ${Math.trunc(MAX_ENEMY_LEVEL_ABOVE_APL)} cap: ${overleveledEnemies.join(', ')}.`
		);
	}
	if (encounterScore > effectiveApl + MAX_BALANCED_APL_DELTA) {
		warnings.push(
			`Encounter score (${round2(encounterScore)}) exceeds adjusted APL (${round2(effectiveApl)}) by more than ${Math.trunc(MAX_BALANCED_APL_DELTA)}.`
		);
	}
	if (
		underleveledEnemies.length > 0 &&
		totalMonsters > 0 &&
		underleveledEnemies.length === distinctActiveNames.size
	) {
		warnings.push(
			"All enemies are significantly below the party's APL and may offer little challenge."
		);
	}

	const crThresholds = {
		easy: round2(easyScore * ENCOUNTER_CR_DIVISOR),
		moderate: round2(moderateScore * ENCOUNTER_CR_DIVISOR),
		hard: round2(hardScore * ENCOUNTER_CR_DIVISOR),
		deadly: round2(deadlyScore * ENCOUNTER_CR_DIVISOR)
	};

	const thresholds = {
		easy: Math.round(crThresholds.easy * XP_PER_CR),
		moderate: Math.round(crThresholds.moderate * XP_PER_CR),
		hard: Math.round(crThresholds.hard * XP_PER_CR),
		deadly: Math.round(crThresholds.deadly * XP_PER_CR)
	};

	return {
		player_count: resolvedCount,
		player_levels: levels,
		average_party_level: round2(baseApl),
		party_size_adjustment: partySizeAdjustment,
		effective_apl: round2(effectiveApl),
		total_monsters: totalMonsters,
		total_cr: round2(totalCr),
		encounter_score: round2(encounterScore),
		effective_cr: round2(encounterScore),
		apl_delta: round2(aplDelta),
		max_balanced_score: round2(effectiveApl + MAX_BALANCED_APL_DELTA),
		is_balanced:
			totalMonsters > 0 &&
			encounterScore <= effectiveApl + MAX_BALANCED_APL_DELTA &&
			overleveledEnemies.length === 0,
		max_enemy_level: round2(maxEnemyLevel),
		min_enemy_level: minEnemyLevel !== null ? round2(minEnemyLevel) : 0.0,
		overleveled_enemies: overleveledEnemies,
		underleveled_enemies: underleveledEnemies,
		warnings,
		total_xp: totalXp,
		xp_per_player: xpPerPlayer,
		difficulty,
		cr_thresholds: crThresholds,
		thresholds
	};
}

export interface PartyCharacterCombatInput {
	id: string;
	name: string;
	level: number;
	max_hp?: number | null;
	max_mp?: number | null;
	init_bonus?: string | null;
}

export function sortCombatantsByInitiative(combatants: CombatantInstance[]): CombatantInstance[] {
	return [...combatants].sort((a, b) => {
		const initDiff = (b.initiative || 0) - (a.initiative || 0);
		if (initDiff !== 0) return initDiff;
		return b.name.localeCompare(a.name);
	});
}

export function buildCombatantsFromRoster(
	roster: EncounterMonsterItem[],
	partyCharacters: PartyCharacterCombatInput[] = [],
	options: { rollInitiative?: boolean; rollFn?: () => number } = {}
): CombatantInstance[] {
	const rollD20 = options.rollFn ?? (() => Math.floor(Math.random() * 20) + 1);
	const combatants: CombatantInstance[] = [];

	for (const char of partyCharacters) {
		const initMod = parseStatInt(char.init_bonus, 0);
		const initVal = options.rollInitiative ? rollD20() + initMod : 10 + initMod;
		const hpMax = char.max_hp && char.max_hp > 0 ? char.max_hp : 24;
		const mpMax = char.max_mp !== null && char.max_mp !== undefined ? Math.max(0, char.max_mp) : 10;

		combatants.push({
			instance_id: `character-${char.id}`,
			type: 'character',
			ref_id: char.id,
			name: char.name,
			level: char.level,
			initiative: initVal,
			init_modifier: initMod,
			hp_current: hpMax,
			hp_max: hpMax,
			mp_current: mpMax,
			mp_max: mpMax,
			conditions: [],
			notes: '',
			is_defeated: false
		});
	}

	for (const item of roster) {
		const qty = Math.max(0, Math.trunc(item.count || 0));
		if (qty <= 0 || !item.monster) continue;
		const monster = item.monster;
		const header = monster.header ?? {};
		const def = monster.defence ?? {};
		const baseName = item.custom_name?.trim() || monster.name;
		const hpMax = Math.max(1, parseStatInt(header.hp, 10));
		const mpMax = Math.max(0, parseStatInt(header.mp, 0));
		const initMod = parseStatInt(header.init, 0);

		for (let idx = 1; idx <= qty; idx += 1) {
			const displayName = qty > 1 ? `${baseName} #${idx}` : baseName;
			const initVal = options.rollInitiative ? rollD20() + initMod : 10 + initMod;
			combatants.push({
				instance_id: `monster-${monster.id}-${idx}`,
				type: 'monster',
				ref_id: monster.id,
				name: displayName,
				cr: header.cr ?? null,
				level: header.level ?? null,
				initiative: initVal,
				init_modifier: initMod,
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

	return sortCombatantsByInitiative(combatants);
}

export function rollAllInitiatives(
	combatants: CombatantInstance[],
	rollFn?: () => number
): CombatantInstance[] {
	const rollD20 = rollFn ?? (() => Math.floor(Math.random() * 20) + 1);
	const updated = combatants.map((c) => ({
		...c,
		initiative: rollD20() + (c.init_modifier || 0)
	}));
	return sortCombatantsByInitiative(updated);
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

// --- API Helpers ---

export async function fetchBooks(): Promise<BookSource[]> {
	const res = await authFetch('/v1/api/books');
	if (!res.ok) return [];
	const data = (await res.json()) as { count: number; results: BookSource[] };
	return data.results ?? [];
}

export async function fetchBuilderMonsters(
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
	search.set('limit', String(params.limit ?? 20));
	if (params.offset && params.offset > 0) search.set('offset', String(params.offset));

	const res = await authFetch(`/v1/api/encounters/monsters?${search.toString()}`, { signal });
	if (!res.ok) {
		const payload = await res.json().catch(() => ({}));
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to load bestiary monsters.');
	}
	return (await res.json()) as { count: number; results: BuilderMonsterEntry[] };
}

export async function fetchEncounters(campaignId?: string | null): Promise<EncounterRecord[]> {
	const search = new URLSearchParams();
	if (campaignId) search.set('campaign_id', campaignId);
	const qs = search.toString();
	const res = await authFetch(qs ? `/v1/api/encounters?${qs}` : '/v1/api/encounters');
	if (!res.ok) return [];
	const data = (await res.json()) as { count: number; results: EncounterRecord[] };
	return data.results ?? [];
}

export async function fetchEncounterById(encounterId: string): Promise<EncounterRecord> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}`);
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Encounter not found.');
	}
	return payload as EncounterRecord;
}

export async function createEncounterApi(data: {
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
}): Promise<EncounterRecord> {
	const res = await authFetch('/v1/api/encounters', {
		method: 'POST',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to create encounter.');
	}
	return payload as EncounterRecord;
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
	}
): Promise<EncounterRecord> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}`, {
		method: 'PUT',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to save encounter.');
	}
	return payload as EncounterRecord;
}

export async function deleteEncounterApi(encounterId: string): Promise<void> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}`, {
		method: 'DELETE'
	});
	if (!res.ok) {
		const payload = await res.json().catch(() => ({}));
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to delete encounter.');
	}
}

export async function startEncounterStateApi(
	encounterId: string,
	options: { include_campaign_characters?: boolean; roll_initiative?: boolean } = {}
): Promise<EncounterStateData> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}/state/start`, {
		method: 'POST',
		body: JSON.stringify({
			include_campaign_characters: options.include_campaign_characters ?? true,
			roll_initiative: options.roll_initiative ?? false
		})
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to start encounter state.');
	}
	return payload as EncounterStateData;
}

export async function updateEncounterStateApi(
	encounterId: string,
	state: Partial<EncounterStateData>
): Promise<EncounterStateData> {
	const res = await authFetch(`/v1/api/encounters/${encounterId}/state`, {
		method: 'PUT',
		body: JSON.stringify(state)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to update combat state.');
	}
	return payload as EncounterStateData;
}
