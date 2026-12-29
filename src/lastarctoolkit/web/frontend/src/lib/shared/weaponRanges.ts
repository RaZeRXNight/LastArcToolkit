import type { MonsterAttackEntry } from '#lib/compendium/types.js';

export type WeaponRangeCategory = 'thrown' | 'small' | 'medium' | 'large';
export type WeaponRangeBandId = 'point_blank' | 'short' | 'mid' | 'long';

export interface WeaponRangeBand {
	id: WeaponRangeBandId;
	label: string;
	shortLabel: string;
	min: number;
	max: number;
	rangeText: string;
	penalty: number;
	penaltyLabel: string;
}

export interface WeaponRangeProfile {
	category: WeaponRangeCategory;
	label: string;
	maxRange: number;
	bands: readonly [WeaponRangeBand, WeaponRangeBand, WeaponRangeBand, WeaponRangeBand];
	pointBlank: WeaponRangeBand;
	short: WeaponRangeBand;
	mid: WeaponRangeBand;
	long: WeaponRangeBand;
	/** True when this range applies to throwing a weapon rather than primary ranged fire. */
	isThrown: boolean;
}

export interface WeaponRangeInput {
	name?: string | null;
	category?: string | null;
	size?: string | null;
	description?: string | null;
	/** Optional precomputed throwability flag (e.g. from CharacterSheet weapon classification). */
	can_be_thrown?: boolean;
}

export interface ResolveWeaponRangeOptions {
	/** Wielder size used to determine whether a melee weapon counts as Light / Thrown (defaults to 'Medium'). */
	wielderSize?: string | null;
}

export interface RangeDistanceEvaluation {
	band: WeaponRangeBand | null;
	penalty: number | null;
	outOfRange: boolean;
}

function makeBand(
	id: WeaponRangeBandId,
	label: string,
	shortLabel: string,
	min: number,
	max: number,
	penalty: number
): WeaponRangeBand {
	return {
		id,
		label,
		shortLabel,
		min,
		max,
		rangeText: `${min}–${max}`,
		penalty,
		penaltyLabel: penalty === 0 ? 'No Penalty' : `${penalty}`
	};
}

function makeProfile(
	category: WeaponRangeCategory,
	label: string,
	ranges: readonly [
		readonly [number, number],
		readonly [number, number],
		readonly [number, number],
		readonly [number, number]
	]
): WeaponRangeProfile {
	const pointBlank = makeBand('point_blank', 'Point-Blank', 'PB', ranges[0][0], ranges[0][1], 0);
	const short = makeBand('short', 'Short Range', 'Short', ranges[1][0], ranges[1][1], -2);
	const mid = makeBand('mid', 'Mid-Range', 'Mid', ranges[2][0], ranges[2][1], -5);
	const long = makeBand('long', 'Long Range', 'Long', ranges[3][0], ranges[3][1], -10);
	return {
		category,
		label,
		maxRange: long.max,
		bands: [pointBlank, short, mid, long] as const,
		pointBlank,
		short,
		mid,
		long,
		isThrown: category === 'thrown'
	};
}

export const WEAPON_RANGE_ORDER: readonly WeaponRangeCategory[] = [
	'thrown',
	'small',
	'medium',
	'large'
] as const;

/**
 * Last Arc Weapon Range table (distances in squares).
 *
 * - Thrown: 0-6 (0), 7-8 (-2), 9-10 (-5), 11-12 (-10)
 * - Small:  0-10 (0), 11-20 (-2), 21-30 (-5), 31-40 (-10)
 * - Medium: 0-20 (0), 21-40 (-2), 41-60 (-5), 61-80 (-10)
 * - Large:  0-30 (0), 31-60 (-2), 61-120 (-5), 121-240 (-10)
 */
export const WEAPON_RANGE_TABLE: Readonly<Record<WeaponRangeCategory, WeaponRangeProfile>> = {
	thrown: makeProfile('thrown', 'Thrown', [
		[0, 6],
		[7, 8],
		[9, 10],
		[11, 12]
	]),
	small: makeProfile('small', 'Small', [
		[0, 10],
		[11, 20],
		[21, 30],
		[31, 40]
	]),
	medium: makeProfile('medium', 'Medium', [
		[0, 20],
		[21, 40],
		[41, 60],
		[61, 80]
	]),
	large: makeProfile('large', 'Large', [
		[0, 30],
		[31, 60],
		[61, 120],
		[121, 240]
	])
};

const SIZE_RANKS: Readonly<Record<string, number>> = {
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

const RANGED_EQUIPAGE_CATEGORIES = new Set([
	'bows',
	'crossbows',
	'staves',
	'ranged',
	'ranged weapons',
	'firearms',
	'guns'
]);

const THROWN_EQUIPAGE_CATEGORIES = new Set(['thrown', 'thrown weapons']);

const MELEE_EQUIPAGE_CATEGORIES = new Set([
	'axes',
	'bludgeons',
	'knives',
	'polearms',
	'swords',
	'whips',
	'weapons'
]);

const EXPLICIT_THROWN_PATTERN =
	/\b(?:thrown|throwing|can be thrown|may be thrown|javelin|chakram|shuriken|kunai|boomerang|bolas|dart|tomahawk|francisca|handaxe|hand axe)\b/i;

const MONSTER_THROWN_ATTACK_PATTERN =
	/\b(?:thrown|throw|throwing|lob|rock|boulder|stone|pebble|javelin|spear|dagger|knife|knives|stiletto|dirk|kukri|shuriken|kunai|dart|chakram|hatchet|handaxe|hand axe|tomahawk|francisca|boomerang|bolas|net|bomb|flask|grenade|alchemical|trident|club|hammer|axe|spit|glob|acid|quill|spine|thorn|needle|barb|venom|ink|spore|web)\b/i;

const SMALL_RANGED_NAME_PATTERN =
	/\b(?:hand\s+crossbow|pistol\s+crossbow|mini\s+crossbow|short\s*bow|hand\s+bow|sling|blowgun|pistol|handgun|wand|short\s+staff)\b/i;

const LARGE_RANGED_NAME_PATTERN =
	/\b(?:long\s*bow|great\s*bow|war\s*bow|heavy\s+crossbow|great\s+crossbow|siege\s+crossbow|arbalest|ballista|great\s*staff|war\s*staff|cannon|culverin)\b/i;

const GENERIC_RANGED_NAME_PATTERN =
	/\b(?:bow|crossbow|staff|stave|rod|sceptre|scepter|rifle|musket|carbine|gun|blunderbuss|launcher)\b/i;

const INLINE_SIZE_PATTERN = /\b(small|medium|large)\b/i;

export function getWeaponRangeProfile(category: WeaponRangeCategory): WeaponRangeProfile {
	return WEAPON_RANGE_TABLE[category];
}

export function getRangePenaltyAtDistance(
	profile: WeaponRangeProfile,
	distanceSquares: number
): RangeDistanceEvaluation {
	if (!Number.isFinite(distanceSquares) || distanceSquares < 0) {
		return { band: null, penalty: null, outOfRange: true };
	}
	for (const band of profile.bands) {
		if (distanceSquares >= band.min && distanceSquares <= band.max) {
			return { band, penalty: band.penalty, outOfRange: false };
		}
	}
	return { band: null, penalty: null, outOfRange: true };
}

export function normalizeRangedWeaponSize(
	size: string | null | undefined
): Exclude<WeaponRangeCategory, 'thrown'> | null {
	if (!size) return null;
	const key = size.trim().toLowerCase();
	if (!key) return null;
	if (key === 'fine' || key === 'diminutive' || key === 'tiny' || key === 'small') {
		return 'small';
	}
	if (key === 'medium') {
		return 'medium';
	}
	if (key === 'large' || key === 'huge' || key === 'gargantuan' || key === 'colossal') {
		return 'large';
	}
	return null;
}

export function inferRangedSizeFromName(
	name: string | null | undefined
): Exclude<WeaponRangeCategory, 'thrown'> {
	const text = (name ?? '').trim();
	if (!text) return 'medium';
	if (SMALL_RANGED_NAME_PATTERN.test(text)) return 'small';
	if (LARGE_RANGED_NAME_PATTERN.test(text)) return 'large';
	return 'medium';
}

function getSizeRank(size: string | null | undefined): number | null {
	if (!size) return null;
	const rank = SIZE_RANKS[size.trim().toLowerCase()];
	return rank === undefined ? null : rank;
}

function isLightMeleeWeapon(
	category: string,
	size: string | null | undefined,
	wielderSize: string | null | undefined
): boolean {
	const wielderRank = getSizeRank(wielderSize) ?? SIZE_RANKS.medium;
	let weaponRank = getSizeRank(size);
	if (weaponRank === null && category === 'knives') {
		weaponRank = SIZE_RANKS.tiny;
	}
	return weaponRank !== null && wielderRank - weaponRank >= 1;
}

/**
 * Resolve the Last Arc weapon range profile for an equipage entry or character weapon.
 * Returns `null` for non-ranged, non-throwable gear (e.g. armour, shields, heavy melee weapons).
 */
export function resolveEquipageWeaponRange(
	weapon: WeaponRangeInput | null | undefined,
	options: ResolveWeaponRangeOptions = {}
): WeaponRangeProfile | null {
	if (!weapon) return null;

	const cat = (weapon.category ?? '').trim().toLowerCase();
	const name = (weapon.name ?? '').trim();
	const desc = (weapon.description ?? '').trim();

	if (THROWN_EQUIPAGE_CATEGORIES.has(cat)) {
		return WEAPON_RANGE_TABLE.thrown;
	}

	if (RANGED_EQUIPAGE_CATEGORIES.has(cat)) {
		const normalizedSize = normalizeRangedWeaponSize(weapon.size);
		const sizeCategory = normalizedSize ?? inferRangedSizeFromName(name);
		return WEAPON_RANGE_TABLE[sizeCategory];
	}

	if (cat === 'weapons' && GENERIC_RANGED_NAME_PATTERN.test(name)) {
		const normalizedSize = normalizeRangedWeaponSize(weapon.size);
		const sizeCategory = normalizedSize ?? inferRangedSizeFromName(name);
		return WEAPON_RANGE_TABLE[sizeCategory];
	}

	if (MELEE_EQUIPAGE_CATEGORIES.has(cat)) {
		if (weapon.can_be_thrown === true) {
			return WEAPON_RANGE_TABLE.thrown;
		}
		if (
			weapon.can_be_thrown === undefined &&
			isLightMeleeWeapon(cat, weapon.size, options.wielderSize)
		) {
			return WEAPON_RANGE_TABLE.thrown;
		}
		if (EXPLICIT_THROWN_PATTERN.test(name) || EXPLICIT_THROWN_PATTERN.test(desc)) {
			return WEAPON_RANGE_TABLE.thrown;
		}
	}

	return null;
}

/**
 * Resolve the weapon range profile for a Bestiary / Encounter monster attack entry.
 * Applies to `Ranged` attacks and attacks explicitly marked as thrown/ranged.
 */
export function resolveMonsterAttackWeaponRange(
	attack: MonsterAttackEntry | null | undefined,
	options: { monsterSize?: string | null } = {}
): WeaponRangeProfile | null {
	if (!attack) return null;

	let attackType = '';
	let attackName: string;
	let attackNotes = '';

	if (typeof attack === 'string') {
		const trimmed = attack.trim();
		if (!trimmed) return null;
		const prefixMatch =
			/^(Melee\/Ranged|Ranged\/Melee|Ranged|Melee|Thrown|Shield\s+Bash)\b\s*(.*)$/i.exec(trimmed);
		if (prefixMatch) {
			attackType = prefixMatch[1].trim();
			attackName = prefixMatch[2].trim();
		} else {
			attackName = trimmed;
		}
	} else {
		attackType = (attack.type ?? '').trim();
		attackName = (attack.name ?? '').trim();
		attackNotes = (attack.notes ?? '').trim();
	}

	const combined = `${attackName} ${attackNotes}`.trim();
	const typeLower = attackType.toLowerCase();
	const isRangedType = typeLower.includes('ranged') || typeLower.includes('thrown');
	const notesMentionThrown = /\b(?:thrown|throwing|ranged)\b/i.test(attackNotes);

	if (!isRangedType && !notesMentionThrown) {
		return null;
	}

	if (typeLower.includes('thrown') || /\bthrown\b/i.test(combined)) {
		return WEAPON_RANGE_TABLE.thrown;
	}

	// Check explicit ranged weapon archetypes before generic thrown keywords
	if (SMALL_RANGED_NAME_PATTERN.test(combined)) {
		return WEAPON_RANGE_TABLE.small;
	}
	if (LARGE_RANGED_NAME_PATTERN.test(combined)) {
		return WEAPON_RANGE_TABLE.large;
	}
	if (GENERIC_RANGED_NAME_PATTERN.test(combined)) {
		const inlineSize = INLINE_SIZE_PATTERN.exec(combined);
		if (inlineSize) {
			const normalized = normalizeRangedWeaponSize(inlineSize[1]);
			if (normalized) return WEAPON_RANGE_TABLE[normalized];
		}
		return WEAPON_RANGE_TABLE.medium;
	}

	// Thrown weapons & lobbed/hurled natural ranged attacks
	if (MONSTER_THROWN_ATTACK_PATTERN.test(combined)) {
		return WEAPON_RANGE_TABLE.thrown;
	}

	// Fallback for other named Ranged attacks: respect explicit size in notes or monster size
	const inlineSize = INLINE_SIZE_PATTERN.exec(combined);
	if (inlineSize) {
		const normalized = normalizeRangedWeaponSize(inlineSize[1]);
		if (normalized) return WEAPON_RANGE_TABLE[normalized];
	}

	const monsterNormalized = normalizeRangedWeaponSize(options.monsterSize);
	return WEAPON_RANGE_TABLE[monsterNormalized ?? 'medium'];
}

export function formatWeaponRangeSummary(profile: WeaponRangeProfile): string {
	return profile.bands
		.map((band) =>
			band.penalty === 0
				? `${band.shortLabel} ${band.rangeText}`
				: `${band.shortLabel} ${band.rangeText} (${band.penaltyLabel})`
		)
		.join(' · ');
}
