import { evaluateTechnickAndTalentEffects, getEquipageItemKey } from './effects.js';
import type {
	AttributeDetail,
	AttributeKey,
	AttributeMethod,
	CharacterBioData,
	CharacterBuildData,
	CharacterClassEntry,
	CharacterEquipmentItem,
	CharacterFullRecord,
	CharacterPlayState,
	CharacterXpProgression,
	ClassOption,
	ClassRules,
	ComputedCharacterSheet,
	ComputedClassSummary,
	ComputedClassTalentBudget,
	ComputedSkillEntry,
	DefenceKey,
	DualWieldSummary,
	EquipageOption,
	RaceOption,
	RaceRules,
	RolledAttributePair,
	ShieldBlockSummary,
	ShieldClassification,
	ShieldSkillOption,
	SkillOption,
	TechnickOption,
	UnarmedStrikeSummary,
	WeaponAttackSummary,
	WeaponClassification,
	WeaponSkillOption
} from './types.js';

export const ATTRIBUTES: readonly AttributeKey[] = ['str', 'vit', 'agi', 'int', 'mnd', 'chr'];

export const ATTRIBUTE_NAMES: Record<AttributeKey, string> = {
	str: 'Strength',
	vit: 'Vitality',
	agi: 'Agility',
	int: 'Intelligence',
	mnd: 'Mind',
	chr: 'Charisma'
};

export const ATTRIBUTE_ABBR: Record<AttributeKey, string> = {
	str: 'STR',
	vit: 'VIT',
	agi: 'AGI',
	int: 'INT',
	mnd: 'MND',
	chr: 'CHR'
};

export const ATTRIBUTE_SUMMARY: Record<AttributeKey, string> = {
	str: 'Melee damage rolls, 1-Handed, 2-Handed, Unarmed & Athletics checks',
	vit: 'Hit Points gained at each level & Fortitude Defence',
	agi: 'Reflex Defence, Acrobatics, Disable, Light Weapon, Pilot, Ranged, Ride & Stealth',
	int: 'Known languages, Trained skills at 1st level, Alchemy, Lore & Smithing',
	mnd: 'Will Defence, Spell power, Medicine, Perception, Spellcraft & Survival',
	chr: 'Bardic magnetism, Deception, Perform & Persuasion checks'
};

const ATTRIBUTE_ALIASES: Record<string, AttributeKey> = {
	str: 'str',
	strength: 'str',
	vit: 'vit',
	vitality: 'vit',
	agi: 'agi',
	agility: 'agi',
	int: 'int',
	intelligence: 'int',
	mnd: 'mnd',
	mind: 'mnd',
	chr: 'chr',
	cha: 'chr',
	charisma: 'chr'
};

export const STANDARD_ARRAY: readonly number[] = [16, 14, 12, 10, 10, 8];
export const POINT_BUY_BUDGET = 35;
export const POINT_BUY_MIN_SCORE = 7;
export const POINT_BUY_MAX_SCORE = 18;
export const POINT_BUY_COSTS: Record<number, number> = {
	7: 0,
	8: 1,
	9: 2,
	10: 3,
	11: 4,
	12: 5,
	13: 6,
	14: 8,
	15: 10,
	16: 12,
	17: 15,
	18: 18
};

export const ATTRIBUTE_INCREASE_LEVELS: readonly number[] = [4, 8, 12, 16, 20];
export const DEFAULT_ATTRIBUTE_CAP = 20;
export const MIN_CHARACTER_LEVEL = 1;
export const MAX_BUILDER_LEVEL = 20;

export const LEVEL_XP_THRESHOLDS: Record<number, number> = Object.fromEntries(
	Array.from({ length: MAX_BUILDER_LEVEL }, (_, idx) => {
		const lv = idx + 1;
		return [lv, (1000 * lv * (lv - 1)) / 2];
	})
);

export function xpThresholdForLevel(level: number): number {
	const lv = Math.max(MIN_CHARACTER_LEVEL, Math.trunc(level || 1));
	if (lv in LEVEL_XP_THRESHOLDS) {
		return LEVEL_XP_THRESHOLDS[lv];
	}
	return (1000 * lv * (lv - 1)) / 2;
}

/**
 * Calculate Starting Gold under Last Arc rules:
 * - Level 1: primary class starting gold.
 * - Above Level 1: half of total XP for the current level + primary class starting gold.
 */
export function calculateStartingGold(classStartingGold: number, level: number): number {
	const baseGold = Math.max(0, Math.trunc(Number(classStartingGold) || 0));
	const lv = Math.max(MIN_CHARACTER_LEVEL, Math.trunc(level || 1));
	const xpBonusGold = lv > 1 ? Math.floor(xpThresholdForLevel(lv) / 2) : 0;
	return baseGold + xpBonusGold;
}

export function calculateXpProgress(
	level: number,
	xpCurrent?: number | null
): CharacterXpProgression {
	const lv = Math.max(MIN_CHARACTER_LEVEL, Math.min(MAX_BUILDER_LEVEL, Math.trunc(level || 1)));
	const currentLevelXp = xpThresholdForLevel(lv);
	const isMaxLevel = lv >= MAX_BUILDER_LEVEL;
	const nextLevel = isMaxLevel ? null : lv + 1;
	const nextLevelXp = nextLevel === null ? null : xpThresholdForLevel(nextLevel);

	const resolvedXp =
		xpCurrent != null && !Number.isNaN(Number(xpCurrent))
			? Math.max(0, Math.trunc(Number(xpCurrent)))
			: currentLevelXp;

	let eligibleLevel = lv;
	if (!isMaxLevel) {
		for (let candidate = lv + 1; candidate <= MAX_BUILDER_LEVEL; candidate += 1) {
			if (resolvedXp >= xpThresholdForLevel(candidate)) {
				eligibleLevel = candidate;
			} else {
				break;
			}
		}
	}

	const canLevelUp = nextLevelXp !== null && resolvedXp >= nextLevelXp;
	const levelsAvailable = Math.max(0, eligibleLevel - lv);
	const xpToNextLevel = nextLevelXp === null ? 0 : Math.max(0, nextLevelXp - resolvedXp);

	let progressPercent = 100;
	if (nextLevelXp !== null) {
		const levelSpan = Math.max(1, nextLevelXp - currentLevelXp);
		const earnedInLevel = Math.max(0, resolvedXp - currentLevelXp);
		progressPercent = Math.min(100, Math.round((earnedInLevel / levelSpan) * 100));
	}

	return {
		xp_current: resolvedXp,
		current_level_xp: currentLevelXp,
		next_level: nextLevel,
		next_level_xp: nextLevelXp,
		xp_to_next_level: xpToNextLevel,
		progress_percent: progressPercent,
		can_level_up: canLevelUp,
		eligible_level: eligibleLevel,
		levels_available: levelsAvailable,
		is_max_level: isMaxLevel
	};
}

export const SIZE_RANKS: Record<string, number> = {
	fine: 0,
	diminutive: 1,
	tiny: 2,
	small: 3,
	medium: 4,
	large: 5,
	huge: 6,
	gargantuan: 7,
	colossal: 8
};

export const OVERSIZED_STR_ONE_HANDED_THRESHOLD = 15;
export const SHIELD_STR_ONE_HANDED_THRESHOLD = OVERSIZED_STR_ONE_HANDED_THRESHOLD;
export const SHIELD_NON_PROFICIENT_CHECK_PENALTY = -5;
export const SHIELD_PROFICIENT_CUMULATIVE_PENALTY = -5;
export const SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY = -10;
export const DUAL_WIELD_BASE_PENALTY = -10;
export const DUAL_WIELD_TIER_PENALTIES: Record<0 | 1 | 2 | 3, number> = {
	0: -10,
	1: -5,
	2: -2,
	3: 0
};

export const MELEE_WEAPON_CATEGORIES = new Set([
	'axes',
	'bludgeons',
	'knives',
	'polearms',
	'swords',
	'whips'
]);
export const RANGED_WEAPON_CATEGORIES = new Set(['bows', 'crossbows']);
export const WEAPON_CATEGORIES = new Set([
	...MELEE_WEAPON_CATEGORIES,
	...RANGED_WEAPON_CATEGORIES,
	'staves'
]);

export const ACCESSORY_SLOT_COUNT = 2;
export const UNARMED_DIE_PROGRESSION = ['1d3', '1d4', '1d6', '1d8', '1d10', '1d12'] as const;

export const LORE_SUBSKILLS: readonly string[] = [
	'Lore (Arcane)',
	'Lore (Mystic)',
	'Lore (Occult)',
	'Lore (Social)',
	'Lore (Terrestrial)'
];

export const PERFORM_SUBSKILLS: readonly string[] = [
	'Perform (Dance)',
	'Perform (Instrument)',
	'Perform (Oratory)'
];

export const KNOWN_WORLD_LANGUAGES: readonly string[] = [
	'Common',
	'Dwarven',
	'Elven',
	'Beastongue',
	'Gnomish',
	'Goblin',
	'Sylvan',
	'Orcish',
	'Draconic',
	'Celestial',
	'Infernal',
	'Primordial'
];

export const ETHOS_SUGGESTIONS: readonly string[] = [
	'Honour & Duty',
	'Compassion & Mercy',
	'Freedom & Discovery',
	'Knowledge & Mastery',
	'Balance & Harmony',
	'Ambition & Power',
	'Loyalty to Kin',
	'Survival at All Costs'
];

export const BREAK_GAUGE_LABELS: Record<number, { label: string; effect: string }> = {
	0: { label: 'Normal (0)', effect: 'No Break Gauge penalties.' },
	'-1': { label: 'Step -1', effect: '-1 penalty to all defences, attack rolls, and skill checks.' },
	'-2': { label: 'Step -2', effect: '-2 penalty to all defences, attack rolls, and skill checks.' },
	'-3': {
		label: 'Step -3',
		effect: '-5 penalty to all defences, attack rolls, and skill checks; half movement speed.'
	},
	'-4': {
		label: 'Step -4',
		effect:
			'-10 penalty to all defences, attack rolls, and skill checks; may only take a single action.'
	},
	'-5': {
		label: 'Broken (-5)',
		effect: 'Helpless / unconscious until recovered above -5 on the Break Gauge.'
	}
};

export interface BreakGaugePenalties {
	step: number;
	roll_penalty: number;
	defence_penalty: number;
	half_speed: boolean;
	single_action_only: boolean;
	is_broken: boolean;
	label: string;
	effect: string;
}

export function getBreakGaugePenalties(step: number | null | undefined): BreakGaugePenalties {
	const clamped = Math.min(0, Math.max(-5, Math.trunc(step ?? 0)));
	const info = BREAK_GAUGE_LABELS[clamped] ?? BREAK_GAUGE_LABELS[0];
	let penalty = 0;
	if (clamped === -1) penalty = -1;
	else if (clamped === -2) penalty = -2;
	else if (clamped === -3) penalty = -5;
	else if (clamped <= -4) penalty = -10;

	return {
		step: clamped,
		roll_penalty: penalty,
		defence_penalty: penalty,
		half_speed: clamped <= -3,
		single_action_only: clamped <= -4,
		is_broken: clamped <= -5,
		label: info.label,
		effect: info.effect
	};
}

export const CANONICAL_SKILLS: readonly SkillOption[] = [
	{
		name: '1-Handed',
		attribute: 'Str',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Attack with one-handed melee weapons.'
	},
	{
		name: '2-Handed',
		attribute: 'Str',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Attack with two-handed melee weapons.'
	},
	{
		name: 'Acrobatics',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Keep balance, tumble, juke past enemies, and reduce falling damage.'
	},
	{
		name: 'Alchemy',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Brew potions, poisons, scrolls, mystic armour, and alchemical items.'
	},
	{
		name: 'Athletics',
		attribute: 'Str',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Climb, jump, swim, and perform feats of physical exertion.'
	},
	{
		name: 'Deception',
		attribute: 'Chr',
		trained_only: false,
		armour_check_penalty: false,
		description: 'Bluff, disguise, feint in combat, and mislead others.'
	},
	{
		name: 'Disable',
		attribute: 'Agi',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Pick locks, disarm traps, and sabotage mechanical devices.'
	},
	{
		name: 'Light Weapon',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Attack with knives and light finesse weapons.'
	},
	{
		name: 'Lore (Arcane)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Knowledge of aeons, elementals, magick traditions, dragons, and constructs.'
	},
	{
		name: 'Lore (Mystic)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Knowledge of esoteric traditions, religious practices, celestials, and fae.'
	},
	{
		name: 'Lore (Occult)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Knowledge of eldritch secrets, paranormal events, infernals, and undead.'
	},
	{
		name: 'Lore (Social)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Knowledge of history, wars, nobility, laws, cultures, and traditions.'
	},
	{
		name: 'Lore (Terrestrial)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Knowledge of geography, botany, beasts, beastkin, and giants.'
	},
	{
		name: 'Medicine',
		attribute: 'Mnd',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Treat wounds, remove injuries, stabilize dying allies, and cure ailments.'
	},
	{
		name: 'Perception',
		attribute: 'Mnd',
		trained_only: false,
		armour_check_penalty: false,
		description: 'Notice fine details, spot hidden creatures, and detect ambushes.'
	},
	{
		name: 'Perform (Dance)',
		attribute: 'Chr',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Execute bardic dances (secondary action, 6-square radius, line of sight).'
	},
	{
		name: 'Perform (Instrument)',
		attribute: 'Chr',
		trained_only: true,
		armour_check_penalty: true,
		description:
			'Play musical instruments for bardic performances (primary action, 6-square radius).'
	},
	{
		name: 'Perform (Oratory)',
		attribute: 'Chr',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Deliver inspiring speeches or verse (minor action, 4-square radius).'
	},
	{
		name: 'Persuasion',
		attribute: 'Chr',
		trained_only: false,
		armour_check_penalty: false,
		description: 'Negotiate, improve attitudes, gather information, and intimidate.'
	},
	{
		name: 'Pilot',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Operate airships, naval vessels, and complex vehicles.'
	},
	{
		name: 'Ranged',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Attack with bows, crossbows, and thrown ranged weapons.'
	},
	{
		name: 'Ride',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Control mounts in travel and mounted combat.'
	},
	{
		name: 'Smithing',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Forge and repair weapons, armour, shields, and mechanical gear.'
	},
	{
		name: 'Spellcraft',
		attribute: 'Mnd',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Cast magick spells, attack with staves, and identify magick.'
	},
	{
		name: 'Stealth',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Hide, move silently, pick pockets, and perform sleight of hand.'
	},
	{
		name: 'Survival',
		attribute: 'Mnd',
		trained_only: false,
		armour_check_penalty: false,
		description: 'Track creatures, navigate the wilderness, and forage.'
	},
	{
		name: 'Unarmed',
		attribute: 'Str',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Make unarmed strikes, grapples, and natural attacks.'
	}
];

export function normalizeAttributeKey(raw: string | null | undefined): AttributeKey | null {
	if (!raw) return null;
	return ATTRIBUTE_ALIASES[String(raw).trim().toLowerCase()] ?? null;
}

export function calculateAttributeModifier(score: number | null | undefined): number {
	if (score == null || Number.isNaN(score)) return 0;
	const clamped = Math.max(1, Math.trunc(score));
	return Math.floor((clamped - 10) / 2);
}

export function formatSignedModifier(mod: number): string {
	return mod >= 0 ? `+${mod}` : `${mod}`;
}

export function rollAttributePairs(baseRolls?: number[]): {
	base_rolls: number[];
	pairs: RolledAttributePair[];
	scores: number[];
} {
	const resolved: number[] = [];
	if (baseRolls) {
		for (const r of baseRolls.slice(0, 3)) {
			resolved.push(Math.min(12, Math.max(2, Math.trunc(r))));
		}
	}
	while (resolved.length < 3) {
		const d1 = Math.floor(Math.random() * 6) + 1;
		const d2 = Math.floor(Math.random() * 6) + 1;
		resolved.push(d1 + d2);
	}
	const pairs: RolledAttributePair[] = [];
	const scores: number[] = [];
	for (const b of resolved) {
		const first = b + 6;
		const second = 19 - b;
		pairs.push({ base: b, first, second });
		scores.push(first, second);
	}
	return { base_rolls: resolved, pairs, scores };
}

export function calculatePointBuyCost(baseAttributes: Partial<Record<AttributeKey, number>>): {
	budget: number;
	spent: number;
	remaining: number;
	costs: Record<AttributeKey, number>;
	is_valid: boolean;
} {
	const costs: Record<AttributeKey, number> = {
		str: 0,
		vit: 0,
		agi: 0,
		int: 0,
		mnd: 0,
		chr: 0
	};
	let spent = 0;
	let validRange = true;

	for (const key of ATTRIBUTES) {
		const rawVal = baseAttributes[key] ?? 10;
		const score = Number.isFinite(rawVal) ? Math.trunc(rawVal) : 10;
		if (score < POINT_BUY_MIN_SCORE || score > POINT_BUY_MAX_SCORE) {
			validRange = false;
			const clamped = Math.min(POINT_BUY_MAX_SCORE, Math.max(POINT_BUY_MIN_SCORE, score));
			costs[key] = POINT_BUY_COSTS[clamped] ?? 0;
		} else {
			costs[key] = POINT_BUY_COSTS[score] ?? 0;
		}
		spent += costs[key];
	}

	return {
		budget: POINT_BUY_BUDGET,
		spent,
		remaining: POINT_BUY_BUDGET - spent,
		costs,
		is_valid: validRange && spent <= POINT_BUY_BUDGET
	};
}

export function validateStandardArray(
	baseAttributes: Partial<Record<AttributeKey, number>>
): boolean {
	const vals = ATTRIBUTES.map((k) => Math.trunc(baseAttributes[k] ?? 0)).sort((a, b) => b - a);
	return vals.length === STANDARD_ARRAY.length && vals.every((v, i) => v === STANDARD_ARRAY[i]);
}

export function parseRaceRules(race: RaceOption | null | undefined): RaceRules {
	const defaultCaps: Record<AttributeKey, number> = {
		str: DEFAULT_ATTRIBUTE_CAP,
		vit: DEFAULT_ATTRIBUTE_CAP,
		agi: DEFAULT_ATTRIBUTE_CAP,
		int: DEFAULT_ATTRIBUTE_CAP,
		mnd: DEFAULT_ATTRIBUTE_CAP,
		chr: DEFAULT_ATTRIBUTE_CAP
	};

	if (!race) {
		return {
			name: null,
			fixed_adjustments: { str: 0, vit: 0, agi: 0, int: 0, mnd: 0, chr: 0 },
			flexible_adjustment: 0,
			attribute_caps: defaultCaps,
			size: 'Medium',
			base_speed: 6,
			defence_bonuses: { ref: 0, fort: 0, will: 0 },
			has_elven_heritage: false,
			bonus_trained_skills: 0,
			bonus_character_technicks: 0,
			racial_class_skills: [],
			skill_bonuses: {},
			known_languages: ['Common'],
			special_senses: 'None',
			traits: []
		};
	}

	if (race.rules) {
		return race.rules;
	}

	const meta = race.metadata ?? {};
	const traits = race.traits ?? [];

	const fixed_adjustments: Record<AttributeKey, number> = {
		str: 0,
		vit: 0,
		agi: 0,
		int: 0,
		mnd: 0,
		chr: 0
	};
	let flexible_adjustment = 0;
	const adjText = String(meta.attribute_adjustments ?? '').trim();
	const adjRegex =
		/([+-]\s*\d+)\s*(Str|Strength|Vit|Vitality|Agi|Agility|Int|Intelligence|Mnd|Mind|Chr|Cha|Charisma)/gi;
	for (const match of adjText.matchAll(adjRegex)) {
		const delta = Number.parseInt(match[1].replace(/\s+/g, ''), 10);
		const attrKey = normalizeAttributeKey(match[2]);
		if (attrKey && Number.isFinite(delta)) {
			fixed_adjustments[attrKey] = delta;
		}
	}
	const hasFixed = Object.values(fixed_adjustments).some((v) => v !== 0);
	if (
		!hasFixed &&
		(adjText.toLowerCase().includes('any') || adjText.toLowerCase().includes('one attribute'))
	) {
		const numMatch = adjText.match(/[-+]?\d+/);
		flexible_adjustment = numMatch ? Number.parseInt(numMatch[0], 10) : 2;
	}

	const attribute_caps = { ...defaultCaps };
	const capsText = String(meta.attribute_caps ?? '').trim();
	const capRegex =
		/(Str|Strength|Vit|Vitality|Agi|Agility|Int|Intelligence|Mnd|Mind|Chr|Cha|Charisma)\s*(\d+)/gi;
	for (const match of capsText.matchAll(capRegex)) {
		const attrKey = normalizeAttributeKey(match[1]);
		const capVal = Number.parseInt(match[2], 10);
		if (attrKey && Number.isFinite(capVal)) {
			attribute_caps[attrKey] = capVal;
		}
	}

	let size: 'Small' | 'Medium' =
		String(meta.size ?? '')
			.trim()
			.toLowerCase() === 'small'
			? 'Small'
			: 'Medium';
	for (const trait of traits) {
		const tName = trait.name.trim().toLowerCase();
		if (tName.includes('small size')) size = 'Small';
		else if (tName.includes('medium size')) size = 'Medium';
	}

	const speedText = String(meta.speed ?? meta.movement ?? '').trim();
	const speedMatch = speedText.match(/(\d+)\s*square/i);
	const base_speed = speedMatch ? Number.parseInt(speedMatch[1], 10) : size === 'Small' ? 4 : 6;

	const defence_bonuses: Record<DefenceKey, number> = { ref: 0, fort: 0, will: 0 };
	let has_elven_heritage = false;
	let bonus_trained_skills = 0;
	let bonus_character_technicks = 0;
	const racial_class_skills: string[] = [];
	const skill_bonuses: Record<string, number> = {};
	const known_languages: string[] = [];
	let special_senses = String(meta.vision ?? 'None').trim();

	for (const trait of traits) {
		const tKey = trait.name.trim().toLowerCase();
		const tDesc = trait.description.trim();
		const tDescLower = tDesc.toLowerCase();

		if (tKey === 'small size') {
			defence_bonuses.ref += 1;
			skill_bonuses['Stealth'] = (skill_bonuses['Stealth'] ?? 0) + 5;
		} else if (tKey === 'hardy') {
			defence_bonuses.ref += 1;
			defence_bonuses.fort += 1;
			defence_bonuses.will += 1;
		} else if (tKey === 'great fortitude') {
			defence_bonuses.fort += 2;
		} else if (tKey === 'iron will') {
			defence_bonuses.will += 2;
		} else if (tKey === 'lightning reflexes') {
			defence_bonuses.ref += 2;
		} else if (tKey === 'thick hide') {
			defence_bonuses.fort += 1;
			defence_bonuses.ref += 1;
		} else if (tKey === 'elven heritage') {
			has_elven_heritage = true;
		} else if (tKey === 'skilled') {
			bonus_trained_skills += 1;
		} else if (tKey === 'versatile') {
			if (tDescLower.includes('technick')) bonus_character_technicks += 1;
			else if (tDescLower.includes('skill')) bonus_trained_skills += 1;
			else bonus_character_technicks += 1;
		} else if (tKey === 'special senses' && tDesc) {
			special_senses = tDesc;
		} else if (tKey === 'known languages' || tKey === 'known language' || tKey === 'languages') {
			const cleaned = tDesc.replace(/\.$/, '');
			for (const p of cleaned.split(/,|\band\b/i)) {
				const lang = p.trim();
				if (lang && !known_languages.includes(lang)) {
					known_languages.push(lang);
				}
			}
		}

		if (
			tDescLower.includes('deception as a class skill') &&
			!racial_class_skills.includes('Deception')
		) {
			racial_class_skills.push('Deception');
		}
		if (
			tDescLower.includes('survival as a class skill') &&
			!racial_class_skills.includes('Survival')
		) {
			racial_class_skills.push('Survival');
		}
		if (tDescLower.includes('pilot as a class skill') && !racial_class_skills.includes('Pilot')) {
			racial_class_skills.push('Pilot');
		}
		if (
			tDescLower.includes('stealth as a class skill') &&
			!racial_class_skills.includes('Stealth')
		) {
			racial_class_skills.push('Stealth');
		}
		if (
			tDescLower.includes('acrobatics as a class skill') &&
			!racial_class_skills.includes('Acrobatics')
		) {
			racial_class_skills.push('Acrobatics');
		}
	}

	if (known_languages.length === 0 && meta.languages) {
		for (const p of meta.languages.replace(/\.$/, '').split(/,|\band\b/i)) {
			const lang = p.trim();
			if (lang && !known_languages.includes(lang)) known_languages.push(lang);
		}
	}
	if (known_languages.length === 0) {
		known_languages.push('Common');
	}

	return {
		name: race.name,
		fixed_adjustments,
		flexible_adjustment,
		attribute_caps,
		size,
		base_speed,
		defence_bonuses,
		has_elven_heritage,
		bonus_trained_skills,
		bonus_character_technicks,
		racial_class_skills,
		skill_bonuses,
		known_languages,
		special_senses,
		traits
	};
}

function parseBaseAndPerLevelStat(
	text: string,
	defaultBase: number,
	defaultPerLevel: number,
	isAdvanced = false
): [number, number] {
	if (!text) return [defaultBase, defaultPerLevel];
	const plusMatches = [...text.matchAll(/(\d+)\s*\+/g)].map((m) => Number.parseInt(m[1], 10));
	if (plusMatches.length >= 2) {
		return [plusMatches[0], plusMatches[1]];
	}
	if (plusMatches.length === 1) {
		const b = plusMatches[0];
		if (isAdvanced || text.toLowerCase().includes('each level')) {
			return [b, b];
		}
		if (b >= 30) return [b, 6];
		if (b >= 24) return [b, 5];
		if (b >= 18) return [b, 4];
		if (b >= 12) return [b, 3];
		if (b >= 6) return [b, 2];
		return [b, defaultPerLevel];
	}
	return [defaultBase, defaultPerLevel];
}

export function expandClassSkillNames(rawSkills: string[]): string[] {
	const expanded: string[] = [];
	for (const raw of rawSkills) {
		const sName = raw.trim();
		if (!sName) continue;
		const low = sName.toLowerCase();
		if (low.startsWith('lore')) {
			for (const sub of LORE_SUBSKILLS) {
				if (!expanded.includes(sub)) expanded.push(sub);
			}
			if (!expanded.includes('Lore')) expanded.push('Lore');
		} else if (low.startsWith('perform')) {
			for (const sub of PERFORM_SUBSKILLS) {
				if (!expanded.includes(sub)) expanded.push(sub);
			}
			if (!expanded.includes('Perform')) expanded.push('Perform');
		} else if (!expanded.includes(sName)) {
			expanded.push(sName);
		}
	}
	return expanded;
}

export function parseClassRules(cls: ClassOption | null | undefined): ClassRules {
	if (!cls) {
		return {
			name: null,
			class_tier: 'base',
			max_level: MAX_BUILDER_LEVEL,
			base_hp: 24,
			hp_per_level: 5,
			base_mp: 6,
			mp_per_level: 2,
			defence_bonuses: { ref: 0, fort: 0, will: 0 },
			init_die: 8,
			starting_gold: 750,
			base_trained_skills: 4,
			class_skills: [],
			starting_technicks: [],
			bonus_technicks: [],
			talent_trees: [],
			progression: [],
			requirements: null,
			class_features: [],
			available_talent_trees: []
		};
	}

	if (cls.rules) {
		const tier = cls.rules.class_tier ?? (cls.class_tier === 'advanced' ? 'advanced' : 'base');
		return {
			...cls.rules,
			class_tier: tier,
			max_level: cls.rules.max_level ?? (tier === 'advanced' ? 10 : MAX_BUILDER_LEVEL),
			requirements: cls.rules.requirements ?? cls.requirements ?? null,
			class_features: cls.rules.class_features ?? cls.class_features ?? [],
			available_talent_trees: cls.rules.available_talent_trees ?? cls.available_talent_trees ?? []
		};
	}

	const class_tier: 'base' | 'advanced' = cls.class_tier === 'advanced' ? 'advanced' : 'base';
	const isAdvanced = class_tier === 'advanced';
	const [base_hp, hp_per_level] = parseBaseAndPerLevelStat(cls.hit_points ?? '', 24, 5, isAdvanced);
	const [base_mp, mp_per_level] = parseBaseAndPerLevelStat(cls.mana_points ?? '', 6, 2, isAdvanced);

	const defence_bonuses: Record<DefenceKey, number> = { ref: 0, fort: 0, will: 0 };
	const defText = cls.defence_bonuses ?? '';
	for (const match of defText.matchAll(
		/\+(\d+)\s*(?:(?:bonus\s+)?to\s+(?:their\s+)?)?(Ref|Reflex|Fort|Fortitude|Will)/gi
	)) {
		const val = Number.parseInt(match[1], 10);
		const kind = match[2].toLowerCase();
		if (kind.startsWith('ref')) defence_bonuses.ref = val;
		else if (kind.startsWith('fort')) defence_bonuses.fort = val;
		else if (kind.startsWith('will')) defence_bonuses.will = val;
	}

	if (defence_bonuses.ref === 0 && defence_bonuses.fort === 0 && defence_bonuses.will === 0) {
		const cKey = cls.name.trim().toLowerCase();
		if (cKey === 'bard') Object.assign(defence_bonuses, { ref: 2, fort: 0, will: 1 });
		else if (cKey === 'ranger') Object.assign(defence_bonuses, { ref: 1, fort: 2, will: 0 });
		else if (cKey === 'rogue') Object.assign(defence_bonuses, { ref: 2, fort: 1, will: 0 });
		else if (cKey === 'warrior') Object.assign(defence_bonuses, { ref: 0, fort: 2, will: 1 });
		else if (cKey === 'initiate') Object.assign(defence_bonuses, { ref: 0, fort: 1, will: 2 });
		else if (cKey === 'mage') Object.assign(defence_bonuses, { ref: 1, fort: 0, will: 2 });
	}

	const dieMatch = (cls.initiative ?? '').match(/d\s*(\d+)/i);
	const init_die = dieMatch ? Number.parseInt(dieMatch[1], 10) : 8;

	const goldMatch = (cls.starting_gold ?? '').match(/([\d,]+)\s*gold/i);
	let starting_gold = 750;
	if (goldMatch) {
		starting_gold = Number.parseInt(goldMatch[1].replace(/,/g, ''), 10);
	} else {
		const cKey = cls.name.trim().toLowerCase();
		if (cKey === 'warrior') starting_gold = 1000;
		else if (cKey === 'initiate' || cKey === 'mage') starting_gold = 500;
	}

	const trainedMatch = (cls.class_skills?.trained ?? '').match(/(\d+)/);
	let base_trained_skills = 6;
	if (trainedMatch) {
		base_trained_skills = Number.parseInt(trainedMatch[1], 10);
	} else {
		const cKey = cls.name.trim().toLowerCase();
		if (cKey === 'rogue') base_trained_skills = 8;
		else if (cKey === 'initiate' || cKey === 'mage') base_trained_skills = 4;
	}

	const class_skills = expandClassSkillNames(cls.class_skills?.skills ?? []);
	const starting_technicks = (cls.starting_technicks ?? []).map((t) =>
		t.replace(/\*+$/, '').trim()
	);
	const bonus_technicks = (cls.bonus_technicks ?? []).map((t) => t.replace(/\*+$/, '').trim());
	const progression = cls.progression ?? [];
	const max_level = isAdvanced
		? Math.max(
				1,
				Math.min(
					MAX_BUILDER_LEVEL,
					progression.length > 0 ? Math.max(...progression.map((p) => p.level || 0)) : 10
				)
			)
		: MAX_BUILDER_LEVEL;

	return {
		name: cls.name,
		class_tier,
		max_level,
		base_hp,
		hp_per_level,
		base_mp,
		mp_per_level,
		defence_bonuses,
		init_die,
		starting_gold,
		base_trained_skills,
		class_skills,
		starting_technicks,
		bonus_technicks,
		talent_trees: cls.talent_trees ?? [],
		progression,
		requirements: cls.requirements ?? null,
		class_features: cls.class_features ?? [],
		available_talent_trees: cls.available_talent_trees ?? []
	};
}

export interface AdvancedClassRequirementItem {
	kind: 'level' | 'skill' | 'technick' | 'talent' | 'special';
	label: string;
	text: string;
	met: boolean;
}

export interface AdvancedClassRequirementEvaluation {
	met: boolean;
	mechanical_met: boolean;
	mechanical_met_count: number;
	mechanical_total_count: number;
	completion_ratio: number;
	items: AdvancedClassRequirementItem[];
}

const WORD_TO_COUNT: Record<string, number> = {
	a: 1,
	an: 1,
	one: 1,
	two: 2,
	three: 3,
	four: 4,
	five: 5,
	'1': 1,
	'2': 2,
	'3': 3,
	'4': 4,
	'5': 5
};

const ROMAN_TIER_ORDER: Record<string, number> = {
	i: 1,
	ii: 2,
	iii: 3,
	iv: 4,
	v: 5
};

function normalizePrereqText(value: string | null | undefined): string {
	return String(value ?? '')
		.replace(/[\u2018\u2019]/g, "'")
		.replace(/\s+/g, ' ')
		.trim()
		.toLowerCase();
}

function compactPrereqKey(value: string | null | undefined): string {
	return normalizePrereqText(value).replace(/[^a-z0-9]+/g, '');
}

export function extractTalentTreeNames(treePart: string): string[] {
	const cleanedPart = String(treePart ?? '')
		.trim()
		.replace(/\.$/, '');
	if (!cleanedPart) return [];

	const rawChunks = cleanedPart.split(/[,;]|\b(?:or|and)\b/i);
	const trees: string[] = [];
	for (const raw of rawChunks) {
		let chunk = raw.trim();
		while (chunk) {
			const nextChunk = chunk.replace(/^(?:from|either|any|the|a|an|of)\s+/i, '').trim();
			if (nextChunk === chunk) break;
			chunk = nextChunk;
		}
		chunk = normalizePrereqText(chunk.replace(/\s+talent\s+trees?$/i, '').trim());
		if (chunk && !trees.includes(chunk)) {
			trees.push(chunk);
		}
	}
	return trees;
}

function cleanRequirementDisplayLabel(rawText: string): string {
	let cleaned = String(rawText ?? '')
		.trim()
		.replace(/^and\s+(?=either\b)/i, '')
		.replace(/\.$/, '')
		.trim();
	if (cleaned.toLowerCase().startsWith('either ')) {
		cleaned = cleaned[0].toUpperCase() + cleaned.slice(1);
	}
	return cleaned;
}

function skillEntryMatches(
	reqSkill: string,
	trainedLows: Set<string>,
	trainedCompacts: Set<string>
): boolean {
	const cleaned = reqSkill
		.trim()
		.replace(/^(?:and\s+)?either\s+/i, '')
		.replace(/\.$/, '')
		.trim();
	if (!cleaned) return true;
	const alternatives = cleaned
		.split(/\bor\b/i)
		.map((s) => s.trim())
		.filter(Boolean);
	for (const alt of alternatives) {
		const altNorm = normalizePrereqText(alt);
		const altCompact = compactPrereqKey(alt);
		if (trainedLows.has(altNorm) || (altCompact && trainedCompacts.has(altCompact))) {
			return true;
		}
		const anySub = altNorm.match(/^(lore|perform)\s*\(\s*any\s*\)$/);
		if (anySub) {
			const prefix = anySub[1];
			if ([...trainedLows].some((sk) => sk.startsWith(prefix))) {
				return true;
			}
		}
	}
	return false;
}

function technickEntryMatches(
	reqToken: string,
	activeTechLows: Set<string>,
	activeTechCompacts: Set<string>,
	focusedSkillCompacts?: Set<string> | null
): boolean {
	const cleaned = reqToken
		.trim()
		.replace(/^(?:and\s+)?either\s+/i, '')
		.replace(/\.$/, '')
		.trim();
	if (!cleaned) return true;
	const alternatives = cleaned
		.split(/\bor\b/i)
		.map((s) => s.trim())
		.filter(Boolean);
	for (const alt of alternatives) {
		const altNorm = normalizePrereqText(alt);
		const altCompact = compactPrereqKey(alt);
		if (activeTechLows.has(altNorm) || (altCompact && activeTechCompacts.has(altCompact))) {
			return true;
		}

		// Specific Skill Focus requirement, e.g. "Skill Focus (persuasion)" or "Skill Focus (perform instrument)"
		const sfMatch = altNorm.match(/^skill\s+focus\s*\(([^)]+)\)$/);
		if (sfMatch) {
			const hasSkillFocus =
				activeTechLows.has('skill focus') ||
				[...activeTechLows].some((t) => t.startsWith('skill focus ('));
			const targetSkillCompact = compactPrereqKey(sfMatch[1]);
			if (focusedSkillCompacts != null) {
				if (hasSkillFocus && focusedSkillCompacts.has(targetSkillCompact)) {
					return true;
				}
			} else if (activeTechLows.has('skill focus')) {
				return true;
			}
			continue;
		}

		// Parenthetical specialization (e.g. "Weapon Proficiency (polearms)"):
		// allow generic unspecialized technick ("Weapon Proficiency"), NEVER a different specialization
		// (so "Armour Proficiency (light)" never falsely satisfies "Armour Proficiency (heavy)").
		const specMatch = altNorm.match(/^(.+?)\s*\(([^)]+)\)$/);
		if (specMatch) {
			const baseAlt = specMatch[1].trim();
			if (baseAlt && activeTechLows.has(baseAlt)) {
				return true;
			}
			continue;
		}

		// Tiered Roman-numeral technick (e.g. "Dual Wield I" satisfied by "Dual Wield II" / "Dual Wield III")
		const romanMatch = altNorm.match(/^(.+?)\s+(i{1,3}|iv|v)$/);
		if (romanMatch) {
			const baseName = romanMatch[1].trim();
			const reqTier = ROMAN_TIER_ORDER[romanMatch[2]] ?? 1;
			for (const activeT of activeTechLows) {
				const activeRoman = activeT.match(/^(.+?)\s+(i{1,3}|iv|v)$/);
				if (
					activeRoman &&
					activeRoman[1].trim() === baseName &&
					(ROMAN_TIER_ORDER[activeRoman[2]] ?? 0) >= reqTier
				) {
					return true;
				}
			}
		}
	}
	return false;
}

function evaluateTalentRequirementProse(
	talentsText: string,
	selectedTalents: readonly string[],
	talentTreesByName: ReadonlyMap<string, Set<string>>
): boolean {
	const text = talentsText.trim().replace(/\.$/, '');
	if (!text) return true;

	const selectedCompacts = new Set(selectedTalents.map((t) => compactPrereqKey(t)).filter(Boolean));
	const normalizedTrees = new Map<string, Set<string>>();
	for (const [rawTreeName, rawTalents] of talentTreesByName.entries()) {
		const tKey = normalizePrereqText(rawTreeName);
		if (!tKey) continue;
		let bucket = normalizedTrees.get(tKey);
		if (!bucket) {
			bucket = new Set<string>();
			normalizedTrees.set(tKey, bucket);
		}
		for (const talName of rawTalents) {
			const cKey = compactPrereqKey(talName);
			if (cKey) bucket.add(cKey);
		}
	}

	const poolForTrees = (treeNames: readonly string[]): Set<string> => {
		const pool = new Set<string>();
		for (const tn of treeNames) {
			for (const tal of normalizedTrees.get(tn) ?? []) {
				pool.add(tal);
			}
		}
		return pool;
	};

	const intersectionCount = (a: Set<string>, b: Set<string>): number => {
		let count = 0;
		for (const item of a) {
			if (b.has(item)) count += 1;
		}
		return count;
	};

	// Pattern A: "Any <M> talent(s) from <Trees A>, and at least <N> other talent(s) from <Trees B>"
	const anyPlusOtherMatch = text.match(
		/^(?:any|at\s+least)?\s*(a|an|one|two|three|four|five|\d+)\s+talents?\s+from\s+(.+?)(?:,\s*|\s+)and\s+(?:at\s+least\s+)?(a|an|one|two|three|four|five|\d+)\s+other\s+talents?\s+from\s+(.+)$/i
	);
	if (anyPlusOtherMatch) {
		const needA = WORD_TO_COUNT[anyPlusOtherMatch[1].toLowerCase()] ?? 1;
		const treesA = extractTalentTreeNames(anyPlusOtherMatch[2]);
		const needB = WORD_TO_COUNT[anyPlusOtherMatch[3].toLowerCase()] ?? 1;
		const treesB = extractTalentTreeNames(anyPlusOtherMatch[4]);
		if ((treesA.length > 0 || treesB.length > 0) && normalizedTrees.size > 0) {
			const poolA = poolForTrees(treesA);
			const poolB = poolForTrees(treesB);
			const unionPool = new Set<string>([...poolA, ...poolB]);
			return (
				intersectionCount(selectedCompacts, poolA) >= needA &&
				intersectionCount(selectedCompacts, poolB) >= needB &&
				intersectionCount(selectedCompacts, unionPool) >= needA + needB
			);
		}
		return selectedCompacts.size >= needA + needB;
	}

	// Do NOT split on "and at least ... other" so Pattern 1 ("<Named>, and at least N other...") stays intact.
	const compoundParts = text.split(/,?\s+and\s+(?=any\s+)/i);
	const anyClausePools: Array<{ needed: number; pool: Set<string> }> = [];

	for (const rawPart of compoundParts) {
		const clause = rawPart.trim().replace(/\.$/, '');
		if (!clause) continue;

		// Pattern 1: "<Named Talent>, and at least <N> other talent(s) from <Trees>"
		const namedPlusMatch = clause.match(
			/^(.+?)(?:,\s*|\s+)and\s+at\s+least\s+(a|an|one|two|three|four|five|\d+)\s+other\s+talents?\s+from\s+(.+)$/i
		);
		if (namedPlusMatch) {
			const requiredKeys = namedPlusMatch[1]
				.split(/,|\band\b/i)
				.map((n) => compactPrereqKey(n))
				.filter(Boolean);
			const extraNeeded = WORD_TO_COUNT[namedPlusMatch[2].toLowerCase()] ?? 1;
			if (!requiredKeys.every((rk) => selectedCompacts.has(rk))) return false;
			const treeNames = extractTalentTreeNames(namedPlusMatch[3]);
			const reqSet = new Set(requiredKeys);
			if (treeNames.length > 0 && normalizedTrees.size > 0) {
				const pool = poolForTrees(treeNames);
				const otherCount = [...selectedCompacts].filter(
					(t) => pool.has(t) && !reqSet.has(t)
				).length;
				if (otherCount < extraNeeded) return false;
			} else {
				const otherCount = [...selectedCompacts].filter((t) => !reqSet.has(t)).length;
				if (otherCount < extraNeeded) return false;
			}
			continue;
		}

		// Pattern 2: "[Any | At least] <count> talent(s) from <Trees>"
		const anyMatch = clause.match(
			/^(?:(?:any|at\s+least)\s+)?(a|an|one|two|three|four|five|\d+)\s+(?:other\s+)?talents?\s+from\s+(.+)$/i
		);
		if (anyMatch) {
			const needed = WORD_TO_COUNT[anyMatch[1].toLowerCase()] ?? 1;
			const treeNames = extractTalentTreeNames(anyMatch[2]);
			if (treeNames.length > 0 && normalizedTrees.size > 0) {
				const pool = poolForTrees(treeNames);
				if (intersectionCount(selectedCompacts, pool) < needed) return false;
				anyClausePools.push({ needed, pool });
			} else if (selectedCompacts.size < needed) {
				return false;
			}
			continue;
		}

		// Pattern 3: Explicit comma/and-separated talent names
		if (!clause.toLowerCase().includes('talent tree')) {
			const requiredKeys = clause
				.split(/,|\band\b/i)
				.map((n) => compactPrereqKey(n))
				.filter(Boolean);
			if (requiredKeys.length > 0 && !requiredKeys.every((rk) => selectedCompacts.has(rk))) {
				return false;
			}
		}
	}

	if (anyClausePools.length >= 2) {
		const totalNeeded = anyClausePools.reduce((sum, entry) => sum + entry.needed, 0);
		const unionPool = new Set<string>();
		for (const entry of anyClausePools) {
			for (const tal of entry.pool) unionPool.add(tal);
		}
		if (intersectionCount(selectedCompacts, unionPool) < totalNeeded) {
			return false;
		}
	}

	return true;
}

export function buildTalentTreeLookup(
	classesCatalog: readonly Pick<ClassOption, 'talent_trees' | 'rules'>[]
): Map<string, Set<string>> {
	const map = new Map<string, Set<string>>();
	for (const cls of classesCatalog) {
		const trees = cls.talent_trees ?? cls.rules?.talent_trees ?? [];
		for (const tree of trees) {
			const key = normalizePrereqText(tree.name);
			if (!key) continue;
			let set = map.get(key);
			if (!set) {
				set = new Set<string>();
				map.set(key, set);
			}
			for (const tal of tree.talents ?? []) {
				const tn = tal.name.trim().toLowerCase();
				if (tn) set.add(tn);
			}
		}
	}
	return map;
}

export function evaluateAdvancedClassRequirements(
	cls: Pick<ClassOption, 'requirements'> | Pick<ClassRules, 'requirements'> | null | undefined,
	context: {
		level: number;
		trainedSkills: readonly string[];
		activeTechnicks: readonly string[];
		selectedTalents: readonly string[];
		talentTreesByName?: ReadonlyMap<string, Set<string>>;
		focusedSkills?: readonly string[] | null;
	}
): AdvancedClassRequirementEvaluation {
	const reqs = cls?.requirements;
	if (!reqs) {
		return {
			met: true,
			mechanical_met: true,
			mechanical_met_count: 0,
			mechanical_total_count: 0,
			completion_ratio: 1,
			items: []
		};
	}

	const items: AdvancedClassRequirementItem[] = [];
	const trainedLows = new Set(
		context.trainedSkills.map((s) => normalizePrereqText(s)).filter(Boolean)
	);
	const trainedCompacts = new Set(
		context.trainedSkills.map((s) => compactPrereqKey(s)).filter(Boolean)
	);
	const activeTechLows = new Set(
		context.activeTechnicks.map((t) => normalizePrereqText(t.replace(/\*+$/, ''))).filter(Boolean)
	);
	const activeTechCompacts = new Set(
		context.activeTechnicks.map((t) => compactPrereqKey(t.replace(/\*+$/, ''))).filter(Boolean)
	);
	const focusedSkillCompacts =
		context.focusedSkills != null
			? new Set(context.focusedSkills.map((s) => compactPrereqKey(s)).filter(Boolean))
			: null;
	const treeMap = context.talentTreesByName ?? new Map<string, Set<string>>();

	if (typeof reqs.min_level === 'number' && reqs.min_level > 0) {
		items.push({
			kind: 'level',
			label: `Character Level ${reqs.min_level}+`,
			text: `Minimum Character Level: ${reqs.min_level}`,
			met: context.level >= reqs.min_level
		});
	}

	for (const skill of reqs.trained_skills ?? []) {
		const cleaned = cleanRequirementDisplayLabel(skill);
		if (!cleaned) continue;
		items.push({
			kind: 'skill',
			label: `Trained: ${cleaned}`,
			text: `Trained Skill: ${cleaned}`,
			met: skillEntryMatches(cleaned, trainedLows, trainedCompacts)
		});
	}

	for (const tech of reqs.technicks ?? []) {
		const cleaned = cleanRequirementDisplayLabel(tech);
		if (!cleaned) continue;
		items.push({
			kind: 'technick',
			label: cleaned,
			text: `Technick: ${cleaned}`,
			met: technickEntryMatches(cleaned, activeTechLows, activeTechCompacts, focusedSkillCompacts)
		});
	}

	if (reqs.talents && reqs.talents.trim()) {
		items.push({
			kind: 'talent',
			label: 'Talents',
			text: reqs.talents.trim(),
			met: evaluateTalentRequirementProse(reqs.talents, context.selectedTalents, treeMap)
		});
	}

	for (const spec of reqs.special ?? []) {
		const sName = (spec.name || 'Special').trim();
		const sDesc = (spec.description || '').trim();
		items.push({
			kind: 'special',
			label: sName,
			text: sDesc ? `${sName}: ${sDesc}` : sName,
			met: true
		});
	}

	const mechanicalItems = items.filter((it) => it.kind !== 'special');
	const mechanicalTotal = mechanicalItems.length;
	const mechanicalMetCount = mechanicalItems.filter((it) => it.met).length;
	const mechanicalMet = mechanicalMetCount === mechanicalTotal;
	const completionRatio = mechanicalTotal === 0 ? 1 : mechanicalMetCount / mechanicalTotal;
	return {
		met: mechanicalMet,
		mechanical_met: mechanicalMet,
		mechanical_met_count: mechanicalMetCount,
		mechanical_total_count: mechanicalTotal,
		completion_ratio: completionRatio,
		items
	};
}

export type ClassCatalogSortMode = 'default' | 'prereqs_desc' | 'prereqs_asc' | 'name_asc';

export function compareClassesForCatalog(
	a: {
		cls: Pick<ClassOption, 'name' | 'class_tier'>;
		evalResult: AdvancedClassRequirementEvaluation | null;
	},
	b: {
		cls: Pick<ClassOption, 'name' | 'class_tier'>;
		evalResult: AdvancedClassRequirementEvaluation | null;
	},
	sortMode: ClassCatalogSortMode
): number {
	const aIsAdv = a.cls.class_tier === 'advanced';
	const bIsAdv = b.cls.class_tier === 'advanced';

	const comparePrereqProgress = (direction: 'desc' | 'asc'): number => {
		const aEval = a.evalResult;
		const bEval = b.evalResult;
		const aRatio = aEval ? aEval.completion_ratio : 1;
		const bRatio = bEval ? bEval.completion_ratio : 1;
		if (aRatio !== bRatio) {
			return direction === 'desc' ? bRatio - aRatio : aRatio - bRatio;
		}
		const aMet = aEval ? aEval.mechanical_met_count : 0;
		const bMet = bEval ? bEval.mechanical_met_count : 0;
		if (aMet !== bMet) {
			return direction === 'desc' ? bMet - aMet : aMet - bMet;
		}
		const aMissing = aEval ? aEval.mechanical_total_count - aEval.mechanical_met_count : 0;
		const bMissing = bEval ? bEval.mechanical_total_count - bEval.mechanical_met_count : 0;
		if (aMissing !== bMissing) {
			return direction === 'desc' ? aMissing - bMissing : bMissing - aMissing;
		}
		return a.cls.name.localeCompare(b.cls.name);
	};

	if (sortMode === 'name_asc') {
		return a.cls.name.localeCompare(b.cls.name);
	}
	if (sortMode === 'prereqs_desc' || sortMode === 'prereqs_asc') {
		// Prioritize Advanced Classes (which have prerequisites to evaluate) over Base Classes when sorting by prerequisites
		if (aIsAdv !== bIsAdv) return aIsAdv ? -1 : 1;
		if (aIsAdv && bIsAdv) {
			return comparePrereqProgress(sortMode === 'prereqs_desc' ? 'desc' : 'asc');
		}
		return a.cls.name.localeCompare(b.cls.name);
	}

	// Default: Base classes first (A-Z), then Advanced classes sorted Most Met -> Least Met
	if (aIsAdv !== bIsAdv) return aIsAdv ? 1 : -1;
	if (aIsAdv && bIsAdv) {
		return comparePrereqProgress('desc');
	}
	return a.cls.name.localeCompare(b.cls.name);
}

export function calculateHeroPoints(level: number, hasHeroic = false): number {
	const clamped = Math.max(1, Math.trunc(level || 1));
	const base = Math.min(4, 1 + Math.floor((clamped - 1) / 5));
	return base + (hasHeroic ? 1 : 0);
}

export function stepDownInitDie(baseDie: number, steps: number): number {
	const ordered = [12, 10, 8, 6, 4, 3];
	let closestIdx = 0;
	let minDiff = Infinity;
	for (let i = 0; i < ordered.length; i++) {
		const diff = Math.abs(ordered[i] - (baseDie || 8));
		if (diff < minDiff) {
			minDiff = diff;
			closestIdx = i;
		}
	}
	const nextIdx = Math.min(ordered.length - 1, closestIdx + Math.max(0, Math.trunc(steps)));
	return ordered[nextIdx];
}

export function evaluatePrerequisites(
	prerequisites: string[] | undefined,
	context: {
		level: number;
		finalAttributes: Record<AttributeKey, number>;
		trainedSkills: string[];
		activeTechnicks: string[];
		selectedTalents: string[];
	}
): { met: boolean; items: { text: string; met: boolean }[] } {
	if (!prerequisites || prerequisites.length === 0) {
		return { met: true, items: [] };
	}

	const trainedLower = new Set(context.trainedSkills.map((s) => s.trim().toLowerCase()));
	const hasAnyPerform = [...trainedLower].some((s) => s.startsWith('perform'));
	const hasAnyLore = [...trainedLower].some((s) => s.startsWith('lore'));
	const techLower = new Set(
		context.activeTechnicks.map((t) => t.replace(/\*+$/, '').trim().toLowerCase())
	);
	const talentLower = new Set(context.selectedTalents.map((t) => t.trim().toLowerCase()));

	if (talentLower.has('lay on hands')) trainedLower.add('medicine');
	if (talentLower.has('legerdemain')) trainedLower.add('deception');

	const items: { text: string; met: boolean }[] = [];
	let allMet = true;

	for (const rawReq of prerequisites) {
		const req = rawReq.trim();
		if (!req) continue;
		const reqLow = req.toLowerCase();
		let met: boolean;

		const lvlMatch = reqLow.match(/^character\s+level\s+(\d+)$/);
		if (lvlMatch) {
			met = context.level >= Number.parseInt(lvlMatch[1], 10);
		} else {
			const attrMatch = reqLow.match(
				/^(str|strength|vit|vitality|agi|agility|int|intelligence|mnd|mind|chr|cha|charisma)\s+(\d+)$/
			);
			if (attrMatch) {
				const attrKey = normalizeAttributeKey(attrMatch[1]);
				const needed = Number.parseInt(attrMatch[2], 10);
				met = attrKey ? (context.finalAttributes[attrKey] ?? 10) >= needed : false;
			} else if (reqLow.startsWith('trained in ')) {
				const target = reqLow.replace(/^trained in\s+/, '').trim();
				if (target.includes('performance') || target.includes('perform')) {
					met = hasAnyPerform;
				} else if (target.includes('lore')) {
					met = hasAnyLore;
				} else {
					met = trainedLower.has(target);
				}
			} else if (reqLow === 'toughness') {
				met = techLower.has('toughness') || techLower.has('hp up') || techLower.has('threshold up');
			} else {
				met = techLower.has(reqLow) || talentLower.has(reqLow);
			}
		}

		if (!met) allMet = false;
		items.push({ text: req, met });
	}

	return { met: allMet, items };
}

export function parseBulkValue(rawBulk: string | number | null | undefined): number {
	if (rawBulk == null) return 0;
	if (typeof rawBulk === 'number') return Math.max(0, rawBulk);
	const text = String(rawBulk).trim().toLowerCase();
	if (!text || text === '-') return 0;
	if (text.includes('1/10') || text.includes('light')) return 0.1;
	const fracMatch = text.match(/(\d+)\s*\/\s*(\d+)/);
	if (fracMatch) {
		const num = Number.parseFloat(fracMatch[1]);
		const den = Number.parseFloat(fracMatch[2]);
		return den > 0 ? num / den : 0;
	}
	const numMatch = text.match(/(\d+(?:\.\d+)?)/);
	return numMatch ? Number.parseFloat(numMatch[1]) : 0;
}

export function parseCostValue(rawCost: string | number | null | undefined): number {
	if (rawCost == null) return 0;
	if (typeof rawCost === 'number') return Math.max(0, Math.trunc(rawCost));
	const cleaned = String(rawCost).replace(/,/g, '').trim();
	const match = cleaned.match(/[-+]?\d+/);
	return match ? Math.max(0, Number.parseInt(match[0], 10)) : 0;
}

export function getSizeRank(size: string | null | undefined): number | null {
	if (!size) return null;
	const rank = SIZE_RANKS[String(size).trim().toLowerCase()];
	return rank === undefined ? null : rank;
}

export function parseSignedBonus(rawBonus: string | number | null | undefined): number {
	if (rawBonus == null) return 0;
	if (typeof rawBonus === 'number') return Number.isFinite(rawBonus) ? Math.trunc(rawBonus) : 0;
	const text = String(rawBonus).trim();
	if (!text || text === '-') return 0;
	const match = text.match(/[-+]?\d+/);
	return match ? Number.parseInt(match[0], 10) : 0;
}

export function hasShieldProficiency(allTechnicks: readonly string[]): boolean {
	return allTechnicks.some(
		(t) =>
			String(t)
				.replace(/[*†]+$/, '')
				.trim()
				.toLowerCase() === 'shield proficiency'
	);
}

export function canWieldOversizedOneHanded(wielderStr: number = 10): boolean {
	const strScore = Number.isFinite(wielderStr) ? Math.trunc(wielderStr) : 10;
	return strScore >= OVERSIZED_STR_ONE_HANDED_THRESHOLD;
}

/**
 * Classify a shield relative to the wielder's size and Strength score:
 * - Light Shield (1+ size smaller): Light Weapon or 1-Handed (2+ sizes smaller: Light Weapon only). 1/10 Bulk, 1H.
 * - Standard Shield (same size): 1-Handed weapon skill. 1 Bulk, 1H.
 * - Heavy Shield (1+ size larger): 2-Handed weapon skill (15+ Str may instead use 1-Handed). 2 Bulk.
 */
export function classifyShieldForWielder(
	shield: { size?: string | null },
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): ShieldClassification {
	const wielderRank = getSizeRank(wielderSize) ?? SIZE_RANKS.medium;
	const shieldRank = getSizeRank(shield.size);
	const sizeDiff = shieldRank !== null ? wielderRank - shieldRank : 0;

	if (shieldRank !== null && sizeDiff >= 1) {
		const mustUseLightSkill = sizeDiff >= 2;
		return {
			size_class: 'light',
			size_label: 'Light Shield',
			size_diff: sizeDiff,
			is_light: true,
			is_standard: false,
			is_heavy: false,
			must_use_light_skill: mustUseLightSkill,
			can_use_one_handed_with_str: false,
			requires_str_15_for_1h: false,
			allowed_skills: mustUseLightSkill ? ['Light Weapon'] : ['Light Weapon', '1-Handed'],
			bulk: 0.1,
			bulk_label: '1/10 Bulk',
			hands_required: 1
		};
	}

	if (shieldRank !== null && sizeDiff <= -1) {
		const canUse1H = canWieldOversizedOneHanded(wielderStr);
		return {
			size_class: 'heavy',
			size_label: 'Heavy Shield',
			size_diff: sizeDiff,
			is_light: false,
			is_standard: false,
			is_heavy: true,
			must_use_light_skill: false,
			can_use_one_handed_with_str: canUse1H,
			requires_str_15_for_1h: true,
			allowed_skills: canUse1H ? ['1-Handed', '2-Handed'] : ['2-Handed'],
			bulk: 2,
			bulk_label: '2 Bulk',
			hands_required: canUse1H ? 1 : 2
		};
	}

	return {
		size_class: 'standard',
		size_label: 'Standard Shield',
		size_diff: sizeDiff,
		is_light: false,
		is_standard: true,
		is_heavy: false,
		must_use_light_skill: false,
		can_use_one_handed_with_str: false,
		requires_str_15_for_1h: false,
		allowed_skills: ['1-Handed'],
		bulk: 1,
		bulk_label: '1 Bulk',
		hands_required: 1
	};
}

export function getShieldHandsRequired(
	shield: { size?: string | null },
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): 1 | 2 {
	return classifyShieldForWielder(shield, wielderSize, wielderStr).hands_required;
}

export function getShieldBlockSummary(
	shield: {
		id?: number | string | null;
		name?: string;
		category?: string | null;
		size?: string | null;
		attack_bonus?: string | number | null;
	},
	sheet: Pick<ComputedCharacterSheet, 'stats' | 'attributes' | 'technicks' | 'skills'> & {
		effects?: ComputedCharacterSheet['effects'];
	},
	preferredSkill?: string | null
): ShieldBlockSummary {
	const wielderSize = sheet.stats?.size ?? 'Medium';
	const wielderStr = sheet.attributes?.str ?? 10;
	const classification = classifyShieldForWielder(shield, wielderSize, wielderStr);

	const allTechnicks = sheet.technicks?.all ?? [];
	const hasWeaponFinesse = allTechnicks.some(
		(t) => t.replace(/\*+$/, '').trim().toLowerCase() === 'weapon finesse'
	);
	const proficient = hasShieldProficiency(allTechnicks);
	const proficiencyPenalty = proficient ? 0 : SHIELD_NON_PROFICIENT_CHECK_PENALTY;
	const cumulativePenalty = proficient
		? SHIELD_PROFICIENT_CUMULATIVE_PENALTY
		: SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY;
	const shieldAttackBonus = parseSignedBonus(shield.attack_bonus);

	const shieldItemKey = getEquipageItemKey({
		id: shield.id,
		name: shield.name ?? '',
		category: shield.category ?? 'Shields'
	});

	let effectAttackBonus = 0;
	const appliedShieldEffects: string[] = [];
	for (const eff of sheet.effects ?? []) {
		if (!eff.active) continue;
		if (eff.weapon_scoped) {
			if (!eff.source_item_key || eff.source_item_key !== shieldItemKey) continue;
		}
		const val = eff.value || 0;
		if (!val) continue;
		if (eff.target === 'attack' || eff.target === 'melee_attack') {
			effectAttackBonus += val;
			appliedShieldEffects.push(`${eff.source_name}: ${eff.label}`);
		}
	}

	const skillOptions: ShieldSkillOption[] = classification.allowed_skills.map((skillName) => {
		const entry = sheet.skills.list.find((s) => s.name === skillName);
		return {
			skill_name: skillName,
			block_mod:
				(entry?.modifier ?? 0) + shieldAttackBonus + proficiencyPenalty + effectAttackBonus,
			trained: Boolean(entry?.trained)
		};
	});

	let chosenOption: ShieldSkillOption;
	if (preferredSkill && classification.allowed_skills.includes(preferredSkill)) {
		chosenOption = skillOptions.find((opt) => opt.skill_name === preferredSkill) ?? skillOptions[0];
	} else if (skillOptions.length > 1) {
		chosenOption = [...skillOptions].sort((a, b) => {
			if (b.block_mod !== a.block_mod) return b.block_mod - a.block_mod;
			if (b.trained !== a.trained) return Number(b.trained) - Number(a.trained);
			const aPref =
				a.skill_name === 'Light Weapon' ? (hasWeaponFinesse ? 1 : 0) : hasWeaponFinesse ? 0 : 1;
			const bPref =
				b.skill_name === 'Light Weapon' ? (hasWeaponFinesse ? 1 : 0) : hasWeaponFinesse ? 0 : 1;
			return bPref - aPref;
		})[0];
	} else {
		chosenOption = skillOptions[0];
	}

	const baseBlockMod = chosenOption.block_mod;
	return {
		size_class: classification.size_class,
		size_label: classification.size_label,
		bulk: classification.bulk,
		bulk_label: classification.bulk_label,
		hands_required: classification.hands_required,
		proficient,
		proficiency_penalty: proficiencyPenalty,
		cumulative_block_penalty: cumulativePenalty,
		shield_attack_bonus: shieldAttackBonus,
		effect_attack_bonus: effectAttackBonus,
		applied_shield_effects: appliedShieldEffects,
		skill_name: chosenOption.skill_name,
		block_mod: baseBlockMod,
		allowed_skills: classification.allowed_skills,
		skill_options: skillOptions,
		must_use_light_skill: classification.must_use_light_skill,
		can_use_one_handed_with_str: classification.can_use_one_handed_with_str,
		requires_str_15_for_1h: classification.requires_str_15_for_1h,
		consecutive_block_mods: [
			baseBlockMod,
			baseBlockMod + cumulativePenalty,
			baseBlockMod + 2 * cumulativePenalty
		]
	};
}

/**
 * Classify a weapon relative to the wielder's size and Strength:
 * - Light (1+ size smaller melee weapon): can be thrown; Light Weapon or 1-Handed (2+ sizes smaller: Light Weapon only). 1/10 Bulk, 1H.
 * - Larger / Heavy (1+ size larger than wielder): requires 2 hands (2-Handed skill for melee),
 *   except creatures with 15+ Str may wield it 1-handed (shared with Heavy Shields).
 * - Bows are the only outlier and always require 2 hands regardless of size or Strength;
 *   Crossbows follow normal size-based handedness and the 15+ Str rule.
 */
export function classifyWeaponForWielder(
	weapon: { category?: string | null; size?: string | null },
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): WeaponClassification {
	const cat = String(weapon.category ?? '')
		.trim()
		.toLowerCase();
	const isMelee = MELEE_WEAPON_CATEGORIES.has(cat);
	const isBow = cat === 'bows';
	const isRanged = RANGED_WEAPON_CATEGORIES.has(cat);
	const isStaff = cat === 'staves';

	const wielderRank = getSizeRank(wielderSize) ?? SIZE_RANKS.medium;
	let weaponRank = getSizeRank(weapon.size);
	if (weaponRank === null) {
		if (cat === 'knives') {
			weaponRank = SIZE_RANKS.tiny;
		} else if (cat === 'polearms') {
			weaponRank = SIZE_RANKS.large;
		}
	}

	const sizeDiff = weaponRank !== null ? wielderRank - weaponRank : 0;
	const isLight = isMelee && weaponRank !== null && sizeDiff >= 1;
	const isHeavy = weaponRank !== null && sizeDiff <= -1;
	const mustUseLightSkill = isLight && sizeDiff >= 2;
	const canBeThrown = isLight;
	const requiresStr15For1H = isHeavy && !isBow;
	const canUseOneHandedWithStr = requiresStr15For1H && canWieldOversizedOneHanded(wielderStr);

	let allowedSkills: string[];
	if (isRanged) {
		allowedSkills = ['Ranged'];
	} else if (isStaff) {
		allowedSkills = ['Spellcraft'];
	} else if (isLight) {
		allowedSkills = mustUseLightSkill ? ['Light Weapon'] : ['Light Weapon', '1-Handed'];
	} else if (isMelee && isHeavy) {
		allowedSkills = canUseOneHandedWithStr ? ['1-Handed', '2-Handed'] : ['2-Handed'];
	} else {
		allowedSkills = ['1-Handed'];
	}

	const handsRequired: 1 | 2 = isBow ? 2 : isHeavy ? (canUseOneHandedWithStr ? 1 : 2) : 1;

	return {
		is_light: isLight,
		is_heavy: isHeavy,
		must_use_light_skill: mustUseLightSkill,
		can_be_thrown: canBeThrown,
		can_use_one_handed_with_str: canUseOneHandedWithStr,
		requires_str_15_for_1h: requiresStr15For1H,
		hands_required: handsRequired,
		size_diff: sizeDiff,
		allowed_skills: allowedSkills,
		light_bulk: isLight ? 0.1 : null
	};
}

export function getWeaponHandsRequired(
	weapon: { category?: string | null; size?: string | null },
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): 1 | 2 {
	return classifyWeaponForWielder(weapon, wielderSize, wielderStr).hands_required;
}

export interface EquipmentAcquisitionResult {
	ok: boolean;
	error?: string;
	equipment: CharacterEquipmentItem[];
	gold_current: number;
	cost: number;
}

export function applyEquipmentAcquisition(params: {
	equipment: CharacterEquipmentItem[];
	currentGold: number;
	item: CharacterEquipmentItem;
	mode: 'buy' | 'give';
}): EquipmentAcquisitionResult {
	const { equipment, currentGold, item, mode } = params;
	const safeGold = Math.max(0, Math.trunc(currentGold));
	const unitCost = Math.max(0, parseCostValue(item.cost ?? item.cost_value));

	if (mode === 'buy' && unitCost > safeGold) {
		return {
			ok: false,
			error: `Not enough gil to buy ${item.name} (costs ${unitCost.toLocaleString()} gil, have ${safeGold.toLocaleString()} gil). Use Give to add it without spending currency.`,
			equipment,
			gold_current: safeGold,
			cost: unitCost
		};
	}

	const lowName = item.name.trim().toLowerCase();
	const lowCat = (item.category ?? '').trim().toLowerCase();
	const existingIdx = equipment.findIndex(
		(e) =>
			e.name.trim().toLowerCase() === lowName && (e.category ?? '').trim().toLowerCase() === lowCat
	);

	let nextEquipment: CharacterEquipmentItem[];
	if (existingIdx >= 0) {
		nextEquipment = [...equipment];
		nextEquipment[existingIdx] = {
			...nextEquipment[existingIdx],
			quantity: nextEquipment[existingIdx].quantity + Math.max(1, Math.trunc(item.quantity || 1))
		};
	} else {
		nextEquipment = [
			...equipment,
			{
				...item,
				cost_value: unitCost,
				quantity: Math.max(1, Math.trunc(item.quantity || 1))
			}
		];
	}

	return {
		ok: true,
		equipment: nextEquipment,
		gold_current: mode === 'buy' ? safeGold - unitCost : safeGold,
		cost: mode === 'buy' ? unitCost : 0
	};
}

export function getDualWieldSummary(
	technicks: readonly string[] | null | undefined
): DualWieldSummary {
	const normalized = (technicks ?? []).map((t) => t.replace(/\*+$/, '').trim().toLowerCase());
	if (normalized.includes('dual wield iii')) {
		return { tier: 3, technick_label: 'Dual Wield III', penalty: DUAL_WIELD_TIER_PENALTIES[3] };
	}
	if (normalized.includes('dual wield ii')) {
		return { tier: 2, technick_label: 'Dual Wield II', penalty: DUAL_WIELD_TIER_PENALTIES[2] };
	}
	if (normalized.includes('dual wield i')) {
		return { tier: 1, technick_label: 'Dual Wield I', penalty: DUAL_WIELD_TIER_PENALTIES[1] };
	}
	return { tier: 0, technick_label: null, penalty: DUAL_WIELD_BASE_PENALTY };
}

export function canDualWieldEquippedWeapons(
	sheet: Pick<ComputedCharacterSheet, 'equipment' | 'stats' | 'attributes'>
): boolean {
	const meleeOneHanded = sheet.equipment.equipped_weapons.filter((w) => {
		const cat = (w.category ?? '').trim().toLowerCase();
		return (
			MELEE_WEAPON_CATEGORIES.has(cat) &&
			getWeaponHandsRequired(w, sheet.stats.size, sheet.attributes.str) === 1
		);
	});
	if (meleeOneHanded.length >= 2) {
		return true;
	}
	// Support a stacked pair of identical 1H melee weapons (e.g. "Dagger ×2") with an empty off-hand
	if (
		meleeOneHanded.length === 1 &&
		sheet.equipment.equipped_weapons.length === 1 &&
		!sheet.equipment.equipped_shield &&
		(meleeOneHanded[0].quantity ?? 1) >= 2
	) {
		return true;
	}
	return false;
}

export function getWeaponAttackSummary(
	weapon: {
		id?: number | string | null;
		name?: string;
		category: string;
		size?: string | null;
		damage?: string;
		damage_type?: string;
	},
	sheet: ComputedCharacterSheet,
	preferredSkill?: string | null,
	options?: { dualWielding?: boolean }
): WeaponAttackSummary {
	const classification = classifyWeaponForWielder(weapon, sheet.stats.size, sheet.attributes.str);
	const strMod = sheet.attribute_modifiers.str;
	const agiMod = sheet.attribute_modifiers.agi;
	const mndMod = sheet.attribute_modifiers.mnd;

	const hasWeaponFinesse = sheet.technicks.all.some(
		(t) => t.replace(/\*+$/, '').trim().toLowerCase() === 'weapon finesse'
	);
	const hasDeadShot = sheet.talents.selected.some((t) => t.trim().toLowerCase() === 'dead shot');

	const skillOptions: WeaponSkillOption[] = classification.allowed_skills.map((skillName) => {
		const entry = sheet.skills.list.find((s) => s.name === skillName);
		return {
			skill_name: skillName,
			attack_mod: entry?.modifier ?? 0,
			trained: Boolean(entry?.trained)
		};
	});

	let chosenSkill: string;
	if (preferredSkill && classification.allowed_skills.includes(preferredSkill)) {
		chosenSkill = preferredSkill;
	} else if (skillOptions.length > 1) {
		chosenSkill = [...skillOptions].sort((a, b) => {
			if (b.attack_mod !== a.attack_mod) return b.attack_mod - a.attack_mod;
			if (b.trained !== a.trained) return Number(b.trained) - Number(a.trained);
			const aPref =
				a.skill_name === 'Light Weapon' ? (hasWeaponFinesse ? 1 : 0) : hasWeaponFinesse ? 0 : 1;
			const bPref =
				b.skill_name === 'Light Weapon' ? (hasWeaponFinesse ? 1 : 0) : hasWeaponFinesse ? 0 : 1;
			return bPref - aPref;
		})[0].skill_name;
	} else {
		chosenSkill = classification.allowed_skills[0];
	}

	const cat = weapon.category.trim().toLowerCase();
	let damageMod = strMod;
	let finesseApplied = false;

	if (classification.is_light) {
		if (hasWeaponFinesse) {
			damageMod = Math.max(agiMod, strMod);
			finesseApplied = true;
		} else {
			damageMod = strMod;
		}
	} else if (RANGED_WEAPON_CATEGORIES.has(cat)) {
		if (hasDeadShot) {
			damageMod = Math.max(1, agiMod, strMod);
		} else if (cat === 'crossbows') {
			damageMod = 0;
		} else {
			damageMod = strMod;
		}
	} else if (cat === 'staves') {
		damageMod = mndMod;
	} else if (chosenSkill === '2-Handed') {
		damageMod = strMod * 2;
	}

	const chosenEntry = skillOptions.find((s) => s.skill_name === chosenSkill);
	const isRangedWeapon = RANGED_WEAPON_CATEGORIES.has(cat);
	const isMeleeWeapon = MELEE_WEAPON_CATEGORIES.has(cat);
	const weaponItemKey = getEquipageItemKey({
		id: weapon.id,
		name: weapon.name ?? '',
		category: weapon.category
	});

	let effectAttackBonus = 0;
	let effectDamageBonus = 0;
	const appliedWeaponEffects: string[] = [];

	for (const eff of sheet.effects ?? []) {
		if (!eff.active) continue;
		if (eff.weapon_scoped) {
			if (!eff.source_item_key || eff.source_item_key !== weaponItemKey) continue;
		}
		const val = eff.value || 0;
		if (!val) continue;
		if (
			eff.target === 'attack' ||
			(eff.target === 'melee_attack' && isMeleeWeapon) ||
			(eff.target === 'ranged_attack' && isRangedWeapon)
		) {
			effectAttackBonus += val;
			appliedWeaponEffects.push(`${eff.source_name}: ${eff.label}`);
		} else if (
			eff.target === 'damage' ||
			(eff.target === 'melee_damage' && isMeleeWeapon) ||
			(eff.target === 'ranged_damage' && isRangedWeapon)
		) {
			effectDamageBonus += val;
			appliedWeaponEffects.push(`${eff.source_name}: ${eff.label}`);
		}
	}

	const dualWield = getDualWieldSummary(sheet.technicks.all);
	const dualWieldApplied = Boolean(
		options?.dualWielding && isMeleeWeapon && classification.hands_required === 1
	);
	const dualWieldPenalty = dualWieldApplied ? dualWield.penalty : 0;
	const totalAttackBonus = effectAttackBonus + dualWieldPenalty;

	const adjustedSkillOptions =
		totalAttackBonus !== 0
			? skillOptions.map((opt) => ({
					...opt,
					attack_mod: opt.attack_mod + totalAttackBonus
				}))
			: skillOptions;

	return {
		skill_name: chosenSkill,
		attack_mod: (chosenEntry?.attack_mod ?? 0) + totalAttackBonus,
		damage_mod: damageMod + effectDamageBonus,
		is_light: classification.is_light,
		is_heavy: classification.is_heavy,
		must_use_light_skill: classification.must_use_light_skill,
		can_be_thrown: classification.can_be_thrown,
		can_use_one_handed_with_str: classification.can_use_one_handed_with_str,
		requires_str_15_for_1h: classification.requires_str_15_for_1h,
		hands_required: classification.hands_required,
		finesse_applied: finesseApplied,
		allowed_skills: classification.allowed_skills,
		skill_options: adjustedSkillOptions,
		effect_attack_bonus: effectAttackBonus,
		effect_damage_bonus: effectDamageBonus,
		applied_weapon_effects: appliedWeaponEffects,
		dual_wield_applied: dualWieldApplied,
		dual_wield_penalty: dualWieldPenalty,
		dual_wield_tier: dualWield.tier,
		dual_wield_technick: dualWield.technick_label
	};
}

export function calculateCharacterSheet(
	buildData: Partial<CharacterBuildData>,
	options?: {
		race?: RaceOption | null;
		cls?: ClassOption | null;
		classesCatalog?: ClassOption[];
		skillsCatalog?: SkillOption[];
		technicksCatalog?: TechnickOption[];
	}
): ComputedCharacterSheet {
	const fallbackLevel = Math.min(
		MAX_BUILDER_LEVEL,
		Math.max(MIN_CHARACTER_LEVEL, Math.trunc(buildData.level ?? 1))
	);
	const raceRules = parseRaceRules(options?.race);

	const classById = new Map<number, ClassOption>();
	const classByName = new Map<string, ClassOption>();
	const registerClassOpt = (opt: ClassOption | null | undefined) => {
		if (!opt) return;
		if (opt.id != null) classById.set(opt.id, opt);
		if (opt.name) classByName.set(opt.name.trim().toLowerCase(), opt);
	};
	registerClassOpt(options?.cls);
	for (const c of options?.classesCatalog ?? []) {
		registerClassOpt(c);
	}

	interface ResolvedClassInternal {
		class_id: number | null;
		class_name: string | null;
		level: number;
		is_starting: boolean;
		rules: ClassRules;
		starting_technick_choice: string | null;
		available_starting_technicks: string[];
		bonus_technicks_pool: string[];
		talent_slots: number;
		talents_selected: number;
		talent_tree: string | null;
		selected_talent_tree: string | null;
		used_talent_trees: string[];
		bonus_technick_slots: number;
	}

	const resolvedClasses: ResolvedClassInternal[] = [];
	const rawClasses = Array.isArray(buildData.classes) ? buildData.classes : [];
	if (rawClasses.length > 0) {
		const seenKeys = new Map<string, number>();
		for (let idx = 0; idx < rawClasses.length; idx += 1) {
			const entry = rawClasses[idx];
			if (!entry) continue;
			const cid = entry.class_id != null ? Number(entry.class_id) : null;
			const cname = entry.class_name?.trim() || null;
			const clv = Math.max(1, Math.trunc(entry.level || 1));

			const matched =
				(cid != null ? classById.get(cid) : undefined) ??
				(cname ? classByName.get(cname.toLowerCase()) : undefined) ??
				(idx === 0 ? (options?.cls ?? undefined) : undefined);
			const parsed = parseClassRules(matched);
			const resolvedName = parsed.name ?? cname ?? `Class ${idx + 1}`;
			const resolvedId = cid ?? matched?.id ?? null;
			const dedupeKey =
				resolvedId != null ? `id:${resolvedId}` : `name:${resolvedName.toLowerCase()}`;
			const choiceStr = entry.starting_technick_choice
				? entry.starting_technick_choice.replace(/\*+$/, '').trim() || null
				: null;
			const treeChoiceStr = entry.talent_tree ? entry.talent_tree.trim() || null : null;

			const existingIdx = seenKeys.get(dedupeKey);
			if (existingIdx != null) {
				resolvedClasses[existingIdx].level += clv;
				if (!resolvedClasses[existingIdx].starting_technick_choice && choiceStr) {
					resolvedClasses[existingIdx].starting_technick_choice = choiceStr;
				}
				if (!resolvedClasses[existingIdx].talent_tree && treeChoiceStr) {
					resolvedClasses[existingIdx].talent_tree = treeChoiceStr;
				}
			} else {
				seenKeys.set(dedupeKey, resolvedClasses.length);
				resolvedClasses.push({
					class_id: resolvedId,
					class_name: resolvedName,
					level: clv,
					is_starting: resolvedClasses.length === 0,
					rules: parsed,
					starting_technick_choice: choiceStr,
					available_starting_technicks: [],
					bonus_technicks_pool: [],
					talent_slots: 0,
					talents_selected: 0,
					talent_tree: treeChoiceStr,
					selected_talent_tree: null,
					used_talent_trees: [],
					bonus_technick_slots: 0
				});
			}
		}
	}

	if (resolvedClasses.length === 0) {
		const primaryRules = parseClassRules(options?.cls);
		resolvedClasses.push({
			class_id: buildData.class_id ?? options?.cls?.id ?? null,
			class_name: primaryRules.name ?? buildData.class_name ?? null,
			level: fallbackLevel,
			is_starting: true,
			rules: primaryRules,
			starting_technick_choice: null,
			available_starting_technicks: [],
			bonus_technicks_pool: [],
			talent_slots: 0,
			talents_selected: 0,
			talent_tree: null,
			selected_talent_tree: null,
			used_talent_trees: [],
			bonus_technick_slots: 0
		});
	}

	if (resolvedClasses.length > MAX_BUILDER_LEVEL) {
		throw new Error(
			`Character build has ${resolvedClasses.length} distinct classes, exceeding the maximum level cap of ${MAX_BUILDER_LEVEL}.`
		);
	}

	let totalClassLevels = resolvedClasses.reduce((sum, c) => sum + c.level, 0);
	if (totalClassLevels > MAX_BUILDER_LEVEL) {
		let overflow = totalClassLevels - MAX_BUILDER_LEVEL;
		for (let i = resolvedClasses.length - 1; i >= 0 && overflow > 0; i -= 1) {
			const reducible = Math.max(0, resolvedClasses[i].level - 1);
			const take = Math.min(reducible, overflow);
			resolvedClasses[i].level -= take;
			overflow -= take;
		}
		totalClassLevels = resolvedClasses.reduce((sum, c) => sum + c.level, 0);
	}

	const level = Math.min(MAX_BUILDER_LEVEL, Math.max(MIN_CHARACTER_LEVEL, totalClassLevels));
	const startingClass = resolvedClasses[0];
	const classRules = startingClass.rules;
	const isMulticlass = resolvedClasses.length > 1;
	const skillsCatalog =
		options?.skillsCatalog && options.skillsCatalog.length > 0
			? options.skillsCatalog
			: CANONICAL_SKILLS;

	const method: AttributeMethod =
		buildData.attribute_method === 'point_buy' ||
		buildData.attribute_method === 'rolling' ||
		buildData.attribute_method === 'manual'
			? buildData.attribute_method
			: 'standard_array';

	const defaultStandard: Record<AttributeKey, number> = {
		str: 16,
		vit: 14,
		agi: 12,
		int: 10,
		mnd: 10,
		chr: 8
	};
	const baseScores: Record<AttributeKey, number> = {
		str: Math.max(1, Math.trunc(buildData.base_attributes?.str ?? defaultStandard.str)),
		vit: Math.max(1, Math.trunc(buildData.base_attributes?.vit ?? defaultStandard.vit)),
		agi: Math.max(1, Math.trunc(buildData.base_attributes?.agi ?? defaultStandard.agi)),
		int: Math.max(1, Math.trunc(buildData.base_attributes?.int ?? defaultStandard.int)),
		mnd: Math.max(1, Math.trunc(buildData.base_attributes?.mnd ?? defaultStandard.mnd)),
		chr: Math.max(1, Math.trunc(buildData.base_attributes?.chr ?? defaultStandard.chr))
	};

	const flexChoice: AttributeKey =
		normalizeAttributeKey(buildData.racial_attribute_choice) ?? 'str';
	const racialAdjustments: Record<AttributeKey, number> = {
		str: 0,
		vit: 0,
		agi: 0,
		int: 0,
		mnd: 0,
		chr: 0
	};
	for (const k of ATTRIBUTES) {
		let adj = raceRules.fixed_adjustments[k] ?? 0;
		if (raceRules.flexible_adjustment && k === flexChoice) {
			adj += raceRules.flexible_adjustment;
		}
		racialAdjustments[k] = adj;
	}

	const reachedMilestones = ATTRIBUTE_INCREASE_LEVELS.filter((m) => level >= m);
	const levelIncTotals: Record<AttributeKey, number> = {
		str: 0,
		vit: 0,
		agi: 0,
		int: 0,
		mnd: 0,
		chr: 0
	};
	const milestoneSelections: Record<string, AttributeKey[]> = {};
	const warnings: string[] = [];

	const rawIncreases = buildData.level_attribute_increases ?? {};
	for (const m of reachedMilestones) {
		const mKey = String(m);
		const picks = rawIncreases[mKey] ?? [];
		const cleanPicks: AttributeKey[] = [];
		for (const p of picks) {
			const norm = normalizeAttributeKey(p);
			if (norm && !cleanPicks.includes(norm) && cleanPicks.length < 2) {
				cleanPicks.push(norm);
			}
		}
		milestoneSelections[mKey] = cleanPicks;
		for (const attr of cleanPicks) {
			levelIncTotals[attr] += 1;
		}
	}

	const finalAttributes = {} as Record<AttributeKey, number>;
	const attributeModifiers = {} as Record<AttributeKey, number>;
	const attributesDetail = {} as Record<AttributeKey, AttributeDetail>;

	for (const k of ATTRIBUTES) {
		const cap = raceRules.attribute_caps[k] ?? DEFAULT_ATTRIBUTE_CAP;
		const unclamped = baseScores[k] + racialAdjustments[k] + levelIncTotals[k];
		const exceedsCap = unclamped > cap;
		if (exceedsCap) {
			warnings.push(`${ATTRIBUTE_NAMES[k]} score (${unclamped}) exceeds racial cap (${cap}).`);
		}
		const finalScore = Math.min(cap, Math.max(1, unclamped));
		const mod = calculateAttributeModifier(finalScore);
		finalAttributes[k] = finalScore;
		attributeModifiers[k] = mod;
		attributesDetail[k] = {
			base: baseScores[k],
			racial: racialAdjustments[k],
			level_increase: levelIncTotals[k],
			unclamped,
			final: finalScore,
			modifier: mod,
			cap,
			exceeds_cap: exceedsCap
		};
	}

	const pointBuyInfo = calculatePointBuyCost(baseScores);
	const standardArrayValid = validateStandardArray(baseScores);
	if (method === 'point_buy' && !pointBuyInfo.is_valid) {
		warnings.push(`Point Buy allocation spent ${pointBuyInfo.spent} / ${POINT_BUY_BUDGET} points.`);
	} else if (method === 'standard_array' && !standardArrayValid) {
		warnings.push('Base attributes do not match the Standard Array (16, 14, 12, 10, 10, 8).');
	}

	const expectedIncreases = reachedMilestones.length * 2;
	const usedIncreases = Object.values(levelIncTotals).reduce((a, b) => a + b, 0);
	if (usedIncreases < expectedIncreases) {
		warnings.push(
			`You have ${expectedIncreases - usedIncreases} unallocated level-up attribute increase(s).`
		);
	}

	const startingTechnicks = [...classRules.starting_technicks];
	const startingLower = new Set(startingTechnicks.map((t) => t.toLowerCase()));
	const combinedBonusTechnicksPool: string[] = [];
	const combinedBonusPoolLower = new Set<string>();

	const addToBonusPool = (name: string, targetList: string[], includeInCombined: boolean) => {
		const clean = name.replace(/\*+$/, '').trim();
		if (!clean) return;
		const low = clean.toLowerCase();
		if (!targetList.some((x) => x.toLowerCase() === low)) {
			targetList.push(clean);
		}
		if (includeInCombined && !combinedBonusPoolLower.has(low)) {
			combinedBonusPoolLower.add(low);
			combinedBonusTechnicksPool.push(clean);
		}
	};

	for (let idx = 0; idx < resolvedClasses.length; idx += 1) {
		const clsEntry = resolvedClasses[idx];
		const cStarting = [...clsEntry.rules.starting_technicks];
		const cHasBonusSlots = clsEntry.level >= 2;
		const cBonusPool: string[] = [];
		for (const bt of clsEntry.rules.bonus_technicks) {
			addToBonusPool(bt, cBonusPool, cHasBonusSlots);
		}

		if (idx > 0) {
			let chosenStart: string | null = null;
			const reqChoice = clsEntry.starting_technick_choice;
			if (reqChoice) {
				if (cStarting.length === 0) {
					chosenStart = reqChoice;
				} else {
					const found = cStarting.find((st) => st.toLowerCase() === reqChoice.toLowerCase());
					if (found) chosenStart = found;
				}
			}
			if (!chosenStart && cStarting.length > 0) {
				chosenStart = cStarting.find((st) => !startingLower.has(st.toLowerCase())) ?? cStarting[0];
			}
			clsEntry.starting_technick_choice = chosenStart;
			if (chosenStart) {
				startingTechnicks.push(chosenStart);
				startingLower.add(chosenStart.toLowerCase());
			}
			for (const st of cStarting) {
				if (!chosenStart || st.toLowerCase() !== chosenStart.toLowerCase()) {
					addToBonusPool(st, cBonusPool, cHasBonusSlots);
				}
			}
		}

		clsEntry.available_starting_technicks = cStarting;
		clsEntry.bonus_technicks_pool = cBonusPool;
	}

	const characterTechnicks = (buildData.character_technicks ?? []).map((t) =>
		t.replace(/\*+$/, '').trim()
	);
	const classBonusTechnicks = (buildData.class_bonus_technicks ?? []).map((t) =>
		t.replace(/\*+$/, '').trim()
	);
	const allTechnicks = [...startingTechnicks, ...characterTechnicks, ...classBonusTechnicks];
	const allTechCounts: Record<string, number> = {};
	for (const t of allTechnicks) {
		const k = t.toLowerCase();
		allTechCounts[k] = (allTechCounts[k] ?? 0) + 1;
	}

	const characterTechnickSlots = Math.floor((level + 1) / 2) + raceRules.bonus_character_technicks;
	const classBonusTechnickSlots = resolvedClasses.reduce(
		(sum, c) => sum + (c.rules.class_tier === 'advanced' ? 0 : Math.floor(c.level / 2)),
		0
	);

	const selectedTalents = (buildData.talents ?? []).map((t) => t.trim()).filter(Boolean);
	const talentSlots = resolvedClasses.reduce((sum, c) => sum + Math.floor((c.level + 1) / 2), 0);

	const combinedTalentTrees = resolvedClasses.flatMap((c) => c.rules.talent_trees);
	const classTreeMaps = resolvedClasses.map((clsEntry) =>
		clsEntry.rules.talent_trees
			.map((tree) => ({
				name: tree.name.trim(),
				talents: new Set(tree.talents.map((t) => t.name.trim().toLowerCase()).filter(Boolean))
			}))
			.filter((entry) => entry.name.length > 0)
	);
	const explicitTrees: (string | null)[] = resolvedClasses.map((clsEntry, idx) => {
		if (!clsEntry.talent_tree) return null;
		const expLow = clsEntry.talent_tree.trim().toLowerCase();
		const matched = classTreeMaps[idx].find((tr) => tr.name.toLowerCase() === expLow);
		return matched ? matched.name : null;
	});

	// Attribute each selected talent to one owning class so shared trees (e.g. Fighter on
	// Warrior + Gladiator/Berserker) do not double-count base class talents into advanced classes.
	const assignedTalents: string[][] = resolvedClasses.map(() => []);
	const claimedIndices = new Set<number>();
	const primaryClaimedTree: (string | null)[] = [...explicitTrees];

	for (let idx = 0; idx < resolvedClasses.length; idx += 1) {
		const cTalentSlots = Math.floor((resolvedClasses[idx].level + 1) / 2);
		const treePairs = classTreeMaps[idx];
		const expTree = explicitTrees[idx];
		let targetTreeLows: Set<string> | null = null;
		if (expTree) {
			targetTreeLows = treePairs.find((tr) => tr.name === expTree)?.talents ?? null;
		} else {
			for (const tr of treePairs) {
				const hasUnclaimed = selectedTalents.some(
					(t, i) => !claimedIndices.has(i) && tr.talents.has(t.toLowerCase())
				);
				if (hasUnclaimed) {
					primaryClaimedTree[idx] = tr.name;
					targetTreeLows = tr.talents;
					break;
				}
			}
		}

		if (targetTreeLows) {
			for (let i = 0; i < selectedTalents.length; i += 1) {
				if (assignedTalents[idx].length >= cTalentSlots) break;
				if (!claimedIndices.has(i) && targetTreeLows.has(selectedTalents[i].toLowerCase())) {
					assignedTalents[idx].push(selectedTalents[i]);
					claimedIndices.add(i);
				}
			}
		}
	}

	// Pass 2: assign any leftover talents (over-budget or multi-tree conflicts)
	for (let i = 0; i < selectedTalents.length; i += 1) {
		if (claimedIndices.has(i)) continue;
		const talLow = selectedTalents[i].toLowerCase();
		let targetIdx = -1;
		for (let idx = 0; idx < resolvedClasses.length; idx += 1) {
			const prefTree = primaryClaimedTree[idx];
			if (
				prefTree &&
				classTreeMaps[idx].some((tr) => tr.name === prefTree && tr.talents.has(talLow))
			) {
				targetIdx = idx;
				break;
			}
		}
		if (targetIdx < 0) {
			for (let idx = 0; idx < resolvedClasses.length; idx += 1) {
				if (classTreeMaps[idx].some((tr) => tr.talents.has(talLow))) {
					targetIdx = idx;
					break;
				}
			}
		}
		if (targetIdx >= 0) {
			assignedTalents[targetIdx].push(selectedTalents[i]);
			claimedIndices.add(i);
		}
	}

	const talentsByClass: ComputedClassTalentBudget[] = resolvedClasses.map((clsEntry, idx) => {
		const assignedLows = new Set(assignedTalents[idx].map((t) => t.toLowerCase()));
		const cSelectedCount = assignedTalents[idx].length;
		const usedTrees: string[] = [];
		for (const tr of classTreeMaps[idx]) {
			const treeHasAssigned = [...assignedLows].some((t) => tr.talents.has(t));
			if (treeHasAssigned && !usedTrees.includes(tr.name)) {
				usedTrees.push(tr.name);
			}
		}

		const selectedTree = explicitTrees[idx] ?? usedTrees[0] ?? null;
		const cTalentSlots = Math.floor((clsEntry.level + 1) / 2);
		clsEntry.talent_slots = cTalentSlots;
		clsEntry.talents_selected = cSelectedCount;
		clsEntry.selected_talent_tree = selectedTree;
		clsEntry.used_talent_trees = usedTrees;
		clsEntry.bonus_technick_slots =
			clsEntry.rules.class_tier === 'advanced' ? 0 : Math.floor(clsEntry.level / 2);
		return {
			class_id: clsEntry.class_id,
			class_name: clsEntry.class_name,
			level: clsEntry.level,
			slots_total: cTalentSlots,
			selected_count: cSelectedCount,
			selected_talent_tree: selectedTree,
			used_talent_trees: usedTrees,
			assigned_talents: assignedTalents[idx]
		};
	});

	// Equipment & Armour
	const inventoryItems: CharacterEquipmentItem[] = (buildData.equipment ?? []).map((item) => {
		const rawBulk = item.bulk;
		const hasExplicitBulk =
			rawBulk != null && String(rawBulk).trim() !== '' && String(rawBulk).trim() !== '-';
		let bulkVal = parseBulkValue(item.bulk ?? item.bulk_value);
		const catLow = (item.category || 'General Equipment').trim().toLowerCase();
		if (catLow.includes('shield')) {
			if (!hasExplicitBulk && (item.size || bulkVal === 0)) {
				bulkVal = classifyShieldForWielder(item, raceRules.size, finalAttributes.str).bulk;
			}
		} else if (bulkVal === 0 && classifyWeaponForWielder(item, raceRules.size).is_light) {
			bulkVal = 0.1;
		}
		return {
			...item,
			name: item.name.trim(),
			category: (item.category || 'General Equipment').trim(),
			quantity: Math.max(1, Math.trunc(item.quantity || 1)),
			cost_value: parseCostValue(item.cost ?? item.cost_value),
			bulk_value: Math.round(bulkVal * 100) / 100,
			equipped: Boolean(item.equipped)
		};
	});

	const isArmourCategory = (catLow: string): boolean =>
		catLow.includes('armour') || catLow.includes('armor');
	const isShieldCategory = (catLow: string): boolean => catLow.includes('shield');
	const isAccessoryCategory = (catLow: string): boolean =>
		catLow === 'accessories' || catLow === 'accessory';
	const isTomeCategory = (catLow: string): boolean => catLow === 'tomes' || catLow === 'tome';

	let equippedArmour: CharacterEquipmentItem | null = null;
	let equippedShield: CharacterEquipmentItem | null = null;
	const equippedWeapons: CharacterEquipmentItem[] = [];
	const equippedAccessories: CharacterEquipmentItem[] = [];
	const equippedTomes: CharacterEquipmentItem[] = [];
	const equippedOther: CharacterEquipmentItem[] = [];

	for (const item of inventoryItems) {
		if (!item.equipped) continue;
		const catLow = item.category.toLowerCase();
		if (isArmourCategory(catLow)) {
			if (!equippedArmour) {
				equippedArmour = item;
			}
		} else if (isShieldCategory(catLow)) {
			if (!equippedShield) {
				equippedShield = item;
			}
		} else if (WEAPON_CATEGORIES.has(catLow)) {
			equippedWeapons.push(item);
		} else if (isAccessoryCategory(catLow)) {
			equippedAccessories.push(item);
		} else if (isTomeCategory(catLow)) {
			equippedTomes.push(item);
		} else {
			equippedOther.push(item);
		}
	}

	const handsUsed =
		equippedWeapons.reduce(
			(sum, w) => sum + getWeaponHandsRequired(w, raceRules.size, finalAttributes.str),
			0
		) +
		(equippedShield
			? getShieldHandsRequired(equippedShield, raceRules.size, finalAttributes.str)
			: 0);
	const freeHands = Math.max(0, 2 - handsUsed);

	let armourRefBonus = 0;
	let armourDr = 0;
	let armourMaxAgi: number | null = null;
	let effectiveAcp = 0;

	let isProficientInArmour = false;
	if (equippedArmour) {
		const catLow = equippedArmour.category.toLowerCase();
		armourRefBonus = parseCostValue(equippedArmour.reflex_bonus);
		armourDr = parseCostValue(equippedArmour.damage_reduction);

		const rawMaxAgi = equippedArmour.max_agility_bonus;
		if (rawMaxAgi != null && String(rawMaxAgi).trim() !== '' && String(rawMaxAgi).trim() !== '-') {
			const m = String(rawMaxAgi).match(/[-+]?\d+/);
			if (m) armourMaxAgi = Number.parseInt(m[0], 10);
		}

		let parsedAcp = 0;
		if (equippedArmour.armour_check_penalty != null) {
			const m = String(equippedArmour.armour_check_penalty).match(/[-+]?\d+/);
			if (m) parsedAcp = Math.abs(Number.parseInt(m[0], 10));
		}

		let proficient = true;
		if (catLow.includes('light')) {
			proficient = (allTechCounts['armour proficiency (light)'] ?? 0) > 0;
		} else if (catLow.includes('heavy')) {
			proficient = (allTechCounts['armour proficiency (heavy)'] ?? 0) > 0;
		} else if (catLow.includes('mystic')) {
			proficient = (allTechCounts['armour proficiency (mystic)'] ?? 0) > 0;
		}
		isProficientInArmour = proficient;

		if (!proficient) {
			effectiveAcp = parsedAcp;
		}
	}

	const hasSlowAndSteady = raceRules.traits.some(
		(t) => t.name.trim().toLowerCase() === 'slow and steady'
	);
	const rawActiveEffectIds = Array.isArray(buildData.play_state?.active_effect_ids)
		? buildData.play_state.active_effect_ids.map((id) => String(id).trim()).filter(Boolean)
		: [];
	const eligibleEquippedItems: CharacterEquipmentItem[] = [];
	if (equippedArmour) eligibleEquippedItems.push(equippedArmour);
	if (equippedShield) eligibleEquippedItems.push(equippedShield);
	for (const item of inventoryItems) {
		if (!item.equipped) continue;
		const cLow = item.category.toLowerCase();
		if (isArmourCategory(cLow) || isShieldCategory(cLow)) continue;
		eligibleEquippedItems.push(item);
	}

	const effectEval = evaluateTechnickAndTalentEffects({
		level,
		allTechnicks,
		selectedTalents,
		technicksCatalog: options?.technicksCatalog,
		talentTrees: combinedTalentTrees,
		equippedItems: eligibleEquippedItems,
		knownSkillNames: skillsCatalog.map((s) => s.name),
		intMod: attributeModifiers.int,
		activeEffectIds: rawActiveEffectIds,
		unarmedWithoutShield: equippedWeapons.length === 0 && !equippedShield,
		proficientInEquippedArmour: Boolean(equippedArmour && isProficientInArmour),
		equippedArmourCategory: equippedArmour?.category ?? '',
		hasSlowAndSteady
	});

	if (armourMaxAgi != null) {
		armourMaxAgi += effectEval.totals.armour_max_agi;
	}
	armourRefBonus += effectEval.totals.armour_ref;
	armourDr += effectEval.totals.armour_dr + effectEval.totals.dr;

	const vitMod = attributeModifiers.vit;
	const agiMod = attributeModifiers.agi;
	const mndMod = attributeModifiers.mnd;
	const intMod = attributeModifiers.int;
	const strMod = attributeModifiers.str;

	const misc = buildData.misc_modifiers ?? {
		hp: 0,
		mp: 0,
		ref: 0,
		fort: 0,
		will: 0,
		break_threshold: 0
	};

	const equipageHpBonus = effectEval.effects
		.filter((e) => e.active && e.source_type === 'equipage' && e.target === 'hp')
		.reduce((sum, e) => sum + (e.value || 0), 0);
	const equipageMpBonus = effectEval.effects
		.filter((e) => e.active && e.source_type === 'equipage' && e.target === 'mp')
		.reduce((sum, e) => sum + (e.value || 0), 0);

	const lv1Hp = Math.max(1, classRules.base_hp + vitMod);
	const perLevelHp = Math.max(1, classRules.hp_per_level + vitMod);
	let extraLevelHp = (startingClass.level - 1) * perLevelHp;
	for (const mc of resolvedClasses.slice(1)) {
		const mcHpPerLvl = Math.max(1, mc.rules.hp_per_level + vitMod);
		extraLevelHp += mc.level * mcHpPerLvl;
	}
	const technickHpBonus = effectEval.totals.hp;
	const computedMaxHp = lv1Hp + extraLevelHp + technickHpBonus + (misc.hp || 0);
	const maxHp =
		buildData.is_quick_create && buildData.custom_max_hp != null
			? Math.max(1, Math.trunc(buildData.custom_max_hp) + equipageHpBonus)
			: computedMaxHp;

	const lv1Mp = Math.max(0, classRules.base_mp + mndMod);
	const perLevelMp = Math.max(1, classRules.mp_per_level + mndMod);
	let extraLevelMp = (startingClass.level - 1) * perLevelMp;
	for (const mc of resolvedClasses.slice(1)) {
		const mcMpPerLvl = Math.max(1, mc.rules.mp_per_level + mndMod);
		extraLevelMp += mc.level * mcMpPerLvl;
	}
	const technickMpBonus = effectEval.totals.mp;
	const computedMaxMp = Math.max(0, lv1Mp + extraLevelMp + technickMpBonus + (misc.mp || 0));
	const maxMp =
		buildData.is_quick_create && buildData.custom_max_mp != null
			? Math.max(0, Math.trunc(buildData.custom_max_mp) + equipageMpBonus)
			: computedMaxMp;

	const elvenHeritageChoice: DefenceKey =
		buildData.elven_heritage_defence === 'ref' || buildData.elven_heritage_defence === 'fort'
			? buildData.elven_heritage_defence
			: 'will';

	const raceRef =
		raceRules.defence_bonuses.ref +
		(raceRules.has_elven_heritage && elvenHeritageChoice === 'ref' ? 2 : 0);
	const raceFort =
		raceRules.defence_bonuses.fort +
		(raceRules.has_elven_heritage && elvenHeritageChoice === 'fort' ? 2 : 0);
	const raceWill =
		raceRules.defence_bonuses.will +
		(raceRules.has_elven_heritage && elvenHeritageChoice === 'will' ? 2 : 0);

	const classRef = Math.max(...resolvedClasses.map((c) => c.rules.defence_bonuses.ref));
	const classFort = Math.max(...resolvedClasses.map((c) => c.rules.defence_bonuses.fort));
	const classWill = Math.max(...resolvedClasses.map((c) => c.rules.defence_bonuses.will));

	const effectRef = effectEval.totals.ref;
	const effectFort = effectEval.totals.fort;
	const effectWill = effectEval.totals.will;

	const effectiveAgiForRef = armourMaxAgi != null ? Math.min(agiMod, armourMaxAgi) : agiMod;

	const reflexDefence =
		10 +
		level +
		effectiveAgiForRef +
		classRef +
		raceRef +
		armourRefBonus +
		effectRef +
		(misc.ref || 0);
	const fortitudeDefence =
		10 + level + vitMod + classFort + raceFort + effectFort + (misc.fort || 0);
	const willDefence = 10 + level + mndMod + classWill + raceWill + effectWill + (misc.will || 0);

	const breakThreshold =
		fortitudeDefence + effectEval.totals.break_threshold + (misc.break_threshold || 0);

	const baseInitDie = classRules.init_die;
	const initDieSides = stepDownInitDie(baseInitDie, effectEval.totals.init_die_steps);
	const initDie =
		buildData.is_quick_create && buildData.custom_init_bonus?.trim()
			? buildData.custom_init_bonus.trim()
			: `d${initDieSides}`;
	const heroPointsMax = calculateHeroPoints(level, false) + effectEval.totals.hero_points;

	const hasOrcResilient = raceRules.traits.some((t) => t.name.trim().toLowerCase() === 'resilient');
	const secondWindHeal =
		Math.max(1, Math.floor(maxHp / 4)) +
		(hasOrcResilient ? 5 + Math.floor(level / 2) : 0) +
		effectEval.totals.second_wind_heal;
	const secondWindUses = 1 + effectEval.totals.second_wind_uses;
	const baseSpeed = Math.max(1, raceRules.base_speed + effectEval.totals.speed);
	const baseSenseParts = (raceRules.special_senses ?? '')
		.split(',')
		.map((s) => s.trim())
		.filter((s) => s && s.toLowerCase() !== 'none');
	for (const extraSense of effectEval.totals.senses) {
		if (!baseSenseParts.includes(extraSense)) {
			baseSenseParts.push(extraSense);
		}
	}
	const mergedSpecialSenses = baseSenseParts.length > 0 ? baseSenseParts.join(', ') : 'None';

	// Skills
	const skillFocusCount = allTechCounts['skill focus'] ?? 0;

	const trainedSkillSlots =
		Math.max(1, classRules.base_trained_skills + intMod) +
		raceRules.bonus_trained_skills +
		effectEval.totals.skill_slots;

	const trainedSkills = (buildData.trained_skills ?? []).map((s) => s.trim()).filter(Boolean);
	const trainedLower = new Set(trainedSkills.map((s) => s.toLowerCase()));
	const focusedSkills = (buildData.focused_skills ?? []).map((s) => s.trim()).filter(Boolean);
	const focusedLower = new Set(focusedSkills.map((s) => s.toLowerCase()));

	const eligibleClassSkillsLower = new Set(
		[...resolvedClasses.flatMap((c) => c.rules.class_skills), ...raceRules.racial_class_skills].map(
			(s) => s.toLowerCase()
		)
	);

	const hasBardEducated = effectEval.flags.untrained_lore;
	const hasAgileManoeuvres = effectEval.flags.unarmed_agi;
	const halfLevel = Math.floor(level / 2);

	const computedSkills: ComputedSkillEntry[] = skillsCatalog.map((sk) => {
		const sName = sk.name;
		const sLow = sName.toLowerCase();
		let attrKey = normalizeAttributeKey(sk.attribute) ?? 'str';
		if (sLow === 'unarmed' && hasAgileManoeuvres && agiMod > strMod) {
			attrKey = 'agi';
		}
		const attrMod = attributeModifiers[attrKey];
		const isClassSkill = eligibleClassSkillsLower.has(sLow);
		const isTrained = trainedLower.has(sLow);
		const isFocused = isTrained && focusedLower.has(sLow);
		const trainedBonus = isTrained ? 5 : 0;
		const focusBonus = isFocused ? 5 : 0;
		const racialBonus = raceRules.skill_bonuses[sName] ?? 0;

		let talentBonus =
			(effectEval.totals.talent_skill_bonuses[sLow] ?? 0) +
			(sLow.startsWith('lore') ? (effectEval.totals.talent_skill_bonuses['lore'] ?? 0) : 0) +
			(sLow.startsWith('perform') ? (effectEval.totals.talent_skill_bonuses['perform'] ?? 0) : 0);
		const technickSkillBonus =
			(effectEval.totals.technick_skill_bonuses[sLow] ?? 0) +
			(sLow.startsWith('lore') ? (effectEval.totals.technick_skill_bonuses['lore'] ?? 0) : 0) +
			(sLow.startsWith('perform') ? (effectEval.totals.technick_skill_bonuses['perform'] ?? 0) : 0);
		let canUse = !sk.trained_only || isTrained;
		if (sLow.startsWith('lore') && hasBardEducated) {
			canUse = true;
			if (!isTrained) talentBonus += 5;
			else if (!isFocused) talentBonus += 2;
		}

		const acpPenalty = sk.armour_check_penalty ? effectiveAcp : 0;
		const totalMod =
			halfLevel +
			attrMod +
			trainedBonus +
			focusBonus +
			racialBonus +
			talentBonus +
			technickSkillBonus -
			acpPenalty;

		if (isTrained && !isClassSkill && eligibleClassSkillsLower.size > 0) {
			warnings.push(`Skill '${sName}' is trained but is not on your class skill list.`);
		}

		return {
			name: sName,
			attribute: ATTRIBUTE_ABBR[attrKey],
			class_skill: isClassSkill,
			trained: isTrained,
			focused: isFocused,
			trained_only: sk.trained_only,
			can_use: canUse,
			armour_check_penalty: sk.armour_check_penalty,
			acp_applied: acpPenalty ? -acpPenalty : 0,
			modifier: totalMod,
			breakdown: {
				half_level: halfLevel,
				attribute_mod: attrMod,
				trained_bonus: trainedBonus,
				focus_bonus: focusBonus,
				racial_bonus: racialBonus,
				talent_bonus: talentBonus,
				technick_bonus: technickSkillBonus,
				acp_penalty: acpPenalty ? -acpPenalty : 0
			},
			description: sk.description
		};
	});

	const unarmedSkillEntry = computedSkills.find((s) => s.name.toLowerCase() === 'unarmed');
	const highestBrawlerTier =
		(allTechCounts['brawler iii'] ?? 0) > 0
			? 3
			: (allTechCounts['brawler ii'] ?? 0) > 0
				? 2
				: (allTechCounts['brawler i'] ?? 0) > 0
					? 1
					: 0;
	const holdingNoItems = equippedWeapons.length === 0 && !equippedShield;
	const activeBrawlerTier = holdingNoItems ? highestBrawlerTier : 0;
	const baseUnarmedDieIdx = raceRules.size === 'Small' ? 0 : 1;
	const unarmedDieIdx = Math.min(
		UNARMED_DIE_PROGRESSION.length - 1,
		baseUnarmedDieIdx + activeBrawlerTier
	);

	let unarmedEffectAtk = 0;
	let unarmedEffectDmg = 0;
	const unarmedAppliedEffects: string[] = [];
	for (const eff of effectEval.effects) {
		if (!eff.active || eff.weapon_scoped) continue;
		const val = eff.value || 0;
		if (!val) continue;
		if (eff.target === 'attack' || eff.target === 'melee_attack') {
			unarmedEffectAtk += val;
			unarmedAppliedEffects.push(`${eff.source_name}: ${eff.label}`);
		} else if (eff.target === 'damage' || eff.target === 'melee_damage') {
			unarmedEffectDmg += val;
			unarmedAppliedEffects.push(`${eff.source_name}: ${eff.label}`);
		}
	}

	const shieldProficient = hasShieldProficiency(allTechnicks);
	const equippedShieldBlock: ShieldBlockSummary | null = equippedShield
		? getShieldBlockSummary(equippedShield, {
				stats: { size: raceRules.size } as ComputedCharacterSheet['stats'],
				attributes: finalAttributes,
				technicks: { all: allTechnicks } as ComputedCharacterSheet['technicks'],
				skills: { list: computedSkills } as ComputedCharacterSheet['skills'],
				effects: effectEval.effects
			})
		: null;

	const unarmedStrike: UnarmedStrikeSummary = {
		skill_name: 'Unarmed',
		attack_mod: (unarmedSkillEntry?.modifier ?? halfLevel + strMod) + unarmedEffectAtk,
		damage_die: UNARMED_DIE_PROGRESSION[unarmedDieIdx],
		damage_mod: strMod + unarmedEffectDmg,
		damage_type: 'Blunt',
		brawler_tier: activeBrawlerTier,
		uses_agi: Boolean(hasAgileManoeuvres && agiMod > strMod),
		provokes_counterattack: highestBrawlerTier === 0,
		applied_effects: unarmedAppliedEffects
	};

	if (trainedSkills.length > trainedSkillSlots) {
		warnings.push(
			`Selected ${trainedSkills.length} trained skills, exceeding limit of ${trainedSkillSlots}.`
		);
	}
	if (focusedSkills.length > skillFocusCount) {
		warnings.push(
			`Selected ${focusedSkills.length} Skill Focus skill(s), but Skill Focus technick is taken ${skillFocusCount} time(s).`
		);
	}
	if (characterTechnicks.length > characterTechnickSlots) {
		warnings.push(
			`Selected ${characterTechnicks.length} character technick(s), exceeding limit of ${characterTechnickSlots}.`
		);
	}
	if (classBonusTechnicks.length > classBonusTechnickSlots) {
		warnings.push(
			`Selected ${classBonusTechnicks.length} class bonus technick(s), exceeding limit of ${classBonusTechnickSlots}.`
		);
	} else if (classBonusTechnicks.length > 0) {
		// Verify each selected bonus technick can be assigned to a class pool
		// that grants it, respecting each class's floor(level / 2) capacity.
		const slotPools: Set<string>[] = [];
		for (const clsEntry of resolvedClasses) {
			const cap = Math.floor(clsEntry.level / 2);
			if (cap <= 0) continue;
			const poolNorms = new Set(
				clsEntry.bonus_technicks_pool
					.map((p) => p.replace(/\*+$/, '').trim().toLowerCase())
					.filter(Boolean)
			);
			for (let s = 0; s < cap; s += 1) {
				slotPools.push(poolNorms);
			}
		}

		const poolAccepts = (pool: Set<string>, pickNorm: string): boolean => {
			if (pool.size === 0) return true;
			if (pool.has(pickNorm)) return true;
			if (pickNorm === 'weapon proficiency') {
				for (const p of pool) {
					if (p.startsWith('weapon proficiency')) return true;
				}
			}
			if (pickNorm.startsWith('weapon proficiency') && pool.has('weapon proficiency')) {
				return true;
			}
			return false;
		};

		const pickNorms = classBonusTechnicks.map((t) => t.replace(/\*+$/, '').trim().toLowerCase());
		const slotOwner = new Array<number>(slotPools.length).fill(-1);

		const tryMatch = (pickIdx: number, visited: Set<number>): boolean => {
			const pNorm = pickNorms[pickIdx];
			for (let sIdx = 0; sIdx < slotPools.length; sIdx += 1) {
				if (visited.has(sIdx) || !poolAccepts(slotPools[sIdx], pNorm)) continue;
				visited.add(sIdx);
				if (slotOwner[sIdx] === -1 || tryMatch(slotOwner[sIdx], visited)) {
					slotOwner[sIdx] = pickIdx;
					return true;
				}
			}
			return false;
		};

		let unassignable = false;
		for (let idxPick = 0; idxPick < pickNorms.length; idxPick += 1) {
			if (!tryMatch(idxPick, new Set<number>())) {
				unassignable = true;
				break;
			}
		}
		if (unassignable) {
			warnings.push(
				"Selected class bonus technick(s) cannot be assigned within each class's bonus technick pool and level capacity."
			);
		}
	}
	if (selectedTalents.length > talentSlots) {
		warnings.push(
			`Selected ${selectedTalents.length} talent(s), exceeding limit of ${talentSlots}.`
		);
	}
	for (const tc of talentsByClass) {
		const cLabel = tc.class_name ?? 'Class';
		if (tc.used_talent_trees.length > 1) {
			warnings.push(
				`Selected talents from multiple ${cLabel} talent trees (${tc.used_talent_trees.join(', ')}). Each class is restricted to 1 talent tree.`
			);
		} else if (
			tc.selected_talent_tree &&
			tc.used_talent_trees.length === 1 &&
			tc.used_talent_trees[0].toLowerCase() !== tc.selected_talent_tree.toLowerCase()
		) {
			warnings.push(
				`Selected ${cLabel} talents from '${tc.used_talent_trees[0]}', which conflicts with chosen talent tree '${tc.selected_talent_tree}'. Each class is restricted to 1 talent tree.`
			);
		}
	}
	if (isMulticlass) {
		for (const tc of talentsByClass) {
			if (tc.selected_count > tc.slots_total) {
				warnings.push(
					`Selected ${tc.selected_count} ${tc.class_name ?? 'Class'} talent(s), exceeding ${tc.class_name ?? 'Class'} limit of ${tc.slots_total}.`
				);
			}
		}
		if (options?.technicksCatalog && options.technicksCatalog.length > 0) {
			const techByName = new Map(
				options.technicksCatalog.map((t) => [t.name.trim().toLowerCase(), t])
			);
			for (const mc of resolvedClasses.slice(1)) {
				const chosenSt = mc.starting_technick_choice;
				if (!chosenSt) continue;
				const matchedTech = techByName.get(chosenSt.toLowerCase());
				if (matchedTech?.prerequisites && matchedTech.prerequisites.length > 0) {
					const prereqRes = evaluatePrerequisites(matchedTech.prerequisites, {
						level,
						finalAttributes,
						trainedSkills,
						activeTechnicks: allTechnicks.filter((t) => t.toLowerCase() !== chosenSt.toLowerCase()),
						selectedTalents
					});
					if (!prereqRes.met) {
						warnings.push(
							`Multiclass starting technick '${chosenSt}' (${mc.class_name ?? 'Class'}) does not meet prerequisites.`
						);
					}
				}
			}
		}
	}

	// Advanced Class prerequisites & level-cap warnings (non-blocking for GM waivers)
	const talentTreesLookup = buildTalentTreeLookup([
		...(options?.classesCatalog ?? []),
		...resolvedClasses.map((c) => ({ talent_trees: c.rules.talent_trees }))
	]);
	const getMinLevelReq = (rules: ClassRules): number => {
		if (rules.class_tier !== 'advanced') return 0;
		const rawMin = rules.requirements?.min_level;
		return typeof rawMin === 'number' && Number.isFinite(rawMin)
			? Math.max(0, Math.trunc(rawMin))
			: 0;
	};

	for (const clsEntry of resolvedClasses) {
		if (clsEntry.rules.class_tier !== 'advanced') continue;
		const cLabel = clsEntry.class_name ?? clsEntry.rules.name ?? 'Advanced Class';
		const cMaxLvl = clsEntry.rules.max_level || 10;
		if (clsEntry.level > cMaxLvl) {
			warnings.push(
				`${cLabel} level (${clsEntry.level}) exceeds maximum Advanced Class level of ${cMaxLvl}.`
			);
		}
		const reqMinLevel = getMinLevelReq(clsEntry.rules);
		const priorLevel =
			reqMinLevel > 0
				? resolvedClasses
						.filter((other) => other !== clsEntry && getMinLevelReq(other.rules) < reqMinLevel)
						.reduce((sum, other) => sum + other.level, 0)
				: level;
		const advEval = evaluateAdvancedClassRequirements(clsEntry.rules, {
			level: priorLevel,
			trainedSkills,
			activeTechnicks: allTechnicks,
			selectedTalents,
			talentTreesByName: talentTreesLookup,
			focusedSkills
		});
		for (const reqItem of advEval.items) {
			if (reqItem.kind !== 'special' && !reqItem.met) {
				if (reqItem.kind === 'level') {
					warnings.push(
						`${cLabel} prerequisite not met: ${reqItem.text} (have ${priorLevel} prior base/lower-tier levels before taking ${cLabel}).`
					);
				} else {
					warnings.push(`${cLabel} prerequisite not met: ${reqItem.text}.`);
				}
			}
		}
	}

	const arcaneStudyCount = allTechCounts['arcane study'] ?? 0;
	const bardicStudyCount = allTechCounts['bardic study'] ?? 0;
	const maxSpellsKnown = arcaneStudyCount * Math.max(1, 1 + intMod);
	const maxPerformancesKnown = bardicStudyCount * Math.max(1, 1 + intMod);
	const knownSpells = buildData.spells ?? [];
	const knownPerformances = buildData.performances ?? [];
	if (knownSpells.length > maxSpellsKnown) {
		warnings.push(
			`Selected ${knownSpells.length} spell(s), exceeding Arcane Study limit of ${maxSpellsKnown}.`
		);
	}
	if (knownPerformances.length > maxPerformancesKnown) {
		warnings.push(
			`Selected ${knownPerformances.length} performance(s), exceeding Bardic Study limit of ${maxPerformancesKnown}.`
		);
	}

	const computedStartingGold = calculateStartingGold(classRules.starting_gold, level);
	const startingGold =
		buildData.starting_gold_override != null
			? Math.max(0, Math.trunc(buildData.starting_gold_override))
			: computedStartingGold;
	const goldSpent = inventoryItems.reduce((acc, item) => acc + item.cost_value * item.quantity, 0);
	const goldRemaining = startingGold - goldSpent;
	if (goldRemaining < 0) {
		warnings.push(`Equipment cost (${goldSpent} gp) exceeds starting gold (${startingGold} gp).`);
	}
	if (!buildData.allow_uncommon_gear) {
		const nonCommon = inventoryItems
			.filter((i) => i.availability && i.availability.trim().toLowerCase() !== 'common')
			.map((i) => i.name);
		if (nonCommon.length > 0) {
			if (level === 1) {
				warnings.push(
					`Level 1 characters are restricted to Common gear (${nonCommon.join(', ')}).`
				);
			} else {
				warnings.push(
					`Higher-availability gear (${nonCommon.join(', ')}) requires GM discretion when starting above 1st level.`
				);
			}
		}
	}

	const bulkTotal =
		Math.round(
			inventoryItems.reduce((acc, item) => acc + item.bulk_value * item.quantity, 0) * 100
		) / 100;
	const bulkLimit = Math.max(1, 5 + strMod + effectEval.totals.bulk_limit);

	const linguistCount = allTechCounts['linguist'] ?? 0;
	const bonusLanguageSlots = Math.max(0, intMod) + linguistCount * Math.max(1, 1 + intMod);
	const allLanguages = [...raceRules.known_languages];
	for (const lang of buildData.bonus_languages ?? []) {
		const clean = lang.trim();
		if (clean && !allLanguages.includes(clean)) {
			allLanguages.push(clean);
		}
	}

	const rawBio: Partial<CharacterBioData> = buildData.bio ?? {};
	const bio: CharacterBioData = {
		ethos: (rawBio.ethos ?? '').trim(),
		gender: (rawBio.gender ?? '').trim(),
		age: (rawBio.age ?? '').trim(),
		height: (rawBio.height ?? '').trim(),
		weight: (rawBio.weight ?? '').trim(),
		eye_colour: (rawBio.eye_colour ?? '').trim(),
		skin_colour: (rawBio.skin_colour ?? '').trim(),
		hair_colour: (rawBio.hair_colour ?? '').trim(),
		deity: (rawBio.deity ?? '').trim(),
		background: (rawBio.background ?? '').trim(),
		notes: (rawBio.notes ?? '').trim(),
		languages: allLanguages,
		bonus_language_slots: bonusLanguageSlots
	};

	const rawPlay = buildData.play_state ?? {};
	const hpCurrent =
		rawPlay.hp_current != null
			? Math.min(maxHp, Math.max(0, Math.trunc(rawPlay.hp_current)))
			: maxHp;
	const mpCurrent =
		rawPlay.mp_current != null
			? Math.min(maxMp, Math.max(0, Math.trunc(rawPlay.mp_current)))
			: maxMp;
	const breakGauge =
		rawPlay.break_gauge != null ? Math.min(0, Math.max(-5, Math.trunc(rawPlay.break_gauge))) : 0;
	const heroPointsCurrent =
		rawPlay.hero_points_current != null
			? Math.min(heroPointsMax, Math.max(0, Math.trunc(rawPlay.hero_points_current)))
			: heroPointsMax;
	const goldCurrent =
		rawPlay.gold_current != null
			? Math.max(0, Math.trunc(rawPlay.gold_current))
			: Math.max(0, goldRemaining);
	const secondWindUsed =
		rawPlay.second_wind_used != null
			? Math.min(secondWindUses, Math.max(0, Math.trunc(rawPlay.second_wind_used)))
			: 0;
	const progression = calculateXpProgress(level, rawPlay.xp_current);

	const boundAeons = (buildData.aeons ?? []).map((a) => a.trim()).filter(Boolean);
	let summonerLevel = 0;
	let hasAeonFeature = false;
	for (const c of resolvedClasses) {
		if ((c.class_name ?? '').trim().toLowerCase() === 'summoner') {
			summonerLevel = Math.max(summonerLevel, c.level);
			hasAeonFeature = true;
		}
		for (const feat of c.rules.class_features ?? []) {
			if ((feat.name ?? '').toLowerCase().includes('aeon')) {
				hasAeonFeature = true;
				summonerLevel = Math.max(summonerLevel, c.level);
			}
		}
	}
	const canSummonAeons = hasAeonFeature || boundAeons.length > 0;

	const rawFeatureUses = rawPlay.feature_uses ?? {};
	const normalizedFeatureUses: NonNullable<CharacterPlayState['feature_uses']> = {};
	for (const [key, val] of Object.entries(rawFeatureUses)) {
		if (Object.keys(normalizedFeatureUses).length >= 100) break;
		const cleanKey = key.trim().slice(0, 200);
		if (!cleanKey || !val || typeof val !== 'object') continue;
		const fMax = Math.min(12, Math.max(1, Math.trunc(Number(val.max || 1))));
		const fUsed = Math.min(fMax, Math.max(0, Math.trunc(Number(val.used || 0))));
		const fReset =
			val.reset === 'encounter' || val.reset === 'day' || val.reset === 'custom'
				? val.reset
				: 'day';
		normalizedFeatureUses[cleanKey] = { used: fUsed, max: fMax, reset: fReset };
	}

	const normalizedPinnedFeatures: string[] = [];
	for (const pf of rawPlay.pinned_features ?? []) {
		const cleaned = String(pf).trim().slice(0, 200);
		if (cleaned && !normalizedPinnedFeatures.includes(cleaned)) {
			normalizedPinnedFeatures.push(cleaned);
			if (normalizedPinnedFeatures.length >= 100) break;
		}
	}

	const rawActiveAeon = rawPlay.active_aeon;
	const normalizedActiveAeon =
		rawActiveAeon && typeof rawActiveAeon === 'object' && rawActiveAeon.name?.trim()
			? {
					name: rawActiveAeon.name.trim().slice(0, 120),
					hp_current: Math.max(0, Math.trunc(Number(rawActiveAeon.hp_current || 0))),
					mp_current: Math.max(0, Math.trunc(Number(rawActiveAeon.mp_current || 0))),
					turns_remaining:
						rawActiveAeon.turns_remaining != null
							? Math.max(0, Math.trunc(Number(rawActiveAeon.turns_remaining)))
							: null,
					summoned: Boolean(rawActiveAeon.summoned ?? true)
				}
			: null;

	const classesSummaryList: ComputedClassSummary[] = resolvedClasses.map((c) => ({
		class_id: c.class_id,
		class_name: c.class_name,
		class_tier: c.rules.class_tier,
		max_level: c.rules.max_level,
		level: c.level,
		is_starting: c.is_starting,
		talent_slots: c.talent_slots,
		talents_selected: c.talents_selected,
		selected_talent_tree: c.selected_talent_tree,
		bonus_technick_slots: c.bonus_technick_slots,
		starting_technick_choice: c.starting_technick_choice,
		available_starting_technicks: c.available_starting_technicks,
		bonus_technicks_pool: c.bonus_technicks_pool
	}));
	const classSummaryStr = isMulticlass
		? classesSummaryList.map((c) => `${c.class_name ?? 'Class'} ${c.level}`).join(' / ')
		: classRules.name;

	return {
		level,
		race_name: raceRules.name,
		class_name: classRules.name,
		class_summary: classSummaryStr,
		is_multiclass: isMulticlass,
		classes: classesSummaryList,
		attribute_method: method,
		racial_attribute_choice: flexChoice,
		elven_heritage_defence: elvenHeritageChoice,
		attributes: finalAttributes,
		attribute_modifiers: attributeModifiers,
		attributes_detail: attributesDetail,
		attribute_generation: {
			method,
			point_buy: pointBuyInfo,
			standard_array_valid: standardArrayValid,
			milestones_reached: reachedMilestones,
			milestone_selections: milestoneSelections,
			level_increases_allowed: expectedIncreases,
			level_increases_used: usedIncreases
		},
		stats: {
			max_hp: maxHp,
			hp_current: hpCurrent,
			lv1_hp: lv1Hp,
			per_level_hp: perLevelHp,
			technick_hp_bonus: technickHpBonus,
			max_mp: maxMp,
			mp_current: mpCurrent,
			lv1_mp: lv1Mp,
			per_level_mp: perLevelMp,
			technick_mp_bonus: technickMpBonus,
			defences: {
				ref: reflexDefence,
				fort: fortitudeDefence,
				will: willDefence,
				breakdown: {
					base: 10,
					level,
					agi_mod: effectiveAgiForRef,
					vit_mod: vitMod,
					mnd_mod: mndMod,
					class: { ref: classRef, fort: classFort, will: classWill },
					race: { ref: raceRef, fort: raceFort, will: raceWill },
					armour_ref: armourRefBonus,
					technick: {
						ref: effectRef,
						fort: effectFort,
						will: effectWill
					},
					misc: {
						ref: misc.ref || 0,
						fort: misc.fort || 0,
						will: misc.will || 0
					}
				}
			},
			break_threshold: breakThreshold,
			break_gauge: breakGauge,
			damage_reduction: armourDr,
			init_die: initDie,
			init_die_sides: initDieSides,
			speed: baseSpeed,
			size: raceRules.size,
			special_senses: mergedSpecialSenses,
			hero_points_max: heroPointsMax,
			hero_points_current: heroPointsCurrent,
			second_wind_heal: secondWindHeal,
			second_wind_uses: secondWindUses,
			second_wind_used: secondWindUsed
		},
		skills: {
			slots_total: trainedSkillSlots,
			slots_used: trainedSkills.length,
			slots_remaining: trainedSkillSlots - trainedSkills.length,
			focus_slots_total: skillFocusCount,
			focus_slots_used: focusedSkills.length,
			trained_skills: trainedSkills,
			focused_skills: focusedSkills,
			list: computedSkills
		},
		technicks: {
			starting: startingTechnicks,
			character_slots_total: characterTechnickSlots,
			character_selected: characterTechnicks,
			class_bonus_slots_total: classBonusTechnickSlots,
			class_bonus_selected: classBonusTechnicks,
			bonus_pool: combinedBonusTechnicksPool,
			all: allTechnicks
		},
		talents: {
			slots_total: talentSlots,
			selected: selectedTalents,
			by_class: talentsByClass
		},
		effects: effectEval.effects,
		spellbook: {
			arcane_study_count: arcaneStudyCount,
			max_spells_known: maxSpellsKnown,
			spells: buildData.spells ?? [],
			bardic_study_count: bardicStudyCount,
			max_performances_known: maxPerformancesKnown,
			performances: buildData.performances ?? [],
			aeons: boundAeons,
			can_summon_aeons: canSummonAeons,
			summoner_level: summonerLevel
		},
		equipment: {
			starting_gold: startingGold,
			gold_spent: goldSpent,
			gold_remaining: goldRemaining,
			gold_current: goldCurrent,
			bulk_total: bulkTotal,
			bulk_limit: bulkLimit,
			items: inventoryItems,
			equipped_armour: equippedArmour,
			equipped_shield: equippedShield,
			equipped_shield_block: equippedShieldBlock,
			shield_proficient: shieldProficient,
			equipped_weapons: equippedWeapons,
			equipped_accessories: equippedAccessories,
			equipped_tomes: equippedTomes,
			equipped_other: equippedOther,
			free_hands: freeHands,
			unarmed_strike: unarmedStrike,
			effective_acp: effectiveAcp
		},
		bio,
		progression,
		play_state: {
			hp_current: hpCurrent,
			mp_current: mpCurrent,
			break_gauge: breakGauge,
			hero_points_current: heroPointsCurrent,
			second_wind_used: secondWindUsed,
			gold_current: goldCurrent,
			xp_current: progression.xp_current,
			active_effect_ids: rawActiveEffectIds,
			dual_wielding: Boolean(buildData.play_state?.dual_wielding),
			feature_uses: normalizedFeatureUses,
			pinned_features: normalizedPinnedFeatures,
			active_aeon: normalizedActiveAeon
		},
		warnings
	};
}

export function createDefaultBuildData(options?: {
	races?: RaceOption[];
	classes?: ClassOption[];
}): CharacterBuildData {
	const firstRace = options?.races?.[0] ?? null;
	const firstClass =
		options?.classes?.find((c) => c.class_tier !== 'advanced') ?? options?.classes?.[0] ?? null;
	return {
		name: '',
		level: 1,
		race_id: firstRace?.id ?? null,
		race_name: firstRace?.name ?? null,
		class_id: firstClass?.id ?? null,
		class_name: firstClass?.name ?? null,
		classes: firstClass
			? [
					{
						class_id: firstClass.id,
						class_name: firstClass.name,
						level: 1,
						starting_technick_choice: null
					}
				]
			: [],
		attribute_method: 'standard_array',
		base_attributes: {
			str: 16,
			vit: 14,
			agi: 12,
			int: 10,
			mnd: 10,
			chr: 8
		},
		rolled_pairs: [
			{ base: 10, first: 16, second: 9 },
			{ base: 8, first: 14, second: 11 },
			{ base: 6, first: 12, second: 13 }
		],
		rolled_pool: [16, 14, 13, 12, 11, 9],
		racial_attribute_choice: 'str',
		elven_heritage_defence: 'will',
		level_attribute_increases: {},
		trained_skills: [],
		focused_skills: [],
		character_technicks: [],
		class_bonus_technicks: [],
		talents: [],
		equipment: [],
		starting_gold_override: null,
		allow_uncommon_gear: false,
		spells: [],
		performances: [],
		aeons: [],
		bonus_languages: [],
		bio: {
			ethos: '',
			gender: '',
			age: '',
			height: '',
			weight: '',
			eye_colour: '',
			skin_colour: '',
			hair_colour: '',
			deity: '',
			background: '',
			notes: '',
			languages: ['Common']
		},
		misc_modifiers: {
			hp: 0,
			mp: 0,
			ref: 0,
			fort: 0,
			will: 0,
			break_threshold: 0
		},
		enabled_source_ids: null
	};
}

export function matchesClassEntry(
	entry: { class_id?: number | null; class_name?: string | null },
	cls: { id?: number | null; name?: string | null }
): boolean {
	if (entry.class_id != null && cls.id != null) {
		return entry.class_id === cls.id;
	}
	const entryName = entry.class_name?.trim().toLowerCase() ?? '';
	const clsName = cls.name?.trim().toLowerCase() ?? '';
	return Boolean(entryName && clsName && entryName === clsName);
}

const BUILDER_DATA_KEYS = [
	'classes',
	'attribute_method',
	'base_attributes',
	'racial_attribute_choice',
	'elven_heritage_defence',
	'level_attribute_increases',
	'trained_skills',
	'focused_skills',
	'character_technicks',
	'class_bonus_technicks',
	'talents',
	'spells',
	'performances',
	'misc_modifiers'
] as const;

export function hasBuilderPayload(raw: Record<string, unknown> | null | undefined): boolean {
	if (!raw) return false;
	return BUILDER_DATA_KEYS.some((key) => key in raw);
}

export function extractBuildDataFromRecord(
	record: CharacterFullRecord,
	options?: {
		races?: RaceOption[];
		classes?: ClassOption[];
	}
): CharacterBuildData {
	const defaults = createDefaultBuildData(options);
	const raw = (record.data ?? {}) as Record<string, unknown>;
	const isQuickCreate = !hasBuilderPayload(raw);

	const rawBaseAttrs = (raw.base_attributes ?? raw.attributes ?? {}) as Record<string, number>;
	const baseAttributes: Record<AttributeKey, number> = {
		str: Number(rawBaseAttrs.str ?? defaults.base_attributes.str),
		vit: Number(rawBaseAttrs.vit ?? defaults.base_attributes.vit),
		agi: Number(rawBaseAttrs.agi ?? defaults.base_attributes.agi),
		int: Number(rawBaseAttrs.int ?? defaults.base_attributes.int),
		mnd: Number(rawBaseAttrs.mnd ?? defaults.base_attributes.mnd),
		chr: Number(rawBaseAttrs.chr ?? defaults.base_attributes.chr)
	};

	const rawBio = (raw.bio ?? {}) as Partial<CharacterBioData>;
	const rawMisc = (raw.misc_modifiers ?? {}) as Partial<CharacterBuildData['misc_modifiers']>;
	const rawPlay = (raw.play_state ?? {}) as Partial<CharacterBuildData['play_state']>;
	const rawClasses = Array.isArray(raw.classes)
		? (raw.classes as CharacterClassEntry[])
				.filter((c) => c && typeof c === 'object')
				.map((c) => ({
					class_id: c.class_id != null ? Number(c.class_id) : null,
					class_name: c.class_name ? String(c.class_name).trim() : null,
					level: Math.max(1, Math.trunc(Number(c.level || 1))),
					starting_technick_choice: c.starting_technick_choice
						? String(c.starting_technick_choice).trim()
						: null,
					talent_tree: c.talent_tree ? String(c.talent_tree).trim() : null
				}))
		: [];
	const resolvedClasses: CharacterClassEntry[] =
		rawClasses.length > 0
			? rawClasses
			: record.class_id != null || record.class_name
				? [
						{
							class_id: record.class_id,
							class_name: record.class_name,
							level: record.level || 1,
							starting_technick_choice: null,
							talent_tree: null
						}
					]
				: [];

	return {
		...defaults,
		name: record.name,
		level:
			resolvedClasses.length > 0
				? Math.min(
						MAX_BUILDER_LEVEL,
						Math.max(
							MIN_CHARACTER_LEVEL,
							resolvedClasses.reduce((sum, c) => sum + c.level, 0)
						)
					)
				: record.level || 1,
		race_id: record.race_id,
		race_name: record.race_name,
		class_id: resolvedClasses[0]?.class_id ?? record.class_id,
		class_name: resolvedClasses[0]?.class_name ?? record.class_name,
		classes: resolvedClasses,
		attribute_method:
			raw.attribute_method === 'point_buy' ||
			raw.attribute_method === 'rolling' ||
			raw.attribute_method === 'manual'
				? raw.attribute_method
				: 'standard_array',
		base_attributes: baseAttributes,
		rolled_pairs: Array.isArray(raw.rolled_pairs)
			? (raw.rolled_pairs as RolledAttributePair[])
			: defaults.rolled_pairs,
		rolled_pool: Array.isArray(raw.rolled_pool)
			? (raw.rolled_pool as number[])
			: defaults.rolled_pool,
		racial_attribute_choice: normalizeAttributeKey(raw.racial_attribute_choice as string) ?? 'str',
		elven_heritage_defence:
			raw.elven_heritage_defence === 'ref' || raw.elven_heritage_defence === 'fort'
				? raw.elven_heritage_defence
				: 'will',
		level_attribute_increases:
			typeof raw.level_attribute_increases === 'object' && raw.level_attribute_increases
				? (raw.level_attribute_increases as Record<string, AttributeKey[]>)
				: {},
		trained_skills: Array.isArray(raw.trained_skills) ? (raw.trained_skills as string[]) : [],
		focused_skills: Array.isArray(raw.focused_skills) ? (raw.focused_skills as string[]) : [],
		character_technicks: Array.isArray(raw.character_technicks)
			? (raw.character_technicks as string[])
			: [],
		class_bonus_technicks: Array.isArray(raw.class_bonus_technicks)
			? (raw.class_bonus_technicks as string[])
			: [],
		talents: Array.isArray(raw.talents) ? (raw.talents as string[]) : [],
		equipment: Array.isArray(raw.equipment) ? (raw.equipment as CharacterEquipmentItem[]) : [],
		starting_gold_override:
			typeof raw.starting_gold_override === 'number' ? raw.starting_gold_override : null,
		allow_uncommon_gear: Boolean(raw.allow_uncommon_gear),
		spells: Array.isArray(raw.spells) ? (raw.spells as string[]) : [],
		performances: Array.isArray(raw.performances) ? (raw.performances as string[]) : [],
		aeons: Array.isArray(raw.aeons) ? (raw.aeons as string[]) : [],
		bonus_languages: Array.isArray(raw.bonus_languages) ? (raw.bonus_languages as string[]) : [],
		bio: {
			ethos: String(rawBio.ethos ?? raw.ethos ?? ''),
			gender: String(rawBio.gender ?? raw.gender ?? ''),
			age: String(rawBio.age ?? raw.age ?? ''),
			height: String(rawBio.height ?? raw.height ?? ''),
			weight: String(rawBio.weight ?? raw.weight ?? ''),
			eye_colour: String(rawBio.eye_colour ?? raw.eye_colour ?? ''),
			skin_colour: String(rawBio.skin_colour ?? raw.skin_colour ?? ''),
			hair_colour: String(rawBio.hair_colour ?? raw.hair_colour ?? ''),
			deity: String(rawBio.deity ?? raw.deity ?? ''),
			background: String(rawBio.background ?? raw.background ?? ''),
			notes: String(rawBio.notes ?? raw.notes ?? ''),
			languages: Array.isArray(rawBio.languages) ? (rawBio.languages as string[]) : ['Common']
		},
		misc_modifiers: {
			hp: Number(rawMisc.hp ?? 0),
			mp: Number(rawMisc.mp ?? 0),
			ref: Number(rawMisc.ref ?? 0),
			fort: Number(rawMisc.fort ?? 0),
			will: Number(rawMisc.will ?? 0),
			break_threshold: Number(rawMisc.break_threshold ?? 0)
		},
		enabled_source_ids: Array.isArray(raw.enabled_source_ids)
			? (raw.enabled_source_ids as unknown[])
					.filter((item): item is string => typeof item === 'string')
					.map((s) => s.trim())
					.filter(Boolean)
			: raw.enabled_source_ids === null
				? null
				: undefined,
		play_state: rawPlay,
		is_quick_create: isQuickCreate,
		custom_max_hp: record.max_hp,
		custom_max_mp: record.max_mp,
		custom_init_bonus: record.init_bonus
	};
}

export function hydrateEquipmentFromCatalog(
	equipment: readonly CharacterEquipmentItem[],
	catalog: readonly EquipageOption[]
): CharacterEquipmentItem[] {
	if (catalog.length === 0 || equipment.length === 0) {
		return [...equipment];
	}
	return equipment.map((item) => {
		const needsHydration =
			!item.size ||
			item.attack_bonus === undefined ||
			(item.damage === undefined && item.reflex_bonus === undefined && item.effect === undefined);
		if (!needsHydration) return item;
		const lowName = item.name.trim().toLowerCase();
		const lowCat = (item.category ?? '').trim().toLowerCase();
		const matched =
			(item.id != null ? catalog.find((e) => e.id === item.id) : undefined) ??
			catalog.find(
				(e) => e.name.toLowerCase() === lowName && e.category.toLowerCase() === lowCat
			) ??
			catalog.find((e) => e.name.toLowerCase() === lowName);
		if (!matched) return item;
		return {
			...item,
			id: item.id ?? matched.id,
			size: item.size || matched.size,
			attack_bonus: item.attack_bonus ?? matched.attack_bonus,
			damage: item.damage || matched.damage,
			damage_type: item.damage_type || matched.damage_type,
			reflex_bonus: item.reflex_bonus ?? matched.reflex_bonus,
			damage_reduction: item.damage_reduction ?? matched.damage_reduction,
			max_agility_bonus: item.max_agility_bonus ?? matched.max_agility_bonus,
			armour_check_penalty: item.armour_check_penalty ?? matched.armour_check_penalty,
			effect: item.effect ?? matched.effect,
			description: item.description || matched.description
		};
	});
}

export function serializeBuildDataToPayload(
	build: CharacterBuildData,
	sheet: ComputedCharacterSheet
) {
	const primaryClassId = sheet.classes[0]?.class_id ?? build.class_id;
	const serializedClasses: CharacterClassEntry[] = sheet.classes.map((c) => ({
		class_id: c.class_id,
		class_name: c.class_name,
		level: c.level,
		starting_technick_choice: c.is_starting ? null : c.starting_technick_choice,
		talent_tree: c.selected_talent_tree ?? null
	}));
	return {
		name: build.name.trim() || 'Unnamed Adventurer',
		level: sheet.level,
		race_id: build.race_id,
		class_id: primaryClassId,
		max_hp: sheet.stats.max_hp,
		max_mp: sheet.stats.max_mp,
		init_bonus: sheet.stats.init_die,
		data: {
			classes: serializedClasses,
			attribute_method: build.attribute_method,
			base_attributes: build.base_attributes,
			attributes: sheet.attributes,
			rolled_pairs: build.rolled_pairs,
			rolled_pool: build.rolled_pool,
			racial_attribute_choice: build.racial_attribute_choice,
			elven_heritage_defence: build.elven_heritage_defence,
			level_attribute_increases: build.level_attribute_increases,
			trained_skills: build.trained_skills,
			focused_skills: build.focused_skills,
			character_technicks: build.character_technicks,
			class_bonus_technicks: build.class_bonus_technicks,
			talents: build.talents,
			equipment: sheet.equipment.items,
			starting_gold_override: build.starting_gold_override,
			allow_uncommon_gear: build.allow_uncommon_gear,
			spells: build.spells,
			performances: build.performances,
			...(build.aeons && build.aeons.length > 0 ? { aeons: build.aeons } : {}),
			bonus_languages: build.bonus_languages,
			bio: sheet.bio,
			misc_modifiers: build.misc_modifiers,
			...(build.enabled_source_ids !== undefined
				? { enabled_source_ids: build.enabled_source_ids }
				: {}),
			play_state: sheet.play_state
		}
	};
}
