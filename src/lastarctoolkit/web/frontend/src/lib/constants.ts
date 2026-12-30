import {
	Award01Icon,
	Compass01Icon,
	CrownIcon,
	GitBranchIcon,
	MagicWand01Icon,
	MusicNote01Icon,
	Orbit01Icon,
	Shield01Icon,
	SkullIcon,
	SparklesIcon,
	Sword01Icon,
	UserGroupIcon
} from '@hugeicons/core-free-icons';
import type { IconSvgElement } from '@hugeicons/svelte';
import type { CategoryMeta, DomainGroup, ElementType } from '#lib/compendium/types.js';
import type { DifficultyTier } from '#lib/encounters/types.js';

// --- Pagination & UI ---

export const PAGE_SIZE = 15;
export const DOT_FRAMES = ['.', '..', '...'] as const;
export const LOADING_DOTS_INTERVAL_MS = 400;

export const EQUIPAGE_RESERVED_KEYS = new Set([
	'id',
	'source_id',
	'name',
	'category',
	'cost',
	'availability',
	'description',
	'crafting',
	'crafting_materials',
	'cursed_item',
	'bulk',
	'magicks',
	'performances'
]);

// --- Auth & Storage ---

export const TOKEN_STORAGE_KEY = 'lastarc_session_token';
export const COMPENDIUM_SOURCES_STORAGE_KEY = 'lastarc_compendium_sources';

// --- Encounters & Initiative ---

export const INT_PATTERN = /[-+]?\d+/;
export const DIE_PATTERN = /d\s*(\d+)/i;

export const VALID_INIT_DICE = [4, 6, 8, 10, 12] as const;
export const MIN_INIT_DIE = 4;
export const MAX_INIT_DIE = 12;
export const DEFAULT_INIT_DIE = 8;
export const MAX_MONSTER_COUNT = 100;

export const COMMON_CONDITIONS = [
	'Bleeding',
	'Blinded',
	'Burning',
	'Charmed',
	'Dazed',
	'Deafened',
	'Frightened',
	'Grappled',
	'Hasted',
	'Paralyzed',
	'Poisoned',
	'Prone',
	'Silenced',
	'Slowed',
	'Staggered',
	'Stunned',
	'Weakened'
] as const;

export const DIFFICULTY_META: Record<
	DifficultyTier,
	{
		label: string;
		badgeVariant: 'default' | 'secondary' | 'outline' | 'destructive';
		description: string;
	}
> = {
	trivial: {
		label: 'Trivial',
		badgeVariant: 'outline',
		description: 'Minimal threat; requires little resource expenditure.'
	},
	easy: {
		label: 'Easy',
		badgeVariant: 'secondary',
		description: 'Light skirmish; party should prevail with minor attrition.'
	},
	moderate: {
		label: 'Moderate',
		badgeVariant: 'default',
		description: 'Standard tactical encounter matched to the party APL.'
	},
	hard: {
		label: 'Hard',
		badgeVariant: 'default',
		description: 'Demanding battle requiring strong tactics and MP management.'
	},
	deadly: {
		label: 'Deadly',
		badgeVariant: 'destructive',
		description: 'Exceeds standard APL balance cap (+3) or includes overleveled threats.'
	}
};

// --- Compendium Metadata ---

export const CATEGORY_ICONS: Record<ElementType, IconSvgElement> = {
	classes: CrownIcon,
	talents: GitBranchIcon,
	races: UserGroupIcon,
	skills: Compass01Icon,
	technicks: Sword01Icon,
	performances: MusicNote01Icon,
	magick: MagicWand01Icon,
	high_arcana: SparklesIcon,
	equipage: Shield01Icon,
	monsters: SkullIcon,
	aeons: Orbit01Icon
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
		subtitle: 'Classes, talents, races, skills, technicks, performances, and magick'
	},
	{
		id: 'equipment',
		title: 'Equipment & Relics',
		subtitle: 'Weapons, armour, alchemical items, and enchanted gear'
	},
	{
		id: 'bestiary',
		title: 'Allies & Adversaries',
		subtitle: 'Monsters, Aeons, Primals, NPCs, and encounter stat blocks'
	}
];

export const COMPENDIUM_CATEGORIES: CategoryMeta[] = [
	{
		type: 'classes',
		label: 'Classes',
		singular: 'Class',
		domain: 'character',
		subtitle: 'Base & advanced progressions & talent trees',
		blurb:
			'Base and advanced callings with level progressions, prerequisites, class features, and talent trees.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'class_tier', label: 'Class Tier' },
			{ value: 'id', label: 'Book Order' },
			{ value: 'hit_points', label: 'Hit Points' },
			{ value: 'mana_points', label: 'Mana Points' },
			{ value: 'initiative', label: 'Initiative' }
		],
		filters: [
			{
				key: 'class_tier',
				label: 'Class Tier',
				placeholder: 'All Classes',
				kind: 'select',
				options: [
					{ value: 'base', label: 'Base Classes' },
					{ value: 'advanced', label: 'Advanced Classes' }
				]
			},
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
		type: 'talents',
		label: 'Talents',
		singular: 'Talent Tree',
		domain: 'character',
		subtitle: 'Supplemental class talent trees',
		blurb:
			'Supplemental talent trees expanding base, advanced, and general character builds from sourcebooks.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'target_class', label: 'Target Class' },
			{ value: 'target_class_tier', label: 'Class Tier' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'target_class_tier',
				label: 'Class Tier',
				placeholder: 'All Class Tiers',
				kind: 'select',
				options: [
					{ value: 'base', label: 'Base Classes' },
					{ value: 'advanced', label: 'Advanced Classes' },
					{ value: 'general', label: 'General' }
				]
			},
			{
				key: 'target_class',
				label: 'Target Class',
				placeholder: 'e.g. Warrior, Mage, Paladin'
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
					{ value: 'Whips', label: 'Whips' },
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
					{ value: 'Masks', label: 'Masks' },
					{ value: 'Tomes', label: 'Tomes' },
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
	},
	{
		type: 'aeons',
		label: 'Aeons & Primals',
		singular: 'Aeon',
		domain: 'bestiary',
		subtitle: 'Summoned Primals & Special Summons',
		blurb:
			'Summonable Primals and Special Summons with affinities, relic idols, spells, ultimate abilities, and level scaling tables.',
		sortFields: [
			{ value: 'name', label: 'Name' },
			{ value: 'category', label: 'Summon Type' },
			{ value: 'affinity', label: 'Affinity' },
			{ value: 'idol_availability', label: 'Idol Availability' },
			{ value: 'id', label: 'Book Order' }
		],
		filters: [
			{
				key: 'category',
				label: 'Summon Type',
				placeholder: 'All Summons',
				kind: 'select',
				options: [
					{ value: 'primal', label: 'Primal' },
					{ value: 'special_summon', label: 'Special Summon' }
				]
			},
			{
				key: 'affinity',
				label: 'Affinity',
				placeholder: 'All Affinities',
				kind: 'select',
				options: [
					{ value: 'Fire', label: 'Fire' },
					{ value: 'Electric', label: 'Electric' },
					{ value: 'Cold', label: 'Cold' },
					{ value: 'Piercing', label: 'Piercing' },
					{ value: 'Slashing', label: 'Slashing' },
					{ value: 'Blunt', label: 'Blunt' },
					{ value: 'Dark', label: 'Dark' },
					{ value: 'Holy', label: 'Holy' }
				]
			},
			{
				key: 'idol_availability',
				label: 'Idol Availability',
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
			}
		]
	}
];

export const CATEGORY_MAP: Record<ElementType, CategoryMeta> = Object.fromEntries(
	COMPENDIUM_CATEGORIES.map((cat) => [cat.type, cat])
) as Record<ElementType, CategoryMeta>;
