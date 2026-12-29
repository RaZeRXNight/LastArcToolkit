import { describe, expect, it } from 'vitest';
import {
	WEAPON_RANGE_ORDER,
	WEAPON_RANGE_TABLE,
	formatWeaponRangeSummary,
	getRangePenaltyAtDistance,
	getWeaponRangeProfile,
	inferRangedSizeFromName,
	normalizeRangedWeaponSize,
	resolveEquipageWeaponRange,
	resolveMonsterAttackWeaponRange
} from './weaponRanges.js';

describe('WEAPON_RANGE_TABLE', () => {
	it('defines exact Last Arc distance bands and penalties for all four weapon sizes', () => {
		expect(WEAPON_RANGE_ORDER).toEqual(['thrown', 'small', 'medium', 'large']);

		const thrown = getWeaponRangeProfile('thrown');
		expect(thrown.bands.map((b) => [b.min, b.max, b.penalty])).toEqual([
			[0, 6, 0],
			[7, 8, -2],
			[9, 10, -5],
			[11, 12, -10]
		]);
		expect(thrown.maxRange).toBe(12);
		expect(thrown.isThrown).toBe(true);

		const small = getWeaponRangeProfile('small');
		expect(small.bands.map((b) => [b.min, b.max, b.penalty])).toEqual([
			[0, 10, 0],
			[11, 20, -2],
			[21, 30, -5],
			[31, 40, -10]
		]);
		expect(small.maxRange).toBe(40);
		expect(small.isThrown).toBe(false);

		const medium = getWeaponRangeProfile('medium');
		expect(medium.bands.map((b) => [b.min, b.max, b.penalty])).toEqual([
			[0, 20, 0],
			[21, 40, -2],
			[41, 60, -5],
			[61, 80, -10]
		]);
		expect(medium.maxRange).toBe(80);

		const large = getWeaponRangeProfile('large');
		expect(large.bands.map((b) => [b.min, b.max, b.penalty])).toEqual([
			[0, 30, 0],
			[31, 60, -2],
			[61, 120, -5],
			[121, 240, -10]
		]);
		expect(large.maxRange).toBe(240);
	});
});

describe('getRangePenaltyAtDistance', () => {
	it('evaluates inclusive range band boundaries accurately', () => {
		const thrown = WEAPON_RANGE_TABLE.thrown;
		expect(getRangePenaltyAtDistance(thrown, 0)).toMatchObject({ penalty: 0, outOfRange: false });
		expect(getRangePenaltyAtDistance(thrown, 6)).toMatchObject({ penalty: 0, outOfRange: false });
		expect(getRangePenaltyAtDistance(thrown, 7)).toMatchObject({ penalty: -2, outOfRange: false });
		expect(getRangePenaltyAtDistance(thrown, 8)).toMatchObject({ penalty: -2, outOfRange: false });
		expect(getRangePenaltyAtDistance(thrown, 9)).toMatchObject({ penalty: -5, outOfRange: false });
		expect(getRangePenaltyAtDistance(thrown, 10)).toMatchObject({
			penalty: -5,
			outOfRange: false
		});
		expect(getRangePenaltyAtDistance(thrown, 11)).toMatchObject({
			penalty: -10,
			outOfRange: false
		});
		expect(getRangePenaltyAtDistance(thrown, 12)).toMatchObject({
			penalty: -10,
			outOfRange: false
		});
		expect(getRangePenaltyAtDistance(thrown, 13)).toEqual({
			band: null,
			penalty: null,
			outOfRange: true
		});
		expect(getRangePenaltyAtDistance(thrown, -1)).toEqual({
			band: null,
			penalty: null,
			outOfRange: true
		});

		const large = WEAPON_RANGE_TABLE.large;
		expect(getRangePenaltyAtDistance(large, 30).penalty).toBe(0);
		expect(getRangePenaltyAtDistance(large, 31).penalty).toBe(-2);
		expect(getRangePenaltyAtDistance(large, 120).penalty).toBe(-5);
		expect(getRangePenaltyAtDistance(large, 121).penalty).toBe(-10);
		expect(getRangePenaltyAtDistance(large, 240).penalty).toBe(-10);
		expect(getRangePenaltyAtDistance(large, 241).outOfRange).toBe(true);
	});
});

describe('normalizeRangedWeaponSize & inferRangedSizeFromName', () => {
	it('clamps extreme sizes into Small/Medium/Large brackets', () => {
		expect(normalizeRangedWeaponSize('Tiny')).toBe('small');
		expect(normalizeRangedWeaponSize('Small')).toBe('small');
		expect(normalizeRangedWeaponSize('Medium')).toBe('medium');
		expect(normalizeRangedWeaponSize('Large')).toBe('large');
		expect(normalizeRangedWeaponSize('Huge')).toBe('large');
		expect(normalizeRangedWeaponSize('')).toBeNull();
	});

	it('infers sensible default sizes when weapon size metadata is absent', () => {
		expect(inferRangedSizeFromName('Hand Crossbow')).toBe('small');
		expect(inferRangedSizeFromName('Shortbow')).toBe('small');
		expect(inferRangedSizeFromName('Longbow')).toBe('large');
		expect(inferRangedSizeFromName('Heavy Crossbow')).toBe('large');
		expect(inferRangedSizeFromName('Oak Staff')).toBe('medium');
	});
});

describe('resolveEquipageWeaponRange', () => {
	it('applies size-based ranges to bows, crossbows, and staves', () => {
		expect(
			resolveEquipageWeaponRange({ name: 'Hand Crossbow', category: 'Crossbows', size: 'Small' })
				?.category
		).toBe('small');
		expect(
			resolveEquipageWeaponRange({ name: 'Hunting Bow', category: 'Bows', size: 'Medium' })
				?.category
		).toBe('medium');
		expect(
			resolveEquipageWeaponRange({ name: 'Longbow', category: 'Bows', size: 'Large' })?.category
		).toBe('large');
		expect(
			resolveEquipageWeaponRange({ name: 'Oak Staff', category: 'Staves', size: 'Medium' })
				?.category
		).toBe('medium');
		expect(
			resolveEquipageWeaponRange({ name: 'Greatstaff', category: 'Staves', size: 'Large' })
				?.category
		).toBe('large');
	});

	it('applies thrown range to light melee weapons based on wielder size', () => {
		// Small axe is Light (throwable) for a Medium character, but not for a Small character
		const bhuj = { name: "Bandit's Bhuj", category: 'Axes', size: 'Small' };
		expect(resolveEquipageWeaponRange(bhuj, { wielderSize: 'Medium' })?.category).toBe('thrown');
		expect(resolveEquipageWeaponRange(bhuj, { wielderSize: 'Small' })).toBeNull();

		// Tiny knife is Light (throwable) for both Small and Medium characters
		const dagger = { name: 'Dagger', category: 'Knives', size: 'Tiny' };
		expect(resolveEquipageWeaponRange(dagger, { wielderSize: 'Medium' })?.category).toBe('thrown');
		expect(resolveEquipageWeaponRange(dagger, { wielderSize: 'Small' })?.category).toBe('thrown');

		// Explicitly throwable Medium weapon (e.g. Javelin) still gets Thrown range
		const javelin = {
			name: 'Javelin',
			category: 'Polearms',
			size: 'Medium',
			description: 'A light spear that can be thrown.'
		};
		expect(resolveEquipageWeaponRange(javelin, { wielderSize: 'Medium' })?.category).toBe('thrown');

		// Standard Medium/Large melee weapons without thrown property have no range
		expect(
			resolveEquipageWeaponRange({ name: 'Battleaxe', category: 'Axes', size: 'Medium' })
		).toBeNull();
		expect(
			resolveEquipageWeaponRange({ name: 'Greatsword', category: 'Swords', size: 'Large' })
		).toBeNull();
	});

	it('returns null for non-weapon equipage categories', () => {
		expect(
			resolveEquipageWeaponRange({ name: 'Quilted Doublet', category: 'Light Armour' })
		).toBeNull();
		expect(
			resolveEquipageWeaponRange({ name: 'Targe', category: 'Shields', size: 'Small' })
		).toBeNull();
		expect(
			resolveEquipageWeaponRange({ name: 'Malachite Ring', category: 'Accessories' })
		).toBeNull();
		expect(
			resolveEquipageWeaponRange({ name: 'Tome of Arcana', category: 'Tomes', size: 'Small' })
		).toBeNull();
		expect(resolveEquipageWeaponRange({ name: 'Iron Arrow', category: 'Arrows' })).toBeNull();
	});
});

describe('resolveMonsterAttackWeaponRange', () => {
	it('resolves ranged and thrown monster attacks accurately', () => {
		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Ranged',
				name: "Sage's Staff",
				bonus: '+23',
				damage: '3d8+7'
			})?.category
		).toBe('medium');

		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Ranged',
				name: 'Longbow',
				bonus: '+12',
				damage: '2d8+2'
			})?.category
		).toBe('large');

		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Ranged',
				name: 'Hand Crossbow',
				bonus: '+9',
				damage: '2d6'
			})?.category
		).toBe('small');

		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Ranged',
				name: 'Lob',
				bonus: '+24',
				damage: '1d8+14'
			})?.category
		).toBe('thrown');

		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Ranged',
				name: 'Dagger',
				bonus: '+10',
				damage: '1d6+2'
			})?.category
		).toBe('thrown');

		expect(resolveMonsterAttackWeaponRange('Ranged Heavy Crossbow +10 (2d10)')?.category).toBe(
			'large'
		);
	});

	it('returns null for melee-only monster attacks', () => {
		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Melee',
				name: 'Bite',
				bonus: '+28',
				damage: '2d6+18'
			})
		).toBeNull();
		expect(
			resolveMonsterAttackWeaponRange({
				type: 'Shield Bash',
				name: 'Targe',
				bonus: '+8',
				damage: '1d6+3'
			})
		).toBeNull();
	});
});

describe('formatWeaponRangeSummary', () => {
	it('formats compact summary string with penalties', () => {
		expect(formatWeaponRangeSummary(WEAPON_RANGE_TABLE.thrown)).toBe(
			'PB 0–6 · Short 7–8 (-2) · Mid 9–10 (-5) · Long 11–12 (-10)'
		);
	});
});
