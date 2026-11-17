export type ElementType =
	| 'monsters'
	| 'classes'
	| 'races'
	| 'equipage'
	| 'magick'
	| 'magick_schools'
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

export type MagickSchoolEntry = NamedDescription;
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
	| MagickSchoolEntry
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

export interface FilterFieldDef {
	key: string;
	label: string;
	placeholder: string;
	kind?: 'text' | 'number' | 'boolean';
}

export interface CategoryMeta {
	type: ElementType;
	label: string;
	singular: string;
	domain: 'character' | 'magick' | 'equipment' | 'bestiary';
	blurb: string;
	sortFields: { value: string; label: string }[];
	filters: FilterFieldDef[];
}

export interface DomainGroup {
	id: CategoryMeta['domain'];
	title: string;
	subtitle: string;
}

export const COMPENDIUM_DOMAINS: DomainGroup[] = [
	{
		id: 'character',
		title: 'Character Options',
		subtitle: 'Classes, ancestries, skills, combat technicks, and bardic performances'
	},
	{
		id: 'magick',
		title: 'Magick & Arcana',
		subtitle: 'Spells, schools of magick, and high arcana metamagick'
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
		blurb: 'Core martial, magickal, and specialist callings with 20-level progressions and talent trees.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' },
			{ value: 'hit_points', label: 'Hit Points' },
			{ value: 'mana_points', label: 'Mana Points' },
			{ value: 'initiative', label: 'Initiative' }
		],
		filters: [
			{ key: 'hit_points', label: 'Hit Points', placeholder: 'e.g. 30+Vit' },
			{ key: 'mana_points', label: 'Mana Points', placeholder: 'e.g. 6+Mnd' }
		]
	},
	{
		type: 'races',
		label: 'Races',
		singular: 'Race',
		domain: 'character',
		blurb: 'Playable peoples of the realm, their attribute adjustments, traits, and innate technicks.',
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
		blurb: 'Trained and untrained proficiencies, governing attributes, and specialized skill actions.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'attribute', label: 'Attribute' },
			{ value: 'trained_only', label: 'Trained Only' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{ key: 'attribute', label: 'Attribute', placeholder: 'e.g. Agi, Int, Str' },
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
		blurb: 'Musical ballads, scherzos, and tiered Perform check DC effects.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'check', label: 'Check' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [{ key: 'check', label: 'Perform Check', placeholder: 'e.g. Will, Perform' }]
	},
	{
		type: 'magick',
		label: 'Magick Spells',
		singular: 'Spell',
		domain: 'magick',
		blurb: 'Incantations across every school of magick with MP costs, targets, and Spellcraft DC tiers.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'mp_cost', label: 'MP Cost' },
			{ value: 'school', label: 'School' },
			{ value: 'time', label: 'Casting Time' },
			{ value: 'target', label: 'Target' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{ key: 'school', label: 'Magick School', placeholder: 'e.g. White, Black, Green' },
			{ key: 'mp_cost', label: 'MP Cost', placeholder: 'Exact MP (e.g. 4)', kind: 'number' },
			{ key: 'time', label: 'Casting Time', placeholder: 'e.g. Primary Action' },
			{ key: 'target', label: 'Target', placeholder: 'e.g. One creature' }
		]
	},
	{
		type: 'magick_schools',
		label: 'Magick Schools',
		singular: 'Magick School',
		domain: 'magick',
		blurb: 'Traditions and doctrines governing the arcane, divine, and terrestrial arts.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: []
	},
	{
		type: 'high_arcana',
		label: 'High Arcana',
		singular: 'High Arcana',
		domain: 'magick',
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
			{ key: 'category', label: 'Category', placeholder: 'e.g. Axes, Alchemical' },
			{ key: 'availability', label: 'Availability', placeholder: 'e.g. Common, Rare' },
			{ key: 'cost', label: 'Cost', placeholder: 'Exact cost (e.g. 400)' },
			{ key: 'bulk', label: 'Bulk', placeholder: 'e.g. 1 bulk' }
		]
	},
	{
		type: 'monsters',
		label: 'Bestiary',
		singular: 'Monster',
		domain: 'bestiary',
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
			{ key: 'cr', label: 'Challenge Rating (CR)', placeholder: 'Exact CR (e.g. 1/2, 4)' },
			{ key: 'monster_type', label: 'Creature Type', placeholder: 'e.g. undead, humanoid' },
			{ key: 'size', label: 'Size', placeholder: 'Exact size (e.g. Small, Large)' },
			{ key: 'alignment', label: 'Alignment', placeholder: 'e.g. chaotic, neutral' },
			{ key: 'level', label: 'Level', placeholder: 'Exact level (e.g. 1, 5)' }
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
