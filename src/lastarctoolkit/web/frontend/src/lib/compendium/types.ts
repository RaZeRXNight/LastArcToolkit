import {
	Award01Icon,
	Compass01Icon,
	CrownIcon,
	MagicWand01Icon,
	MusicNote01Icon,
	Shield01Icon,
	SkullIcon,
	SparklesIcon,
	Sword01Icon,
	UserGroupIcon
} from '@hugeicons/core-free-icons';
import type { IconSvgElement } from '@hugeicons/svelte';

export type ElementType =
	| 'monsters'
	| 'classes'
	| 'races'
	| 'equipage'
	| 'magick'
	| 'high_arcana'
	| 'performances'
	| 'skills'
	| 'technicks';

export interface MonsterHeader {
	cr?: string;
	xp?: string;
	hp?: string;
	mp?: string;
	init?: string;
	speed?: string;
	senses?: string;
	alignment?: string;
	size?: string;
	type?: string;
	level?: string;
	behavior?: string;
	languages?: string;
	description?: string;
}

export interface MonsterDefence {
	ref?: string;
	fort?: string;
	will?: string;
	dr?: string;
	immunity?: string[];
	weakness?: string[];
	[key: string]: unknown;
}

export interface MonsterOffence {
	attacks?: string[];
	space?: string;
	reach?: string;
	spells?: string[];
	performances?: string[];
	[key: string]: unknown;
}

export interface MonsterStatistics {
	attributes?: Record<string, string | number>;
	class_features?: string[];
	talents?: string[];
	technicks?: string[];
	skills?: Record<string, string>;
}

export interface NamedDescription {
	name: string;
	description: string;
}

export interface MonsterEntry {
	name: string;
	header?: MonsterHeader;
	defence?: MonsterDefence;
	offence?: MonsterOffence;
	statistics?: MonsterStatistics;
	abilities?: NamedDescription[];
}

export interface ClassLevelPerk {
	level: number;
	features: string[];
}

export interface ClassTalent {
	name: string;
	description: string;
	prerequisites?: string[];
}

export interface ClassTalentTree {
	name: string;
	description?: string;
	talents: ClassTalent[];
}

export interface ClassEntry {
	name: string;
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
}

export interface RaceEntry {
	name: string;
	metadata?: Record<string, string>;
	traits?: NamedDescription[];
	technicks?: string[];
}

export interface EquipageEntry {
	name: string;
	category: string;
	cost?: string;
	availability?: string;
	description?: string;
	crafting?: string | null;
	cursed_item?: string | null;
	bulk?: string | null;
	magicks?: string[];
	[key: string]: unknown;
}

export interface DCEffect {
	dc: number;
	description: string;
}

export interface MagickEntry {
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

export type HighArcanaEntry = NamedDescription;

export interface PerformanceEntry {
	name: string;
	description?: string;
	check?: string;
	dc_effects?: DCEffect[];
	special?: string;
}

export interface SkillAction {
	name: string;
	trained_only?: boolean;
	description?: string;
}

export interface SkillEntry {
	name: string;
	attribute?: string;
	trained_only?: boolean;
	armour_check_penalty?: boolean;
	classes?: string[];
	description?: string;
	actions?: SkillAction[];
	additional?: string;
	time?: string;
	retry?: string;
}

export interface TechnickEntry {
	name: string;
	description?: string;
	prerequisites?: string[];
	special?: string;
}

export type CompendiumEntry =
	| MonsterEntry
	| ClassEntry
	| RaceEntry
	| EquipageEntry
	| MagickEntry
	| HighArcanaEntry
	| PerformanceEntry
	| SkillEntry
	| TechnickEntry;

export interface QueryResponse<T = CompendiumEntry> {
	type: ElementType;
	count: number;
	results: T[];
}

export interface QuerySchemaResponse {
	elements: Record<
		ElementType,
		{
			allowed_filters: string[];
			sort_fields: string[];
		}
	>;
}

export interface FilterOption {
	value: string;
	label: string;
}

export interface FilterFieldDef {
	key: string;
	label: string;
	placeholder: string;
	kind?: 'text' | 'number' | 'boolean' | 'select';
	options?: FilterOption[];
}

export interface CategoryMeta {
	type: ElementType;
	label: string;
	singular: string;
	domain: 'character' | 'equipment' | 'bestiary';
	subtitle: string;
	blurb: string;
	sortFields: { value: string; label: string }[];
	filters: FilterFieldDef[];
}

export interface DomainGroup {
	id: CategoryMeta['domain'];
	title: string;
	subtitle: string;
}

export const CATEGORY_ICONS: Record<ElementType, IconSvgElement> = {
	classes: CrownIcon,
	races: UserGroupIcon,
	skills: Compass01Icon,
	technicks: Sword01Icon,
	performances: MusicNote01Icon,
	magick: MagicWand01Icon,
	high_arcana: SparklesIcon,
	equipage: Shield01Icon,
	monsters: SkullIcon
};

export const DOMAIN_ICONS: Record<CategoryMeta['domain'], IconSvgElement> = {
	character: Award01Icon,
	equipment: Shield01Icon,
	bestiary: SkullIcon
};

export const COMPENDIUM_DOMAINS: DomainGroup[] = [
	{
		id: 'character',
		title: 'Character Options',
		subtitle: 'Classes, races, skills, technicks, performances, and magick'
	},
	{
		id: 'equipment',
		title: 'Equipment & Relics',
		subtitle: 'Weapons, armour, alchemical items, and enchanted gear'
	},
	{
		id: 'bestiary',
		title: 'Allies & Adversaries',
		subtitle: 'Monsters, NPCs, creatures, and encounter stat blocks'
	}
];

export const COMPENDIUM_CATEGORIES: CategoryMeta[] = [
	{
		type: 'classes',
		label: 'Base Classes',
		singular: 'Class',
		domain: 'character',
		subtitle: '20-level progressions & talent trees',
		blurb:
			'Core martial, magickal, and specialist callings with 20-level progressions and talent trees.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' },
			{ value: 'hit_points', label: 'Hit Points' },
			{ value: 'mana_points', label: 'Mana Points' },
			{ value: 'initiative', label: 'Initiative' }
		],
		filters: [
			{
				key: 'hit_points',
				label: 'Base Hit Points',
				placeholder: 'Any Hit Points',
				kind: 'select',
				options: [
					{ value: '18+Vit', label: '18 + Vit ( +4 / Lv )' },
					{ value: '24+Vit', label: '24 + Vit ( +5 / Lv )' },
					{ value: '30+Vit', label: '30 + Vit ( +6 / Lv )' }
				]
			},
			{
				key: 'mana_points',
				label: 'Base Mana Points',
				placeholder: 'Any Mana Points',
				kind: 'select',
				options: [
					{ value: '6+Mnd', label: '6 + Mnd ( +2 / Lv )' },
					{ value: '12+Mnd', label: '12 + Mnd ( +3 / Lv )' }
				]
			}
		]
	},
	{
		type: 'races',
		label: 'Races',
		singular: 'Race',
		domain: 'character',
		subtitle: 'Ancestries, traits & adjustments',
		blurb:
			'Playable peoples of the realm, their attribute adjustments, traits, and innate technicks.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: []
	},
	{
		type: 'skills',
		label: 'Skills',
		singular: 'Skill',
		domain: 'character',
		subtitle: 'Proficiencies & skill actions',
		blurb:
			'Trained and untrained proficiencies, governing attributes, and specialized skill actions.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'attribute', label: 'Attribute' },
			{ value: 'trained_only', label: 'Trained Only' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'attribute',
				label: 'Attribute',
				placeholder: 'All Attributes',
				kind: 'select',
				options: [
					{ value: 'Str', label: 'Strength (Str)' },
					{ value: 'Agi', label: 'Agility (Agi)' },
					{ value: 'Vit', label: 'Vitality (Vit)' },
					{ value: 'Int', label: 'Intelligence (Int)' },
					{ value: 'Mnd', label: 'Mind (Mnd)' },
					{ value: 'Chr', label: 'Charisma (Chr)' }
				]
			},
			{ key: 'trained_only', label: 'Training Requirement', placeholder: 'Any', kind: 'boolean' },
			{
				key: 'armour_check_penalty',
				label: 'Armour Check Penalty',
				placeholder: 'Any',
				kind: 'boolean'
			}
		]
	},
	{
		type: 'technicks',
		label: 'Technicks',
		singular: 'Technick',
		domain: 'character',
		subtitle: 'Martial maneuvers & combat feats',
		blurb: 'Martial maneuvers, combat feats, prerequisites, and special tactical abilities.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: []
	},
	{
		type: 'performances',
		label: 'Performances',
		singular: 'Performance',
		domain: 'character',
		subtitle: 'Bardic songs & Perform DC tiers',
		blurb: 'Musical ballads, scherzos, and tiered Perform check DC effects.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'check', label: 'Check' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'check',
				label: 'Perform Check Type',
				placeholder: 'All Check Types',
				kind: 'select',
				options: [
					{ value: 'Will Defence', label: 'Vs. Will Defence' },
					{ value: 'Fort', label: 'Vs. Fortitude Defence' },
					{ value: 'determines the effect', label: 'Tiered DC Check' }
				]
			}
		]
	},
	{
		type: 'magick',
		label: 'Magick Spells',
		singular: 'Spell',
		domain: 'character',
		subtitle: 'Spells across all five schools',
		blurb:
			'Incantations across every school of magick with MP costs, targets, and Spellcraft DC tiers.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'mp_cost', label: 'MP Cost' },
			{ value: 'school', label: 'School' },
			{ value: 'time', label: 'Casting Time' },
			{ value: 'target', label: 'Target' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'school',
				label: 'Magick School',
				placeholder: 'All Schools',
				kind: 'select',
				options: [
					{ value: 'Black Magick', label: 'Black Magick' },
					{ value: 'Blue Magick', label: 'Blue Magick' },
					{ value: 'Green Magick', label: 'Green Magick' },
					{ value: 'Red Magick', label: 'Red Magick' },
					{ value: 'White Magick', label: 'White Magick' }
				]
			},
			{
				key: 'mp_cost',
				label: 'MP Cost',
				placeholder: 'Any MP Cost',
				kind: 'select',
				options: [
					{ value: '0', label: '0 MP' },
					{ value: '4', label: '4 MP' },
					{ value: '6', label: '6 MP' },
					{ value: '10', label: '10 MP' },
					{ value: '16', label: '16 MP' },
					{ value: '24', label: '24 MP' },
					{ value: '34', label: '34 MP' }
				]
			},
			{
				key: 'time',
				label: 'Casting Time',
				placeholder: 'Any Casting Time',
				kind: 'select',
				options: [
					{ value: 'Primary Action', label: 'Primary Action' },
					{ value: 'Secondary Action', label: 'Secondary Action' },
					{ value: 'All-out Action', label: 'All-out Action' }
				]
			},
			{ key: 'target', label: 'Target', placeholder: 'e.g. One creature, Area' }
		]
	},
	{
		type: 'high_arcana',
		label: 'High Arcana',
		singular: 'High Arcana',
		domain: 'character',
		subtitle: 'Metamagick & spell masteries',
		blurb: 'Advanced spellcasting masteries and metamagickal modifications.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: []
	},
	{
		type: 'equipage',
		label: 'Equipage',
		singular: 'Item',
		domain: 'equipment',
		subtitle: 'Weapons, armour & wondrous gear',
		blurb: 'Weapons, shields, armour, alchemical concoctions, and wondrous gear.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'category', label: 'Category' },
			{ value: 'cost', label: 'Cost' },
			{ value: 'availability', label: 'Availability' },
			{ value: 'bulk', label: 'Bulk' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'category',
				label: 'Category',
				placeholder: 'All Categories',
				kind: 'select',
				options: [
					{ value: 'Axes', label: 'Axes' },
					{ value: 'Bludgeons', label: 'Bludgeons' },
					{ value: 'Knives', label: 'Knives' },
					{ value: 'Polearms', label: 'Polearms' },
					{ value: 'Swords', label: 'Swords' },
					{ value: 'Bows', label: 'Bows' },
					{ value: 'Crossbows', label: 'Crossbows' },
					{ value: 'Arrows', label: 'Arrows' },
					{ value: 'Bolts', label: 'Bolts' },
					{ value: 'Staves', label: 'Staves' },
					{ value: 'Shields', label: 'Shields' },
					{ value: 'Light Armour', label: 'Light Armour' },
					{ value: 'Heavy Armour', label: 'Heavy Armour' },
					{ value: 'Mystic Armour', label: 'Mystic Armour' },
					{ value: 'Instruments', label: 'Instruments' },
					{ value: 'Accessories', label: 'Accessories' },
					{ value: 'Potions', label: 'Potions' },
					{ value: 'Poisons', label: 'Poisons' },
					{ value: 'Black Magick Scrolls', label: 'Black Magick Scrolls' },
					{ value: 'Blue Magick Scrolls', label: 'Blue Magick Scrolls' },
					{ value: 'Green Magick Scrolls', label: 'Green Magick Scrolls' },
					{ value: 'Red Magick Scrolls', label: 'Red Magick Scrolls' },
					{ value: 'White Magick Scrolls', label: 'White Magick Scrolls' },
					{ value: 'Orchestral Scores', label: 'Orchestral Scores' },
					{ value: 'Prosthetics', label: 'Prosthetics' },
					{ value: 'General Equipment', label: 'General Equipment' },
					{ value: 'Mounts', label: 'Mounts' },
					{ value: 'Resources', label: 'Resources' }
				]
			},
			{
				key: 'availability',
				label: 'Availability',
				placeholder: 'All Availabilities',
				kind: 'select',
				options: [
					{ value: 'Common', label: 'Common' },
					{ value: 'Uncommon', label: 'Uncommon' },
					{ value: 'Rare', label: 'Rare' },
					{ value: 'Exotic', label: 'Exotic' },
					{ value: 'Epic', label: 'Epic' },
					{ value: 'Legendary', label: 'Legendary' },
					{ value: 'Mythic', label: 'Mythic' }
				]
			},
			{
				key: 'bulk',
				label: 'Bulk',
				placeholder: 'Any Bulk',
				kind: 'select',
				options: [
					{ value: 'Light bulk', label: 'Light Bulk (1/10)' },
					{ value: '1 bulk', label: '1 Bulk' },
					{ value: '2 bulk', label: '2 Bulk' }
				]
			},
			{ key: 'cost', label: 'Cost', placeholder: 'Exact cost (e.g. 400)' }
		]
	},
	{
		type: 'monsters',
		label: 'Bestiary',
		singular: 'Monster',
		domain: 'bestiary',
		subtitle: 'Creatures, foes & NPC stat blocks',
		blurb: 'Creatures, foes, and NPCs complete with defences, attacks, attributes, and abilities.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'cr', label: 'Challenge Rating' },
			{ value: 'level', label: 'Level' },
			{ value: 'type', label: 'Creature Type' },
			{ value: 'size', label: 'Size' },
			{ value: 'hp', label: 'Hit Points' },
			{ value: 'mp', label: 'Magic Points' },
			{ value: 'xp', label: 'Experience' },
			{ value: 'alignment', label: 'Alignment' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'cr',
				label: 'Challenge Rating (CR)',
				placeholder: 'Any CR',
				kind: 'select',
				options: [
					{ value: '1/2', label: 'CR 1/2' },
					{ value: '1', label: 'CR 1' },
					{ value: '2', label: 'CR 2' },
					{ value: '3', label: 'CR 3' },
					{ value: '4', label: 'CR 4' },
					{ value: '5', label: 'CR 5' },
					{ value: '6', label: 'CR 6' },
					{ value: '7', label: 'CR 7' },
					{ value: '8', label: 'CR 8' },
					{ value: '9', label: 'CR 9' },
					{ value: '10', label: 'CR 10' },
					{ value: '11', label: 'CR 11' }
				]
			},
			{
				key: 'monster_type',
				label: 'Creature Type',
				placeholder: 'All Creature Types',
				kind: 'select',
				options: [
					{ value: 'Beast', label: 'Beast' },
					{ value: 'Beastkin', label: 'Beastkin' },
					{ value: 'Celestial', label: 'Celestial' },
					{ value: 'Construct', label: 'Construct' },
					{ value: 'Dragon', label: 'Dragon' },
					{ value: 'Elemental', label: 'Elemental' },
					{ value: 'Fae', label: 'Fae' },
					{ value: 'Gawro', label: 'Gawro' },
					{ value: 'Giant', label: 'Giant' },
					{ value: 'Goblin', label: 'Goblin' },
					{ value: 'Half-Elf', label: 'Half-Elf' },
					{ value: 'Halfling', label: 'Halfling' },
					{ value: 'Human', label: 'Human' },
					{ value: 'Incorporeal', label: 'Incorporeal' },
					{ value: 'Infernal', label: 'Infernal' },
					{ value: 'Lycan', label: 'Lycan' },
					{ value: 'Nonheroic', label: 'Nonheroic NPC' },
					{ value: 'Orc', label: 'Orc' },
					{ value: 'Undead', label: 'Undead' },
					{ value: 'Vampyre', label: 'Vampyre' }
				]
			},
			{
				key: 'size',
				label: 'Size',
				placeholder: 'All Sizes',
				kind: 'select',
				options: [
					{ value: 'Fine', label: 'Fine' },
					{ value: 'Diminutive', label: 'Diminutive' },
					{ value: 'Tiny', label: 'Tiny' },
					{ value: 'Small', label: 'Small' },
					{ value: 'Medium', label: 'Medium' },
					{ value: 'Large', label: 'Large' },
					{ value: 'Huge', label: 'Huge' },
					{ value: 'Gargantuan', label: 'Gargantuan' },
					{ value: 'Colossal', label: 'Colossal' }
				]
			},
			{
				key: 'alignment',
				label: 'Alignment',
				placeholder: 'All Alignments',
				kind: 'select',
				options: [
					{ value: 'Pure Good', label: 'Pure Good' },
					{ value: 'Neutral Good', label: 'Neutral Good' },
					{ value: 'Corrupt Good', label: 'Corrupt Good' },
					{ value: 'Pure Neutral', label: 'Pure Neutral' },
					{ value: 'Neutral', label: 'Neutral' },
					{ value: 'Corrupt Neutral', label: 'Corrupt Neutral' },
					{ value: 'Pure Evil', label: 'Pure Evil' },
					{ value: 'Neutral Evil', label: 'Neutral Evil' },
					{ value: 'Corrupt Evil', label: 'Corrupt Evil' }
				]
			},
			{
				key: 'level',
				label: 'Level',
				placeholder: 'Any Level',
				kind: 'select',
				options: [
					{ value: '1', label: 'Level 1' },
					{ value: '2', label: 'Level 2' },
					{ value: '3', label: 'Level 3' },
					{ value: '4', label: 'Level 4' },
					{ value: '5', label: 'Level 5' },
					{ value: '6', label: 'Level 6' },
					{ value: '7', label: 'Level 7' },
					{ value: '8', label: 'Level 8' },
					{ value: '9', label: 'Level 9' },
					{ value: '10', label: 'Level 10' },
					{ value: '11', label: 'Level 11' }
				]
			}
		]
	}
];

export const CATEGORY_MAP: Record<ElementType, CategoryMeta> = Object.fromEntries(
	COMPENDIUM_CATEGORIES.map((cat) => [cat.type, cat])
) as Record<ElementType, CategoryMeta>;

export function isElementType(val: string | null | undefined): val is ElementType {
	return Boolean(val && val in CATEGORY_MAP);
}

export function getEntryKey(type: ElementType, entry: CompendiumEntry): string {
	if (type === 'equipage') {
		const eq = entry as EquipageEntry;
		return `${type}:${eq.category ?? ''}:${eq.name}`;
	}
	return `${type}:${entry.name}`;
}

export async function fetchCompendium(
	params: {
		type: ElementType;
		query?: string;
		name?: string;
		filters?: Record<string, string>;
		sort_by?: string;
		sort_order?: 'asc' | 'desc';
		limit?: number;
		offset?: number;
	},
	signal?: AbortSignal
): Promise<QueryResponse> {
	const search = new URLSearchParams();
	search.set('type', params.type);

	if (params.query?.trim()) search.set('query', params.query.trim());
	if (params.name?.trim()) search.set('name', params.name.trim());
	if (params.sort_by) search.set('sort_by', params.sort_by);
	if (params.sort_order) search.set('sort_order', params.sort_order);
	if (params.limit != null) search.set('limit', String(params.limit));
	if (params.offset != null && params.offset > 0) search.set('offset', String(params.offset));

	if (params.filters) {
		for (const [key, value] of Object.entries(params.filters)) {
			if (value && value.trim()) {
				search.set(key, value.trim());
			}
		}
	}

	const response = await fetch(`/v1/api/query?${search.toString()}`, { signal });
	if (!response.ok) {
		let detail = `Failed to load ${params.type} (${response.status})`;
		try {
			const payload = await response.json();
			if (payload?.detail) detail = String(payload.detail);
		} catch {
			// keep fallback message
		}
		throw new Error(detail);
	}
	return response.json() as Promise<QueryResponse>;
}
