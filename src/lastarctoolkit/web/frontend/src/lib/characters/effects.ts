/**
 * Keyword-driven and rule-registered Technick & Talent effects framework.
 *
 * Mirrors `src/lastarctoolkit/shared/effects_engine.py`:
 * 1. Explicit Rule Registry: deterministic handlers for core Last Arc technicks
 *    and talents with scaling, capacity, or conditional mechanics.
 * 2. Keyword & Pattern Extractor: parses description/special text of any other
 *    selected Technick or Talent to extract passive stat modifiers and tag
 *    situational/conditional effects with stable `id`s so players can toggle
 *    them live in combat.
 */

import type { CharacterEquipmentItem, ClassOption, TechnickOption } from './types.js';

export type EffectSourceType = 'technick' | 'talent' | 'equipage';
export type EffectOrigin = 'rule_registry' | 'keyword_extractor';
export type EffectOperation = 'add' | 'step_down' | 'flag';

export type EffectTarget =
	| 'hp'
	| 'mp'
	| 'ref'
	| 'fort'
	| 'will'
	| 'all_defences'
	| 'break_threshold'
	| 'dr'
	| 'speed'
	| 'init_die_steps'
	| 'hero_points'
	| 'second_wind_uses'
	| 'second_wind_heal'
	| 'bulk_limit'
	| 'skill'
	| 'skill_slots'
	| 'skill_focus_slots'
	| 'spell_slots'
	| 'performance_slots'
	| 'bonus_languages'
	| 'armour_max_agi'
	| 'armour_ref'
	| 'armour_dr'
	| 'attack'
	| 'melee_attack'
	| 'ranged_attack'
	| 'damage'
	| 'melee_damage'
	| 'ranged_damage'
	| 'immunity'
	| 'resistance'
	| 'sense'
	| 'weapon_finesse'
	| 'unarmed_agi'
	| 'untrained_lore'
	| 'dead_shot';

export interface CharacterEffect {
	id: string;
	source_type: EffectSourceType;
	source_name: string;
	source_item_key?: string | null;
	weapon_scoped?: boolean;
	target: EffectTarget;
	operation: EffectOperation;
	value: number;
	skill_name?: string | null;
	condition?: string | null;
	active: boolean;
	toggleable: boolean;
	origin: EffectOrigin;
	keywords: string[];
	label: string;
}

export interface EffectTotals {
	hp: number;
	mp: number;
	ref: number;
	fort: number;
	will: number;
	break_threshold: number;
	dr: number;
	speed: number;
	init_die_steps: number;
	hero_points: number;
	second_wind_uses: number;
	second_wind_heal: number;
	bulk_limit: number;
	skill_slots: number;
	skill_focus_slots: number;
	spell_slots: number;
	performance_slots: number;
	bonus_languages: number;
	armour_max_agi: number;
	armour_ref: number;
	armour_dr: number;
	attack: number;
	melee_attack: number;
	ranged_attack: number;
	damage: number;
	melee_damage: number;
	ranged_damage: number;
	skill_bonuses: Record<string, number>;
	technick_skill_bonuses: Record<string, number>;
	talent_skill_bonuses: Record<string, number>;
	senses: string[];
}

export interface EffectFlags {
	weapon_finesse: boolean;
	unarmed_agi: boolean;
	untrained_lore: boolean;
	dead_shot: boolean;
	heroic: boolean;
}

export interface EffectEvaluationResult {
	effects: CharacterEffect[];
	totals: EffectTotals;
	flags: EffectFlags;
}

interface RuleContext {
	level: number;
	int_mod: number;
	unarmed_without_shield: boolean;
	highest_brawler_tier: number;
	proficient_in_equipped_armour: boolean;
	equipped_armour_category: string;
	has_slow_and_steady: boolean;
}

type RuleHandler = (ctx: RuleContext, name: string, count: number) => CharacterEffect[];

// ---------------------------------------------------------------------------
// Keyword & Pattern Definitions
// ---------------------------------------------------------------------------

const CONDITIONAL_PATTERNS: Array<[RegExp, string]> = [
	[/\bwhen\s+you\b/i, 'conditional:when'],
	[/\bwhile\b/i, 'conditional:while'],
	[/\bif\s+you\b/i, 'conditional:if'],
	[
		/\bagainst\s+(?:a|an|any|the|poison|spells?|ranged|melee|attacks?|white|black|red|blue|green|dark|holy|fire|cold|electric)\b/i,
		'conditional:against'
	],
	[/\bmade\s+to\s+cast\b/i, 'conditional:spell_school'],
	[/\bon\s+your\s+turn\b/i, 'conditional:turn'],
	[/\bonce\s+per\b/i, 'conditional:once_per'],
	[/\byou\s+may\b/i, 'conditional:optional'],
	[/\bchoose\s+to\b/i, 'conditional:choice'],
	[/\bas\s+a\s+(?:standard|move|swift|full[- ]round)\s+action\b/i, 'conditional:action'],
	[/\bas\s+a\s+reaction\b/i, 'conditional:reaction'],
	[/\bfor\s+\d+\s+round/i, 'conditional:duration'],
	[/\buntil\s+the\s+end\s+of\b/i, 'conditional:duration'],
	[/\bspend\s+\d+\s*(?:mp|hero\s+point)/i, 'conditional:cost']
];

const ALL_DEFENCES_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:all|every)(?:\s+of)?(?:\s+your)?\s+defen[cs]es?/i;
const SPECIFIC_DEFENCE_RE =
	/([+-]?\d+)\s+(?:(?:deflection|dodge|armour|armor|insight|morale|untyped|permanent)\s+)?(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(ref(?:lex)?|fort(?:itude)?|will)(?:\s+defen[cs]e)?/gi;
const HP_SCALING_RE =
	/([+-]?\d+)\s*\+\s*(?:your\s+)?(?:character\s+)?level\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:hp|hit\s+points?)/i;
const HP_INCREASE_RE =
	/increases?\s+(?:your\s+)?max(?:imum)?\s+(?:hp|hit\s+points?)\s+by\s+([+-]?\d+)/i;
const HP_FLAT_RE =
	/(?:(?:gain|grants?|add[s]?)\s+(?:a\s+)?([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:hp|hit\s+points?)|([+]\d+)\s+(?:additional\s+|extra\s+|bonus\s+|max(?:imum)?\s+)(?:hp|hit\s+points?))/i;
const MP_SCALING_RE =
	/([+-]?\d+)\s*\+\s*(?:your\s+)?(?:character\s+)?level\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:mp|mana\s+points?)/i;
const MP_INCREASE_RE =
	/increases?\s+(?:your\s+)?max(?:imum)?\s+(?:mp|mana\s+points?)\s+by\s+([+-]?\d+)/i;
const MP_FLAT_RE =
	/(?:(?:gain|grants?|add[s]?)\s+(?:a\s+)?([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?max(?:imum)?\s+(?:mp|mana\s+points?)|([+]\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?max(?:imum)?\s+(?:mp|mana\s+points?))/i;
const MP_COST_OR_TEMP_RE = /\b(?:spend|costs?|lose[sd]?|reduces?|temporar(?:y|ily))\b/i;
const SUBCLAUSE_SPLIT_RE = /(?:\s*,\s*(?:and\s+)?|\s+(?:and|but)\s+)/gi;
const BREAK_THRESHOLD_RE = /([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?break\s+threshold/i;
const DR_RE = /([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:dr|damage\s+reduction)\b/i;
const IGNORE_DR_RE = /ignores?\s+\d+\s+(?:points?\s+of\s+)?(?:dr|damage\s+reduction)/i;
const SPEED_INCREASE_VAL_RE =
	/(?:increase[sd]?\s+(?:your\s+)?(?:base\s+|movement\s+)?speed\s+by\s+|(?:base\s+|movement\s+)?speed\s+(?:is\s+)?increase[sd]?\s+by\s+)([+-]?\d+)\s*squares?/i;
const IMMUNITY_RE =
	/(?:you\s+gain\s+immunity\s+to|become\s+immune\s+to)\s+(.+?)(?=(?:\s*,\s*|\s+)and\s+(?:you\s+)?(?:gain|gains|grant|grants|receive|receives|get|gets|have|has|are|become|becomes|can|may|increase|increases|add|adds|deal|deals|take|takes|suffer|suffers|recover|recovers|reduce|reduces|ignore|ignores|step|steps|improve|improves)\b|,\s*(?:you\s+)?(?:gain|gains|grant|grants|receive|receives|get|gets|have|has|are|become|becomes|can|may|increase|increases|add|adds)\b|[.;]|$)/gi;
const RESISTANCE_RE = /you\s+gain\s+resistance\s+to\s+([^.;]+?)\s+damage/gi;
const SENSE_RE = /you\s+gain\s+(Dark\s+Vision|Lifesense|Blindsense|Truespeech|hover)\b/gi;
const SPEED_RE =
	/(?:increase[sd]?\s+(?:your\s+)?(?:base\s+|movement\s+)?speed\s+by\s+|([+-]?\d+)\s+squares?\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:base\s+|movement\s+)?speed|([+-]?\d+)\s+(?:to\s+)?(?:your\s+)?(?:base\s+|movement\s+)?speed)/i;
const INIT_STEP_RE =
	/(?:step\s+down|improve[sd]?|decrease[sd]?)\s+(?:your\s+)?initiative(?:\s+die)?(?:\s+by\s+(\d+))?/i;
const SECOND_WIND_RE =
	/(?:(\d+)\s+additional|([+-]?\d+)\s+extra|an\s+additional)\s+second\s+wind(?!\s+(?:heal(?:ing)?|recovery))/i;
const SECOND_WIND_HEAL_RE =
	/([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?(?:hp\s+)?(?:to\s+)?(?:your\s+)?second\s+wind\s+(?:heal(?:ing)?|recovery)/i;
const HERO_POINT_RE = /(?:(\d+)\s+additional|([+-]?\d+)\s+extra|an\s+additional)\s+hero\s+points?/i;
const BULK_LIMIT_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:bulk\s+limit|carrying\s+capacity)/i;
const MELEE_ATK_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?melee\s+attack(?:\s+rolls?|s)?/i;
const RANGED_ATK_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?ranged\s+attack(?:\s+rolls?|s)?/i;
const GENERAL_ATK_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?(?<!melee\s)(?<!ranged\s)(?:weapon\s+)?attack\s+rolls?/i;
const MELEE_DMG_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?melee\s+(?:weapon\s+)?damage(?:\s+rolls?)?/i;
const RANGED_DMG_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?ranged\s+(?:weapon\s+)?damage(?:\s+rolls?)?/i;
const GENERAL_DMG_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?(?<!melee\s)(?<!ranged\s)weapon\s+damage(?:\s+rolls?)?/i;
const SKILL_BONUS_RE =
	/([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+)?([A-Za-z][A-Za-z0-9\s\-()/]{1,36}?)\s+(?:skill\s+)?checks?/gi;
const SENTENCE_SPLIT_RE = /(?<=[.!?])\s+|\s*;\s*/;
const WEAPON_CATEGORY_SET = new Set([
	'axes',
	'bludgeons',
	'knives',
	'polearms',
	'swords',
	'whips',
	'bows',
	'crossbows',
	'staves'
]);

function normalizeName(name: string): string {
	return name.replace(/\*+$/, '').trim().toLowerCase();
}

function slug(value: string): string {
	return value
		.trim()
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-+|-+$/g, '');
}

function shortHash(value: string): string {
	let h = 0x811c9dc5;
	for (const ch of value) {
		const cp = ch.codePointAt(0) ?? 0;
		h ^= cp;
		h = Math.imul(h, 0x01000193) >>> 0;
	}
	return h.toString(16).padStart(8, '0');
}

export function getEquipageSourceKey(item: {
	id?: number | string | null;
	name: string;
	category?: string | null;
}): string {
	if (item.id != null && String(item.id).trim() !== '') {
		return `id-${item.id}`;
	}
	const name = item.name.trim();
	const cat = (item.category ?? '').trim();
	return `${slug(name)}-${shortHash(`${cat.toLowerCase()}|${name.toLowerCase()}`)}`;
}

export function getEquipageItemKey(item: {
	id?: number | string | null;
	name: string;
	category?: string | null;
}): string {
	if (item.id != null && String(item.id).trim() !== '') {
		return `id:${item.id}`;
	}
	return `${(item.category ?? '').trim().toLowerCase()}:${item.name.trim().toLowerCase()}`;
}

function signed(val: number): string {
	return val >= 0 ? `+${val}` : String(val);
}

function grantHasCostOrTemp(text: string, start: number, end: number): boolean {
	let clauseStart = 0;
	for (const sep of text.matchAll(SUBCLAUSE_SPLIT_RE)) {
		const sepStart = sep.index ?? 0;
		if (sepStart >= start) {
			const subclause = text.slice(clauseStart, Math.max(sepStart, end));
			return MP_COST_OR_TEMP_RE.test(subclause);
		}
		clauseStart = sepStart + sep[0].length;
	}
	return MP_COST_OR_TEMP_RE.test(text.slice(clauseStart));
}

function splitImmunityList(raw: string): string[] {
	const cleaned = raw.trim().replace(/\.$/, '');
	if (!cleaned) return [];
	if (/\bexcept\s+for\b/i.test(cleaned)) {
		return [cleaned];
	}
	return cleaned
		.split(/\s*,\s*(?:and\s+)?|\s+and\s+/i)
		.map((p) => p.trim())
		.filter(Boolean);
}

function makeEffect(
	params: Omit<CharacterEffect, 'id'> & { sourceKey?: string | null }
): CharacterEffect {
	const { sourceKey, ...rest } = params;
	const idSource = sourceKey || slug(rest.source_name);
	const skillPart = rest.skill_name ? `:${slug(rest.skill_name)}` : '';
	return {
		id: `${rest.source_type}:${idSource}:${rest.target}${skillPart}`,
		...rest
	};
}

// ---------------------------------------------------------------------------
// Layer 1: Explicit Rule Registry
// ---------------------------------------------------------------------------

function brawlerRule(tier: number): RuleHandler {
	return (ctx, name) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'ref',
			operation: 'add',
			value: tier,
			active: ctx.unarmed_without_shield && ctx.highest_brawler_tier === tier,
			toggleable: false,
			condition: 'when unarmed without a shield',
			origin: 'rule_registry',
			keywords: ['defence:ref', 'unarmed', 'conditional'],
			label: `+${tier} Ref (unarmed, no shield)`
		})
	];
}

export const TECHNICK_RULE_REGISTRY: Record<string, RuleHandler> = {
	'hp up': (ctx, name, count) => {
		const bonus = count * (5 + ctx.level);
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'hp',
				operation: 'add',
				value: bonus,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['hp', 'scaling_level'],
				label: `+${bonus} Max HP`
			})
		];
	},
	'mp up': (ctx, name, count) => {
		const bonus = count * (5 + ctx.level);
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'mp',
				operation: 'add',
				value: bonus,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['mp', 'scaling_level'],
				label: `+${bonus} Max MP`
			})
		];
	},
	'defence up': (_ctx, name, count) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'all_defences',
			operation: 'add',
			value: count,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['defence:all', 'defence:ref', 'defence:fort', 'defence:will'],
			label: `+${count} All Defences`
		})
	],
	'threshold up': (_ctx, name, count) => {
		const bonus = count * 5;
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'break_threshold',
				operation: 'add',
				value: bonus,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['break_threshold'],
				label: `+${bonus} Break Threshold`
			})
		];
	},
	'improved initiative': (_ctx, name, count) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'init_die_steps',
			operation: 'step_down',
			value: count,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['initiative'],
			label: `Init Die -${count} step${count !== 1 ? 's' : ''}`
		})
	],
	heroic: (_ctx, name) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'hero_points',
			operation: 'add',
			value: 1,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['hero_points'],
			label: '+1 Daily Hero Point'
		})
	],
	'extra second wind': (_ctx, name, count) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'second_wind_uses',
			operation: 'add',
			value: count,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['second_wind'],
			label: `+${count} Second Wind use${count !== 1 ? 's' : ''}`
		})
	],
	'skill training': (_ctx, name, count) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'skill_slots',
			operation: 'add',
			value: count,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['skill_slots'],
			label: `+${count} Trained Skill slot${count !== 1 ? 's' : ''}`
		})
	],
	'skill focus': (_ctx, name, count) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'skill_focus_slots',
			operation: 'add',
			value: count,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['skill_focus'],
			label: `+${count} Skill Focus (+5)`
		})
	],
	'arcane study': (ctx, name, count) => {
		const slots = count * Math.max(1, 1 + ctx.int_mod);
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'spell_slots',
				operation: 'add',
				value: slots,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['spellbook', 'arcane_study'],
				label: `+${slots} Known Spell${slots !== 1 ? 's' : ''}`
			})
		];
	},
	'bardic study': (ctx, name, count) => {
		const slots = count * Math.max(1, 1 + ctx.int_mod);
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'performance_slots',
				operation: 'add',
				value: slots,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['performances', 'bardic_study'],
				label: `+${slots} Performance${slots !== 1 ? 's' : ''}`
			})
		];
	},
	linguist: (ctx, name, count) => {
		const slots = count * Math.max(1, 1 + ctx.int_mod);
		return [
			makeEffect({
				source_type: 'technick',
				source_name: name,
				target: 'bonus_languages',
				operation: 'add',
				value: slots,
				active: true,
				toggleable: false,
				origin: 'rule_registry',
				keywords: ['languages', 'linguist'],
				label: `+${slots} Bonus Language${slots !== 1 ? 's' : ''}`
			})
		];
	},
	'weapon finesse': (_ctx, name) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'weapon_finesse',
			operation: 'flag',
			value: 1,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['weapon_finesse', 'light_weapon', 'agi_damage'],
			label: 'Use Agi for Light weapon damage'
		})
	],
	'agile manoeuvres': (_ctx, name) => [
		makeEffect({
			source_type: 'technick',
			source_name: name,
			target: 'unarmed_agi',
			operation: 'flag',
			value: 1,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['unarmed', 'agi_substitution'],
			label: 'Use Agi for Unarmed checks'
		})
	],
	'brawler i': brawlerRule(1),
	'brawler ii': brawlerRule(2),
	'brawler iii': brawlerRule(3)
};

export const TALENT_RULE_REGISTRY: Record<string, RuleHandler> = {
	'armour training': (ctx, name) => {
		const cat = ctx.equipped_armour_category.toLowerCase();
		const applies =
			ctx.proficient_in_equipped_armour &&
			(cat.includes('light') || (cat.includes('heavy') && ctx.has_slow_and_steady));
		return [
			makeEffect({
				source_type: 'talent',
				source_name: name,
				target: 'armour_max_agi',
				operation: 'add',
				value: 1,
				active: applies,
				toggleable: false,
				condition: 'when wearing proficient light armour',
				origin: 'rule_registry',
				keywords: ['armour', 'max_agi', 'conditional'],
				label: '+1 Armour Max Agi bonus'
			})
		];
	},
	'advanced armour training': (ctx, name) => {
		const cat = ctx.equipped_armour_category.toLowerCase();
		const applies =
			ctx.proficient_in_equipped_armour && (cat.includes('light') || cat.includes('heavy'));
		return [
			makeEffect({
				source_type: 'talent',
				source_name: name,
				target: 'armour_ref',
				operation: 'add',
				value: 1,
				active: applies,
				toggleable: false,
				condition: 'when wearing proficient light or heavy armour',
				origin: 'rule_registry',
				keywords: ['armour', 'defence:ref', 'conditional'],
				label: '+1 Ref (proficient armour)'
			}),
			makeEffect({
				source_type: 'talent',
				source_name: name,
				target: 'armour_dr',
				operation: 'add',
				value: 2,
				active: applies,
				toggleable: false,
				condition: 'when wearing proficient light or heavy armour',
				origin: 'rule_registry',
				keywords: ['armour', 'dr', 'conditional'],
				label: '+2 DR (proficient armour)'
			})
		];
	},
	educated: (_ctx, name) => [
		makeEffect({
			source_type: 'talent',
			source_name: name,
			target: 'untrained_lore',
			operation: 'flag',
			value: 1,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['skill:Lore', 'untrained_access'],
			label: 'Untrained Lore (+5 trained, +2 untrained)'
		})
	],
	'dead shot': (_ctx, name) => [
		makeEffect({
			source_type: 'talent',
			source_name: name,
			target: 'dead_shot',
			operation: 'flag',
			value: 1,
			active: true,
			toggleable: false,
			origin: 'rule_registry',
			keywords: ['ranged', 'weapon_damage'],
			label: 'Use higher Agi/Str (min +1) for Ranged damage'
		})
	]
};

// ---------------------------------------------------------------------------
// Layer 2: Keyword & Pattern Extractor
// ---------------------------------------------------------------------------

export function extractEffectsFromDescription(params: {
	sourceType: EffectSourceType;
	sourceName: string;
	description?: string;
	special?: string;
	level?: number;
	count?: number;
	knownSkillNames?: string[];
	sourceKey?: string | null;
	sourceItemKey?: string | null;
	isWeaponSource?: boolean;
}): CharacterEffect[] {
	const fullText = `${params.description ?? ''} ${params.special ?? ''}`.trim();
	if (!fullText) return [];

	const level = params.level ?? 1;
	const mult = Math.max(1, params.count ?? 1);
	const clauses = fullText
		.split(SENTENCE_SPLIT_RE)
		.map((c) => c.trim())
		.filter(Boolean);
	const effects: CharacterEffect[] = [];
	const seenIds = new Set<string>();
	const seenSignatures = new Set<string>();
	const skillLookup = new Map<string, string>();
	for (const s of params.knownSkillNames ?? []) {
		skillLookup.set(s.toLowerCase(), s);
	}
	const titleCase = (s: string) => s.replace(/\b[a-z]/g, (ch) => ch.toUpperCase());

	const addEffect = (eff: CharacterEffect) => {
		const baseId = eff.id;
		const kwKey = [...(eff.keywords ?? [])].sort().join(',');
		const grantRepr = `${eff.operation}|${eff.value}|${eff.toggleable ? 1 : 0}|${eff.condition ?? ''}|${eff.weapon_scoped ? 1 : 0}|${kwKey}`;
		const sig = `${baseId}||${grantRepr}`;
		if (seenSignatures.has(sig)) {
			return;
		}
		seenSignatures.add(sig);
		let effId = baseId;
		let nextEff = eff;
		if (seenIds.has(effId)) {
			effId = `${baseId}:${shortHash(grantRepr)}`;
			nextEff = { ...eff, id: effId };
		}
		seenIds.add(effId);
		effects.push(nextEff);
	};

	for (const text of clauses) {
		const conditionalTags = CONDITIONAL_PATTERNS.filter(([re]) => re.test(text)).map(
			([, tag]) => tag
		);
		const isConditional = conditionalTags.length > 0;
		const active = !isConditional;
		const toggleable = isConditional;
		const condition = isConditional ? 'situational / conditional effect' : null;
		const kw = (...base: string[]) => (isConditional ? [...base, ...conditionalTags] : base);

		// 1. Defences
		const allDefMatch = text.match(ALL_DEFENCES_RE);
		if (allDefMatch) {
			const val = Number.parseInt(allDefMatch[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'all_defences',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('defence:all', 'defence:ref', 'defence:fort', 'defence:will'),
					label: `${signed(val)} All Defences`
				})
			);
		} else {
			const seenDefs = new Set<string>();
			for (const m of text.matchAll(SPECIFIC_DEFENCE_RE)) {
				const val = Number.parseInt(m[1], 10) * mult;
				const rawDef = m[2].toLowerCase();
				const target: EffectTarget = rawDef.startsWith('ref')
					? 'ref'
					: rawDef.startsWith('fort')
						? 'fort'
						: 'will';
				const short = target === 'ref' ? 'Ref' : target === 'fort' ? 'Fort' : 'Will';
				if (seenDefs.has(target)) continue;
				seenDefs.add(target);
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target,
						operation: 'add',
						value: val,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw(`defence:${target}`),
						label: `${signed(val)} ${short}`
					})
				);
			}
		}

		// 2. HP
		const hpScale = text.match(HP_SCALING_RE);
		const hpInc = !hpScale ? text.match(HP_INCREASE_RE) : null;
		if (hpScale) {
			const val = (Number.parseInt(hpScale[1], 10) + level) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'hp',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('hp', 'scaling_level'),
					label: `${signed(val)} Max HP`
				})
			);
		} else if (hpInc) {
			const val = Number.parseInt(hpInc[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'hp',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('hp'),
					label: `${signed(val)} Max HP`
				})
			);
		} else if (!MP_COST_OR_TEMP_RE.test(text)) {
			const hpFlat = text.match(HP_FLAT_RE);
			const rawHp = hpFlat?.[1] ?? hpFlat?.[2];
			if (rawHp != null) {
				const val = Number.parseInt(rawHp, 10) * mult;
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target: 'hp',
						operation: 'add',
						value: val,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw('hp'),
						label: `${signed(val)} Max HP`
					})
				);
			}
		}

		// 3. MP (never treat flat MP costs or temporary MP as Max MP bonuses)
		const mpScale = text.match(MP_SCALING_RE);
		const mpInc = !mpScale ? text.match(MP_INCREASE_RE) : null;
		if (mpScale) {
			const val = (Number.parseInt(mpScale[1], 10) + level) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'mp',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('mp', 'scaling_level'),
					label: `${signed(val)} Max MP`
				})
			);
		} else if (mpInc) {
			const val = Number.parseInt(mpInc[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'mp',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('mp'),
					label: `${signed(val)} Max MP`
				})
			);
		} else {
			const mpFlat = MP_FLAT_RE.exec(text);
			const rawMp = mpFlat?.[1] ?? mpFlat?.[2];
			if (
				mpFlat &&
				rawMp != null &&
				!grantHasCostOrTemp(text, mpFlat.index, mpFlat.index + mpFlat[0].length)
			) {
				const val = Number.parseInt(rawMp, 10) * mult;
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target: 'mp',
						operation: 'add',
						value: val,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw('mp'),
						label: `${signed(val)} Max MP`
					})
				);
			}
		}

		// 4. Break Threshold
		const btMatch = text.match(BREAK_THRESHOLD_RE);
		if (btMatch) {
			const val = Number.parseInt(btMatch[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'break_threshold',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('break_threshold'),
					label: `${signed(val)} Break Threshold`
				})
			);
		}

		// 5. Damage Reduction (DR)
		const drMatch = text.match(DR_RE);
		if (drMatch && !IGNORE_DR_RE.test(text)) {
			const val = Number.parseInt(drMatch[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'dr',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('dr'),
					label: `${signed(val)} DR`
				})
			);
		}

		// 6. Speed
		const spdInc = text.match(SPEED_INCREASE_VAL_RE);
		let spdVal: number | null = null;
		if (spdInc) {
			spdVal = Number.parseInt(spdInc[1], 10) * mult;
		} else {
			const spdM = text.match(SPEED_RE);
			const rawV = spdM?.[1] ?? spdM?.[2];
			if (rawV != null) {
				spdVal = Number.parseInt(rawV, 10) * mult;
			}
		}
		if (spdVal != null && spdVal !== 0) {
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'speed',
					operation: 'add',
					value: spdVal,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('speed'),
					label: `${signed(spdVal)} sq Speed`
				})
			);
		}

		// 7. Initiative die
		const initM = text.match(INIT_STEP_RE);
		if (initM) {
			const steps = Number.parseInt(initM[1] ?? '1', 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'init_die_steps',
					operation: 'step_down',
					value: steps,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('initiative'),
					label: `Init Die -${steps} step${steps !== 1 ? 's' : ''}`
				})
			);
		}

		// 8. Second Wind, Hero Points, Bulk Limit
		const swM = text.match(SECOND_WIND_RE);
		if (swM) {
			const val = Number.parseInt(swM[1] ?? swM[2] ?? '1', 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'second_wind_uses',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('second_wind'),
					label: `${signed(val)} Second Wind`
				})
			);
		}

		const swHealM = text.match(SECOND_WIND_HEAL_RE);
		if (swHealM) {
			const val = Number.parseInt(swHealM[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'second_wind_heal',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('second_wind', 'healing'),
					label: `${signed(val)} Second Wind Heal`
				})
			);
		}

		const hptM = text.match(HERO_POINT_RE);
		if (hptM) {
			const val = Number.parseInt(hptM[1] ?? hptM[2] ?? '1', 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'hero_points',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('hero_points'),
					label: `${signed(val)} Hero Point${Math.abs(val) !== 1 ? 's' : ''}`
				})
			);
		}

		const bulkM = text.match(BULK_LIMIT_RE);
		if (bulkM) {
			const val = Number.parseInt(bulkM[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'bulk_limit',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('bulk_limit'),
					label: `${signed(val)} Bulk Limit`
				})
			);
		}

		// 9. Combat Attack & Damage Rolls (general and specific evaluated independently & combine)
		const mAtk = text.match(MELEE_ATK_RE);
		if (mAtk) {
			const val = Number.parseInt(mAtk[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'melee_attack',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('attack', 'melee'),
					label: `${signed(val)} Melee Atk`
				})
			);
		}
		const rAtk = text.match(RANGED_ATK_RE);
		if (rAtk) {
			const val = Number.parseInt(rAtk[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'ranged_attack',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('attack', 'ranged'),
					label: `${signed(val)} Ranged Atk`
				})
			);
		}
		const gAtk = text.match(GENERAL_ATK_RE);
		if (gAtk) {
			const val = Number.parseInt(gAtk[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'attack',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('attack'),
					label: `${signed(val)} Attack`
				})
			);
		}

		const mDmg = text.match(MELEE_DMG_RE);
		if (mDmg) {
			const val = Number.parseInt(mDmg[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'melee_damage',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('damage', 'melee'),
					label: `${signed(val)} Melee Dmg`
				})
			);
		}
		const rDmg = text.match(RANGED_DMG_RE);
		if (rDmg) {
			const val = Number.parseInt(rDmg[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'ranged_damage',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('damage', 'ranged'),
					label: `${signed(val)} Ranged Dmg`
				})
			);
		}
		const gDmg = text.match(GENERAL_DMG_RE);
		if (gDmg) {
			const val = Number.parseInt(gDmg[1], 10) * mult;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					weapon_scoped: Boolean(params.isWeaponSource),
					target: 'damage',
					operation: 'add',
					value: val,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('damage'),
					label: `${signed(val)} Weapon Dmg`
				})
			);
		}

		// 10. Skill check bonuses
		for (const sm of text.matchAll(SKILL_BONUS_RE)) {
			const val = Number.parseInt(sm[1], 10) * mult;
			const rawSkill = sm[2].trim();
			const rawLow = rawSkill.toLowerCase();
			let matchedSkill: string | null = skillLookup.get(rawLow) ?? null;
			if (!matchedSkill) {
				const spaceIdx = rawLow.indexOf(' ');
				if (spaceIdx > 0) {
					const prefix = rawLow.slice(0, spaceIdx);
					const rest = rawLow.slice(spaceIdx + 1).trim();
					if (prefix === 'lore' || prefix === 'perform') {
						matchedSkill = skillLookup.get(`${prefix} (${rest})`) ?? null;
					}
				}
			}
			if (!matchedSkill && (rawLow === 'lore' || rawLow === 'perform')) {
				for (const kLow of skillLookup.keys()) {
					if (kLow.startsWith(rawLow)) {
						matchedSkill = rawLow === 'lore' ? 'Lore' : 'Perform';
						break;
					}
				}
			}
			if (matchedSkill) {
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target: 'skill',
						operation: 'add',
						value: val,
						skill_name: matchedSkill,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw(`skill:${matchedSkill}`),
						label: `${signed(val)} ${matchedSkill}`
					})
				);
			}
		}

		// 11. Immunities (full comma/and list), Resistances & Special Senses
		for (const imm of text.matchAll(IMMUNITY_RE)) {
			for (const immVal of splitImmunityList(imm[1])) {
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target: 'immunity',
						operation: 'flag',
						value: 1,
						skill_name: immVal,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw('immunity', `immunity:${slug(immVal)}`),
						label: `Immune: ${titleCase(immVal)}`
					})
				);
			}
		}

		for (const res of text.matchAll(RESISTANCE_RE)) {
			const resVal = res[1].trim().replace(/\.$/, '');
			if (resVal) {
				addEffect(
					makeEffect({
						source_type: params.sourceType,
						source_name: params.sourceName,
						sourceKey: params.sourceKey,
						source_item_key: params.sourceItemKey,
						target: 'resistance',
						operation: 'flag',
						value: 1,
						skill_name: resVal,
						active,
						toggleable,
						condition,
						origin: 'keyword_extractor',
						keywords: kw('resistance', `resistance:${slug(resVal)}`),
						label: `Resist: ${titleCase(resVal)}`
					})
				);
			}
		}

		for (const sn of text.matchAll(SENSE_RE)) {
			const rawSense = sn[1].trim();
			const senseLabel = rawSense === rawSense.toLowerCase() ? titleCase(rawSense) : rawSense;
			addEffect(
				makeEffect({
					source_type: params.sourceType,
					source_name: params.sourceName,
					sourceKey: params.sourceKey,
					source_item_key: params.sourceItemKey,
					target: 'sense',
					operation: 'flag',
					value: 1,
					skill_name: senseLabel,
					active,
					toggleable,
					condition,
					origin: 'keyword_extractor',
					keywords: kw('sense', `sense:${slug(senseLabel)}`),
					label: senseLabel
				})
			);
		}
	}

	return effects;
}

export function previewEntryEffects(params: {
	sourceType: EffectSourceType;
	name: string;
	description?: string;
	special?: string;
	level?: number;
	intMod?: number;
	knownSkillNames?: string[];
}): CharacterEffect[] {
	const key = normalizeName(params.name);
	const display = params.name.replace(/\*+$/, '').trim();
	const ctx: RuleContext = {
		level: params.level ?? 1,
		int_mod: params.intMod ?? 0,
		unarmed_without_shield: true,
		highest_brawler_tier: key === 'brawler iii' ? 3 : key === 'brawler ii' ? 2 : 1,
		proficient_in_equipped_armour: true,
		equipped_armour_category: 'light armour',
		has_slow_and_steady: false
	};

	if (params.sourceType === 'technick' && Object.hasOwn(TECHNICK_RULE_REGISTRY, key)) {
		return TECHNICK_RULE_REGISTRY[key](ctx, display, 1);
	}
	if (params.sourceType === 'talent' && Object.hasOwn(TALENT_RULE_REGISTRY, key)) {
		return TALENT_RULE_REGISTRY[key](ctx, display, 1);
	}
	return extractEffectsFromDescription({
		sourceType: params.sourceType,
		sourceName: display,
		description: params.description,
		special: params.special,
		level: params.level ?? 1,
		count: 1,
		knownSkillNames: params.knownSkillNames
	});
}

// ---------------------------------------------------------------------------
// Aggregator
// ---------------------------------------------------------------------------

export function evaluateTechnickAndTalentEffects(params: {
	level: number;
	allTechnicks: string[];
	selectedTalents: string[];
	technicksCatalog?: TechnickOption[];
	talentTrees?: ClassOption['talent_trees'];
	equippedItems?: CharacterEquipmentItem[];
	knownSkillNames?: string[];
	intMod?: number;
	activeEffectIds?: string[];
	unarmedWithoutShield?: boolean;
	proficientInEquippedArmour?: boolean;
	equippedArmourCategory?: string;
	hasSlowAndSteady?: boolean;
}): EffectEvaluationResult {
	const activeIdSet = new Set(
		(params.activeEffectIds ?? []).map((id) => id.trim()).filter(Boolean)
	);

	const techCounts: Record<string, number> = {};
	const techDisplayNames: Record<string, string> = {};
	for (const raw of params.allTechnicks) {
		const clean = raw.replace(/\*+$/, '').trim();
		if (!clean) continue;
		const key = clean.toLowerCase();
		techCounts[key] = (techCounts[key] ?? 0) + 1;
		if (!techDisplayNames[key]) techDisplayNames[key] = clean;
	}

	let highestBrawler = 0;
	if ((techCounts['brawler iii'] ?? 0) > 0) highestBrawler = 3;
	else if ((techCounts['brawler ii'] ?? 0) > 0) highestBrawler = 2;
	else if ((techCounts['brawler i'] ?? 0) > 0) highestBrawler = 1;

	const ctx: RuleContext = {
		level: params.level,
		int_mod: params.intMod ?? 0,
		unarmed_without_shield: Boolean(params.unarmedWithoutShield),
		highest_brawler_tier: highestBrawler,
		proficient_in_equipped_armour: Boolean(params.proficientInEquippedArmour),
		equipped_armour_category: params.equippedArmourCategory ?? '',
		has_slow_and_steady: Boolean(params.hasSlowAndSteady)
	};

	const techCatalogMap = new Map<string, TechnickOption>();
	for (const entry of params.technicksCatalog ?? []) {
		techCatalogMap.set(normalizeName(entry.name), entry);
	}

	const talentCatalogMap = new Map<string, { name: string; description?: string }>();
	for (const tree of params.talentTrees ?? []) {
		for (const t of tree.talents ?? []) {
			talentCatalogMap.set(normalizeName(t.name), t);
		}
	}

	const effects: CharacterEffect[] = [];

	// Technicks
	for (const [key, count] of Object.entries(techCounts)) {
		const display = techDisplayNames[key];
		if (Object.hasOwn(TECHNICK_RULE_REGISTRY, key)) {
			effects.push(...TECHNICK_RULE_REGISTRY[key](ctx, display, count));
		} else {
			const entry = techCatalogMap.get(key);
			if (entry) {
				effects.push(
					...extractEffectsFromDescription({
						sourceType: 'technick',
						sourceName: display,
						description: entry.description,
						special: entry.special,
						level: params.level,
						count,
						knownSkillNames: params.knownSkillNames
					})
				);
			}
		}
	}

	// Talents
	const seenTalents = new Set<string>();
	for (const rawT of params.selectedTalents) {
		const clean = rawT.trim();
		if (!clean) continue;
		const key = clean.toLowerCase();
		if (seenTalents.has(key)) continue;
		seenTalents.add(key);

		if (Object.hasOwn(TALENT_RULE_REGISTRY, key)) {
			effects.push(...TALENT_RULE_REGISTRY[key](ctx, clean, 1));
		} else {
			const entry = talentCatalogMap.get(key);
			if (entry) {
				effects.push(
					...extractEffectsFromDescription({
						sourceType: 'talent',
						sourceName: clean,
						description: entry.description,
						level: params.level,
						count: 1,
						knownSkillNames: params.knownSkillNames
					})
				);
			}
		}
	}

	// Equipped Equipage (Layer 2 keyword extraction on description + effect)
	const seenEquipage = new Set<string>();
	for (const eqItem of params.equippedItems ?? []) {
		if (!eqItem.equipped) continue;
		const eqName = eqItem.name.trim();
		if (!eqName) continue;
		const eqSourceKey = getEquipageSourceKey(eqItem);
		if (seenEquipage.has(eqSourceKey)) continue;
		seenEquipage.add(eqSourceKey);
		const eqCat = (eqItem.category ?? '').trim().toLowerCase();
		effects.push(
			...extractEffectsFromDescription({
				sourceType: 'equipage',
				sourceName: eqName,
				description: eqItem.description,
				special: eqItem.effect,
				level: params.level,
				count: 1,
				knownSkillNames: params.knownSkillNames,
				sourceKey: eqSourceKey,
				sourceItemKey: getEquipageItemKey(eqItem),
				isWeaponSource: WEAPON_CATEGORY_SET.has(eqCat)
			})
		);
	}

	// Apply live player toggles for situational / conditional effects
	for (const eff of effects) {
		if (eff.toggleable && activeIdSet.has(eff.id)) {
			eff.active = true;
		}
	}

	const totals: EffectTotals = {
		hp: 0,
		mp: 0,
		ref: 0,
		fort: 0,
		will: 0,
		break_threshold: 0,
		dr: 0,
		speed: 0,
		init_die_steps: 0,
		hero_points: 0,
		second_wind_uses: 0,
		second_wind_heal: 0,
		bulk_limit: 0,
		skill_slots: 0,
		skill_focus_slots: 0,
		spell_slots: 0,
		performance_slots: 0,
		bonus_languages: 0,
		armour_max_agi: 0,
		armour_ref: 0,
		armour_dr: 0,
		attack: 0,
		melee_attack: 0,
		ranged_attack: 0,
		damage: 0,
		melee_damage: 0,
		ranged_damage: 0,
		skill_bonuses: {},
		technick_skill_bonuses: {},
		talent_skill_bonuses: {},
		senses: []
	};

	const flags: EffectFlags = {
		weapon_finesse: false,
		unarmed_agi: false,
		untrained_lore: false,
		dead_shot: false,
		heroic: false
	};

	for (const eff of effects) {
		if (!eff.active) continue;
		const val = eff.value || 0;
		switch (eff.target) {
			case 'all_defences':
				totals.ref += val;
				totals.fort += val;
				totals.will += val;
				break;
			case 'sense':
				if (eff.skill_name && !totals.senses.includes(eff.skill_name)) {
					totals.senses.push(eff.skill_name);
				}
				break;
			case 'hp':
				totals.hp += val;
				break;
			case 'mp':
				totals.mp += val;
				break;
			case 'ref':
				totals.ref += val;
				break;
			case 'fort':
				totals.fort += val;
				break;
			case 'will':
				totals.will += val;
				break;
			case 'break_threshold':
				totals.break_threshold += val;
				break;
			case 'dr':
				totals.dr += val;
				break;
			case 'speed':
				totals.speed += val;
				break;
			case 'init_die_steps':
				totals.init_die_steps += val;
				break;
			case 'hero_points':
				totals.hero_points += val;
				if (val > 0) flags.heroic = true;
				break;
			case 'second_wind_uses':
				totals.second_wind_uses += val;
				break;
			case 'second_wind_heal':
				totals.second_wind_heal += val;
				break;
			case 'bulk_limit':
				totals.bulk_limit += val;
				break;
			case 'skill_slots':
				totals.skill_slots += val;
				break;
			case 'skill_focus_slots':
				totals.skill_focus_slots += val;
				break;
			case 'spell_slots':
				totals.spell_slots += val;
				break;
			case 'performance_slots':
				totals.performance_slots += val;
				break;
			case 'bonus_languages':
				totals.bonus_languages += val;
				break;
			case 'armour_max_agi':
				totals.armour_max_agi += val;
				break;
			case 'armour_ref':
				totals.armour_ref += val;
				break;
			case 'armour_dr':
				totals.armour_dr += val;
				break;
			case 'attack':
				totals.attack += val;
				break;
			case 'melee_attack':
				totals.melee_attack += val;
				break;
			case 'ranged_attack':
				totals.ranged_attack += val;
				break;
			case 'damage':
				totals.damage += val;
				break;
			case 'melee_damage':
				totals.melee_damage += val;
				break;
			case 'ranged_damage':
				totals.ranged_damage += val;
				break;
			case 'skill':
				if (eff.skill_name) {
					const sKey = eff.skill_name.toLowerCase();
					totals.skill_bonuses[sKey] = (totals.skill_bonuses[sKey] ?? 0) + val;
					if (eff.source_type === 'talent') {
						totals.talent_skill_bonuses[sKey] = (totals.talent_skill_bonuses[sKey] ?? 0) + val;
					} else {
						totals.technick_skill_bonuses[sKey] = (totals.technick_skill_bonuses[sKey] ?? 0) + val;
					}
				}
				break;
			case 'weapon_finesse':
				flags.weapon_finesse = true;
				break;
			case 'unarmed_agi':
				flags.unarmed_agi = true;
				break;
			case 'untrained_lore':
				flags.untrained_lore = true;
				break;
			case 'dead_shot':
				flags.dead_shot = true;
				break;
		}
	}

	return { effects, totals, flags };
}
