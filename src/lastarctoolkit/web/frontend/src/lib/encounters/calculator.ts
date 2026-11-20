import { authFetch } from '#lib/auth/client.svelte.js';
import type {
	BookSource,
	BuilderMonsterEntry,
	CombatantInstance,
	EncounterDifficulty,
	EncounterMonsterItem,
	EncounterRecord,
	EncounterStateData
} from './types.js';

const INT_PATTERN = /[-+]?\d+/;

export function parseStatInt(
	raw: string | number | null | undefined,
	defaultValue: number = 0
): number {
	if (raw === null || raw === undefined) return defaultValue;
	if (typeof raw === 'number' && Number.isFinite(raw)) return Math.trunc(raw);
	const match = INT_PATTERN.exec(String(raw));
	return match ? Number.parseInt(match[0], 10) : defaultValue;
}

export function createEmptyDifficulty(
	playerCount: number = 4,
	playerLevels: number[] = [1, 1, 1, 1]
): EncounterDifficulty {
	const count = Math.max(1, Math.trunc(playerCount || 4));
	const levels =
		playerLevels.length > 0 ? playerLevels.slice(0, count) : Array.from({ length: count }, () => 1);
	const avg = Math.round((levels.reduce((s, l) => s + l, 0) / levels.length) * 100) / 100;
	const adj = count - 4;
	const effectiveApl = Math.round((avg + adj) * 100) / 100;
	const maxBalancedScore = Math.round((effectiveApl + 3) * 100) / 100;

	const easyCr = Math.round(Math.max(0.25, effectiveApl - 1) * 3 * 100) / 100;
	const modCr = Math.round(Math.max(0.5, effectiveApl) * 3 * 100) / 100;
	const hardCr = Math.round(Math.max(1.0, effectiveApl + 1.5) * 3 * 100) / 100;
	const deadlyCr = Math.round(Math.max(1.5, effectiveApl + 3) * 3 * 100) / 100;

	return {
		player_count: count,
		player_levels: levels,
		average_party_level: avg,
		party_size_adjustment: adj,
		effective_apl: effectiveApl,
		total_monsters: 0,
		total_cr: 0,
		encounter_score: 0,
		effective_cr: 0,
		apl_delta: -effectiveApl,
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
		cr_thresholds: {
			easy: easyCr,
			moderate: modCr,
			hard: hardCr,
			deadly: deadlyCr
		},
		thresholds: {
			easy: Math.round(easyCr * 200),
			moderate: Math.round(modCr * 200),
			hard: Math.round(hardCr * 200),
			deadly: Math.round(deadlyCr * 200)
		}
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

export async function calculateEncounterApi(
	params: {
		player_count: number;
		player_levels: number[];
		monsters: EncounterMonsterItem[];
	},
	signal?: AbortSignal
): Promise<EncounterDifficulty> {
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
	if (!res.ok) {
		return createEmptyDifficulty(params.player_count, params.player_levels);
	}
	return (await res.json()) as EncounterDifficulty;
}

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
