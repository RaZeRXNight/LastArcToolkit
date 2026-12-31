import { authFetch, onAuthStateCleared } from '#lib/auth/client.svelte.js';
import { QueryCache } from '#lib/cache/queryCache.js';
import type {
	AeonAbilityEntry,
	AeonSpellTier,
	AeonStatRow,
	AeonTechnickTier,
	ClassLevelPerk,
	ClassRequirements,
	ClassTalentTree,
	DCEffect,
	NamedDescription,
	SkillAction
} from '#lib/compendium/types.js';

export type AttributeKey = 'str' | 'vit' | 'agi' | 'int' | 'mnd' | 'chr';
export type AttributeMethod = 'standard_array' | 'point_buy' | 'rolling' | 'manual';
export type DefenceKey = 'ref' | 'fort' | 'will';
export type CharacterOptionSection =
	| 'races'
	| 'classes'
	| 'skills'
	| 'technicks'
	| 'magick'
	| 'performances'
	| 'equipage'
	| 'aeons'
	| 'core'
	| 'deferred'
	| 'all';

export interface WeaponClassification {
	is_light: boolean;
	is_heavy: boolean;
	must_use_light_skill: boolean;
	can_be_thrown: boolean;
	can_use_one_handed_with_str: boolean;
	requires_str_15_for_1h: boolean;
	hands_required: 1 | 2;
	size_diff: number;
	allowed_skills: string[];
	light_bulk: number | null;
}

export type ShieldSizeClass = 'light' | 'standard' | 'heavy';

export interface ShieldClassification {
	size_class: ShieldSizeClass;
	size_label: string;
	size_diff: number;
	is_light: boolean;
	is_standard: boolean;
	is_heavy: boolean;
	must_use_light_skill: boolean;
	can_use_one_handed_with_str: boolean;
	requires_str_15_for_1h: boolean;
	allowed_skills: string[];
	bulk: number;
	bulk_label: string;
	hands_required: 1 | 2;
}

export interface ShieldSkillOption {
	skill_name: string;
	block_mod: number;
	trained: boolean;
}

export interface ShieldBlockSummary {
	size_class: ShieldSizeClass;
	size_label: string;
	bulk: number;
	bulk_label: string;
	hands_required: 1 | 2;
	proficient: boolean;
	proficiency_penalty: number;
	cumulative_block_penalty: number;
	shield_attack_bonus: number;
	effect_attack_bonus?: number;
	applied_shield_effects?: string[];
	skill_name: string;
	block_mod: number;
	allowed_skills: string[];
	skill_options: ShieldSkillOption[];
	must_use_light_skill: boolean;
	can_use_one_handed_with_str: boolean;
	requires_str_15_for_1h: boolean;
	consecutive_block_mods: [number, number, number];
}

export interface DualWieldSummary {
	tier: 0 | 1 | 2 | 3;
	technick_label: string | null;
	penalty: number;
}

export interface WeaponSkillOption {
	skill_name: string;
	attack_mod: number;
	trained: boolean;
}

export interface WeaponAttackSummary {
	skill_name: string;
	attack_mod: number;
	damage_mod: number;
	is_light: boolean;
	is_heavy: boolean;
	must_use_light_skill: boolean;
	can_be_thrown: boolean;
	can_use_one_handed_with_str: boolean;
	requires_str_15_for_1h: boolean;
	hands_required: 1 | 2;
	finesse_applied: boolean;
	allowed_skills: string[];
	skill_options: WeaponSkillOption[];
	effect_attack_bonus?: number;
	effect_damage_bonus?: number;
	applied_weapon_effects?: string[];
	dual_wield_applied?: boolean;
	dual_wield_penalty?: number;
	dual_wield_tier?: 0 | 1 | 2 | 3;
	dual_wield_technick?: string | null;
}

export interface UnarmedStrikeSummary {
	skill_name: string;
	attack_mod: number;
	damage_die: string;
	damage_mod: number;
	damage_type: string;
	brawler_tier: number;
	uses_agi: boolean;
	provokes_counterattack: boolean;
	applied_effects: string[];
}

export interface RaceRules {
	name: string | null;
	fixed_adjustments: Record<AttributeKey, number>;
	flexible_adjustment: number;
	attribute_caps: Record<AttributeKey, number>;
	size: 'Small' | 'Medium';
	base_speed: number;
	defence_bonuses: Record<DefenceKey, number>;
	has_elven_heritage: boolean;
	bonus_trained_skills: number;
	bonus_character_technicks: number;
	racial_class_skills: string[];
	skill_bonuses: Record<string, number>;
	known_languages: string[];
	special_senses: string;
	traits: NamedDescription[];
}

export interface RaceOption {
	id: number;
	source_id: string;
	name: string;
	metadata?: Record<string, string>;
	traits?: NamedDescription[];
	technicks?: string[];
	rules?: RaceRules;
}

export interface ClassRules {
	name: string | null;
	class_tier: 'base' | 'advanced';
	max_level: number;
	base_hp: number;
	hp_per_level: number;
	base_mp: number;
	mp_per_level: number;
	defence_bonuses: Record<DefenceKey, number>;
	init_die: number;
	starting_gold: number;
	base_trained_skills: number;
	class_skills: string[];
	starting_technicks: string[];
	bonus_technicks: string[];
	talent_trees: ClassTalentTree[];
	progression: ClassLevelPerk[];
	requirements?: ClassRequirements | null;
	class_features?: NamedDescription[];
	available_talent_trees?: string[];
}

export interface ClassOption {
	id: number;
	source_id: string;
	name: string;
	class_tier?: 'base' | 'advanced';
	description?: string;
	progression?: ClassLevelPerk[];
	class_skills?: {
		trained?: string;
		skills?: string[];
	};
	hit_points?: string;
	mana_points?: string;
	defence_bonuses?: string;
	initiative?: string;
	starting_technicks?: string[];
	bonus_technicks?: string[];
	talent_trees?: ClassTalentTree[];
	starting_gold?: string;
	requirements?: ClassRequirements | null;
	class_features?: NamedDescription[];
	available_talent_trees?: string[];
	rules?: ClassRules;
}

export interface AeonOption {
	id: number;
	source_id: string;
	name: string;
	title?: string | null;
	category?: 'primal' | 'special_summon' | string;
	affinity?: string | null;
	idol_name?: string | null;
	idol_availability?: string | null;
	idol_description?: string | null;
	summon_cost?: string | null;
	description?: string;
	speed?: string;
	size?: string;
	spells?: AeonSpellTier[];
	technicks?: AeonTechnickTier[];
	abilities?: AeonAbilityEntry[];
	stat_progression?: AeonStatRow[];
	table_notes?: string[];
}

export interface SkillOption {
	name: string;
	attribute: string;
	trained_only: boolean;
	armour_check_penalty: boolean;
	classes?: string[];
	description: string;
	actions?: SkillAction[];
	additional?: string;
	time?: string;
	retry?: string;
}

export interface TechnickOption {
	id: number;
	source_id: string;
	name: string;
	description?: string;
	prerequisites?: string[];
	special?: string;
}

export interface MagickOption {
	id: number;
	source_id: string;
	name: string;
	school?: string;
	mp_cost?: number;
	description?: string;
	time?: string;
	target?: string;
	check?: string;
	dc_effects?: DCEffect[];
	special?: string;
}

export interface PerformanceOption {
	id: number;
	source_id: string;
	name: string;
	description?: string;
	check?: string;
	dc_effects?: DCEffect[];
	special?: string;
}

export interface EquipageOption {
	id: number;
	source_id: string;
	name: string;
	category: string;
	cost?: string;
	cost_value: number;
	availability?: string;
	description?: string;
	crafting?: string | null;
	cursed_item?: string | null;
	bulk?: string | null;
	magicks?: string[];
	performances?: string[];
	damage?: string;
	damage_type?: string;
	attack_bonus?: string;
	size?: string;
	reflex_bonus?: string;
	max_agility_bonus?: string;
	armour_check_penalty?: string;
	damage_reduction?: string;
	slot?: string;
	effect?: string;
	fields_of_study?: string;
	[key: string]: unknown;
}

export interface CharacterBuilderOptions {
	races: RaceOption[];
	classes: ClassOption[];
	skills: SkillOption[];
	technicks: TechnickOption[];
	magick: MagickOption[];
	performances: PerformanceOption[];
	equipage: EquipageOption[];
	aeons?: AeonOption[];
}

export interface CharacterEquipmentItem {
	id?: number;
	source_id?: string;
	name: string;
	category: string;
	cost?: string;
	cost_value: number;
	availability?: string;
	bulk?: string | null;
	bulk_value: number;
	quantity: number;
	equipped: boolean;
	description?: string;
	damage?: string;
	damage_type?: string;
	attack_bonus?: string;
	size?: string;
	reflex_bonus?: string;
	max_agility_bonus?: string;
	armour_check_penalty?: string;
	damage_reduction?: string;
	slot?: string;
	effect?: string;
	fields_of_study?: string;
	magicks?: string[];
	performances?: string[];
}

export interface CharacterBioData {
	ethos: string;
	gender: string;
	age: string;
	height: string;
	weight: string;
	eye_colour: string;
	skin_colour: string;
	hair_colour: string;
	deity: string;
	background: string;
	notes: string;
	languages: string[];
	bonus_language_slots?: number;
}

export type FeatureUseReset = 'encounter' | 'day' | 'custom';

export interface CharacterFeatureUseState {
	used: number;
	max: number;
	reset: FeatureUseReset;
}

export interface ActiveAeonState {
	name: string;
	hp_current: number;
	mp_current: number;
	turns_remaining: number | null;
	summoned: boolean;
}

export interface CharacterPlayState {
	hp_current: number;
	mp_current: number;
	break_gauge: number;
	hero_points_current: number;
	second_wind_used: number;
	gold_current: number;
	xp_current: number;
	active_effect_ids?: string[];
	dual_wielding?: boolean;
	feature_uses?: Record<string, CharacterFeatureUseState>;
	pinned_features?: string[];
	active_aeon?: ActiveAeonState | null;
}

export interface CharacterXpProgression {
	xp_current: number;
	current_level_xp: number;
	next_level: number | null;
	next_level_xp: number | null;
	xp_to_next_level: number;
	progress_percent: number;
	can_level_up: boolean;
	eligible_level: number;
	levels_available: number;
	is_max_level: boolean;
}

export interface RolledAttributePair {
	base: number;
	first: number;
	second: number;
}

export interface CharacterClassEntry {
	class_id: number | null;
	class_name: string | null;
	level: number;
	starting_technick_choice?: string | null;
	talent_tree?: string | null;
}

export interface ComputedClassSummary {
	class_id: number | null;
	class_name: string | null;
	class_tier?: 'base' | 'advanced';
	max_level?: number;
	level: number;
	is_starting: boolean;
	talent_slots: number;
	talents_selected: number;
	selected_talent_tree: string | null;
	bonus_technick_slots: number;
	starting_technick_choice: string | null;
	available_starting_technicks: string[];
	bonus_technicks_pool: string[];
}

export interface ComputedClassTalentBudget {
	class_id: number | null;
	class_name: string | null;
	level: number;
	slots_total: number;
	selected_count: number;
	selected_talent_tree: string | null;
	used_talent_trees: string[];
	assigned_talents?: string[];
}

export interface CharacterBuildData {
	name: string;
	level: number;
	race_id: number | null;
	race_name: string | null;
	class_id: number | null;
	class_name: string | null;
	classes: CharacterClassEntry[];
	attribute_method: AttributeMethod;
	base_attributes: Record<AttributeKey, number>;
	rolled_pairs: RolledAttributePair[];
	rolled_pool: number[];
	racial_attribute_choice: AttributeKey;
	elven_heritage_defence: DefenceKey;
	level_attribute_increases: Record<string, AttributeKey[]>;
	trained_skills: string[];
	focused_skills: string[];
	character_technicks: string[];
	class_bonus_technicks: string[];
	talents: string[];
	equipment: CharacterEquipmentItem[];
	starting_gold_override: number | null;
	allow_uncommon_gear: boolean;
	spells: string[];
	performances: string[];
	aeons?: string[];
	bonus_languages: string[];
	bio: CharacterBioData;
	misc_modifiers: {
		hp: number;
		mp: number;
		ref: number;
		fort: number;
		will: number;
		break_threshold: number;
	};
	enabled_source_ids?: string[] | null;
	play_state?: Partial<CharacterPlayState>;
	is_quick_create?: boolean;
	custom_max_hp?: number | null;
	custom_max_mp?: number | null;
	custom_init_bonus?: string | null;
}

export interface AttributeDetail {
	base: number;
	racial: number;
	level_increase: number;
	unclamped: number;
	final: number;
	modifier: number;
	cap: number;
	exceeds_cap: boolean;
}

import type { CharacterEffect } from './effects.js';

export type { CharacterEffect };

export interface ComputedSkillEntry {
	name: string;
	attribute: string;
	class_skill: boolean;
	trained: boolean;
	focused: boolean;
	trained_only: boolean;
	can_use: boolean;
	armour_check_penalty: boolean;
	acp_applied: number;
	modifier: number;
	breakdown: {
		half_level: number;
		attribute_mod: number;
		trained_bonus: number;
		focus_bonus: number;
		racial_bonus: number;
		talent_bonus: number;
		technick_bonus?: number;
		acp_penalty: number;
	};
	description: string;
}

export interface ComputedCharacterSheet {
	level: number;
	race_name: string | null;
	class_name: string | null;
	class_summary: string | null;
	is_multiclass: boolean;
	classes: ComputedClassSummary[];
	attribute_method: AttributeMethod;
	racial_attribute_choice: AttributeKey;
	elven_heritage_defence: DefenceKey;
	attributes: Record<AttributeKey, number>;
	attribute_modifiers: Record<AttributeKey, number>;
	attributes_detail: Record<AttributeKey, AttributeDetail>;
	attribute_generation: {
		method: AttributeMethod;
		point_buy: {
			budget: number;
			spent: number;
			remaining: number;
			costs: Record<AttributeKey, number>;
			is_valid: boolean;
		};
		standard_array_valid: boolean;
		milestones_reached: number[];
		milestone_selections: Record<string, AttributeKey[]>;
		level_increases_allowed: number;
		level_increases_used: number;
	};
	stats: {
		max_hp: number;
		hp_current: number;
		lv1_hp: number;
		per_level_hp: number;
		technick_hp_bonus: number;
		max_mp: number;
		mp_current: number;
		lv1_mp: number;
		per_level_mp: number;
		technick_mp_bonus: number;
		defences: {
			ref: number;
			fort: number;
			will: number;
			breakdown: {
				base: number;
				level: number;
				agi_mod: number;
				vit_mod: number;
				mnd_mod: number;
				class: Record<DefenceKey, number>;
				race: Record<DefenceKey, number>;
				armour_ref: number;
				technick: Record<DefenceKey, number>;
				misc: Record<DefenceKey, number>;
			};
		};
		break_threshold: number;
		break_gauge: number;
		damage_reduction: number;
		init_die: string;
		init_die_sides: number;
		speed: number;
		size: 'Small' | 'Medium';
		special_senses: string;
		hero_points_max: number;
		hero_points_current: number;
		second_wind_heal: number;
		second_wind_uses: number;
		second_wind_used: number;
	};
	skills: {
		slots_total: number;
		slots_used: number;
		slots_remaining: number;
		focus_slots_total: number;
		focus_slots_used: number;
		trained_skills: string[];
		focused_skills: string[];
		list: ComputedSkillEntry[];
	};
	technicks: {
		starting: string[];
		character_slots_total: number;
		character_selected: string[];
		class_bonus_slots_total: number;
		class_bonus_selected: string[];
		bonus_pool: string[];
		all: string[];
	};
	talents: {
		slots_total: number;
		selected: string[];
		by_class: ComputedClassTalentBudget[];
	};
	effects: CharacterEffect[];
	spellbook: {
		arcane_study_count: number;
		max_spells_known: number;
		spells: string[];
		bardic_study_count: number;
		max_performances_known: number;
		performances: string[];
		aeons?: string[];
		can_summon_aeons?: boolean;
		summoner_level?: number;
	};
	equipment: {
		starting_gold: number;
		gold_spent: number;
		gold_remaining: number;
		gold_current: number;
		bulk_total: number;
		bulk_limit: number;
		items: CharacterEquipmentItem[];
		equipped_armour: CharacterEquipmentItem | null;
		equipped_shield: CharacterEquipmentItem | null;
		equipped_shield_block: ShieldBlockSummary | null;
		shield_proficient: boolean;
		equipped_weapons: CharacterEquipmentItem[];
		equipped_accessories: CharacterEquipmentItem[];
		equipped_tomes: CharacterEquipmentItem[];
		equipped_other: CharacterEquipmentItem[];
		free_hands: number;
		unarmed_strike: UnarmedStrikeSummary;
		effective_acp: number;
	};
	bio: CharacterBioData;
	progression: CharacterXpProgression;
	play_state: CharacterPlayState;
	warnings: string[];
}

export interface CharacterCampaignSummary {
	campaign_id: string;
	name: string | null;
	active: boolean;
}

export interface CharacterFullRecord {
	id: string;
	user_id: string;
	name: string;
	level: number;
	race_id: number | null;
	race_name: string | null;
	class_id: number | null;
	class_name: string | null;
	max_hp: number | null;
	max_mp: number | null;
	init_bonus: string | null;
	data: Record<string, unknown>;
	computed?: ComputedCharacterSheet;
	campaigns?: CharacterCampaignSummary[];
	can_edit?: boolean;
	created_at: string | null;
	updated_at: string | null;
}

const OPTIONS_CACHE_TTL_MS = 5 * 60 * 1000;
const optionsCache = new QueryCache<Partial<CharacterBuilderOptions>>({
	ttlMs: OPTIONS_CACHE_TTL_MS,
	maxEntries: 40
});

export function clearCharacterOptionsCache(): void {
	optionsCache.clear();
}

export function invalidateCampaignCharacterOptions(campaignId?: string | null): void {
	if (!campaignId) {
		optionsCache.deleteWhere((key) => !key.startsWith('|'));
		return;
	}
	const prefix = `${campaignId}|`;
	optionsCache.deleteWhere((key) => key.startsWith(prefix));
}

onAuthStateCleared(() => {
	invalidateCampaignCharacterOptions();
});

function buildOptionsCacheKey(params?: {
	campaign_id?: string | null;
	source_id?: string | null;
	source_ids?: readonly string[] | null;
	sections?: CharacterOptionSection | CharacterOptionSection[] | null;
}): string {
	const camp = params?.campaign_id ?? '';
	let src = 'all';
	if (params?.source_ids !== undefined) {
		if (params.source_ids === null) {
			src = 'all';
		} else if (params.source_ids.length === 0) {
			src = 'none';
		} else {
			src = [...new Set(params.source_ids.map((s) => s.trim()).filter(Boolean))].sort().join(',');
		}
	} else if (params?.source_id) {
		src = params.source_id.trim();
	}
	const sec = Array.isArray(params?.sections)
		? [...params.sections].sort().join(',')
		: (params?.sections ?? 'all');
	return `${camp}|${src}|${sec}`;
}

export function fetchCharacterOptionsSection(
	params?: {
		campaign_id?: string | null;
		source_id?: string | null;
		source_ids?: readonly string[] | null;
		sections?: CharacterOptionSection | CharacterOptionSection[] | null;
		bypassCache?: boolean;
		fetch?: typeof fetch;
	},
	signal?: AbortSignal
): Promise<Partial<CharacterBuilderOptions>> {
	const cacheKey = buildOptionsCacheKey(params);

	const search = new URLSearchParams();
	if (params?.campaign_id) search.set('campaign_id', params.campaign_id);
	if (params?.source_ids !== undefined) {
		if (params.source_ids !== null) {
			const cleaned = [...new Set(params.source_ids.map((s) => s.trim()).filter(Boolean))];
			if (cleaned.length === 0) {
				search.set('sources', 'none');
			} else {
				for (const sid of cleaned) {
					search.append('source_id', sid);
				}
			}
		}
	} else if (params?.source_id) {
		search.set('source_id', params.source_id);
	}
	if (params?.sections) {
		const secStr = Array.isArray(params.sections) ? params.sections.join(',') : params.sections;
		if (secStr) search.set('sections', secStr);
	}
	const qs = search.toString();
	const url = qs ? `/v1/api/characters/options?${qs}` : '/v1/api/characters/options';

	return optionsCache.getOrFetch(
		cacheKey,
		async (innerSignal) => {
			const res = await authFetch(url, { signal: innerSignal }, params?.fetch);
			const payload = await res.json().catch(() => ({}));
			if (!res.ok) {
				throw new Error(
					payload?.detail ? String(payload.detail) : 'Failed to load character builder options.'
				);
			}
			return payload as Partial<CharacterBuilderOptions>;
		},
		{ signal, bypassCache: params?.bypassCache }
	);
}

export async function fetchCharacterOptions(
	params?: {
		campaign_id?: string | null;
		source_id?: string | null;
		source_ids?: readonly string[] | null;
		bypassCache?: boolean;
		fetch?: typeof fetch;
	},
	signal?: AbortSignal
): Promise<CharacterBuilderOptions> {
	const data = await fetchCharacterOptionsSection(params, signal);
	return {
		races: data.races ?? [],
		classes: data.classes ?? [],
		skills: data.skills ?? [],
		technicks: data.technicks ?? [],
		magick: data.magick ?? [],
		performances: data.performances ?? [],
		equipage: data.equipage ?? [],
		aeons: data.aeons ?? []
	};
}

export async function rollAttributesApi(baseRolls?: number[]): Promise<{
	base_rolls: number[];
	pairs: RolledAttributePair[];
	scores: number[];
}> {
	const res = await authFetch('/v1/api/characters/roll-attributes', {
		method: 'POST',
		body: JSON.stringify(baseRolls ? { base_rolls: baseRolls } : {})
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to roll attributes.');
	}
	return payload as {
		base_rolls: number[];
		pairs: RolledAttributePair[];
		scores: number[];
	};
}

export async function fetchCharacters(
	campaignId?: string | null,
	signal?: AbortSignal
): Promise<CharacterFullRecord[]> {
	const url = campaignId
		? `/v1/api/characters?campaign_id=${encodeURIComponent(campaignId)}`
		: '/v1/api/characters';
	const res = await authFetch(url, { signal });
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to load characters.');
	}
	const data = payload as { count?: number; results?: CharacterFullRecord[] };
	return data.results ?? [];
}

export async function fetchCharacterById(
	characterId: string,
	signal?: AbortSignal
): Promise<CharacterFullRecord> {
	const res = await authFetch(`/v1/api/characters/${encodeURIComponent(characterId)}`, { signal });
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Character not found.');
	}
	return payload as CharacterFullRecord;
}

export async function createCharacterFullApi(payload: {
	name: string;
	level: number;
	race_id?: number | null;
	class_id?: number | null;
	max_hp?: number | null;
	max_mp?: number | null;
	init_bonus?: string | null;
	campaign_id?: string | null;
	active?: boolean;
	data?: Record<string, unknown>;
}): Promise<CharacterFullRecord> {
	const res = await authFetch('/v1/api/characters', {
		method: 'POST',
		body: JSON.stringify(payload)
	});
	const data = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(data?.detail ? String(data.detail) : 'Failed to create character.');
	}
	return data as CharacterFullRecord;
}

export async function updateCharacterFullApi(
	characterId: string,
	payload: {
		name?: string;
		level?: number;
		race_id?: number | null;
		class_id?: number | null;
		max_hp?: number | null;
		max_mp?: number | null;
		init_bonus?: string | null;
		data?: Record<string, unknown>;
	}
): Promise<CharacterFullRecord> {
	const res = await authFetch(`/v1/api/characters/${encodeURIComponent(characterId)}`, {
		method: 'PATCH',
		body: JSON.stringify(payload)
	});
	const data = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(data?.detail ? String(data.detail) : 'Failed to update character.');
	}
	return data as CharacterFullRecord;
}

export async function deleteCharacterFullApi(characterId: string): Promise<void> {
	const res = await authFetch(`/v1/api/characters/${encodeURIComponent(characterId)}`, {
		method: 'DELETE'
	});
	if (!res.ok) {
		const data = await res.json().catch(() => ({}));
		throw new Error(data?.detail ? String(data.detail) : 'Failed to delete character.');
	}
}
