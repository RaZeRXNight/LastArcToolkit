import type { MonsterEntry } from '#lib/compendium/types.js';

export type DifficultyTier = 'trivial' | 'easy' | 'moderate' | 'hard' | 'deadly';

export interface BuilderMonsterEntry extends MonsterEntry {
	id: number;
	source_id: string;
	cr_value?: number;
	xp_value?: number;
}

export interface EncounterMonsterItem {
	encounter_id?: string;
	monster_id: number;
	creator_id?: string | null;
	count: number;
	custom_name?: string | null;
	notes?: string | null;
	monster?: BuilderMonsterEntry;
	created_at?: string | null;
	updated_at?: string | null;
}

export interface EncounterThresholds {
	easy: number;
	moderate: number;
	hard: number;
	deadly: number;
}

export interface EncounterDifficulty {
	player_count: number;
	player_levels: number[];
	average_party_level: number;
	party_size_adjustment: number;
	effective_apl: number;
	total_monsters: number;
	total_cr: number;
	encounter_score: number;
	effective_cr: number;
	apl_delta: number;
	max_balanced_score: number;
	is_balanced: boolean;
	max_enemy_level: number;
	min_enemy_level: number;
	overleveled_enemies: string[];
	underleveled_enemies: string[];
	warnings: string[];
	total_xp: number;
	xp_per_player: number;
	difficulty: DifficultyTier;
	cr_thresholds: EncounterThresholds;
	thresholds: EncounterThresholds;
}

export interface CombatantDefences {
	ref?: string | null;
	fort?: string | null;
	will?: string | null;
	dr?: string | null;
}

export interface CombatantInstance {
	instance_id: string;
	type: 'monster' | 'character' | 'custom';
	ref_id?: number | string | null;
	name: string;
	cr?: string | null;
	level?: number | string | null;
	initiative: number;
	init_die?: string;
	init_modifier: number;
	agi?: number;
	hp_current: number;
	hp_max: number;
	mp_current: number;
	mp_max: number;
	defences?: CombatantDefences;
	conditions: string[];
	notes: string;
	is_defeated: boolean;
}

export interface CombatLogEntry {
	round: number;
	turn_name: string;
	message: string;
	timestamp: string;
}

export interface EncounterStateData {
	encounter_id?: string;
	status: 'building' | 'active' | 'paused' | 'completed';
	round_number: number;
	active_turn_index: number;
	revision?: number;
	combatants: CombatantInstance[];
	log: CombatLogEntry[];
	created_at?: string | null;
	updated_at?: string | null;
}

export interface EncounterRecord {
	id: string;
	creator_id: string | null;
	name: string;
	summary: string;
	player_count: number;
	player_levels: number[];
	campaign_ids: string[];
	difficulty: EncounterDifficulty;
	monsters: EncounterMonsterItem[];
	state: EncounterStateData;
	created_at: string | null;
	updated_at: string | null;
}

export interface BookSource {
	uuid: string;
	name: string;
	created_at: string | null;
	last_updated: string | null;
}

export { COMMON_CONDITIONS, DIFFICULTY_META } from '#lib/constants.js';
