import type { CharacterEquipmentItem } from '#lib/characters/types.js';
import { describe, expect, it } from 'vitest';
import {
	classifyEquipageFilterGroup,
	countEquipmentBySlotFilter,
	filterCharacterEquipment,
	getEquipageFilterLabel,
	resolveBuySheetCategoryForFilter
} from './equipageFilters.js';

function makeItem(overrides: Partial<CharacterEquipmentItem>): CharacterEquipmentItem {
	return {
		name: 'Item',
		category: 'General Equipment',
		cost_value: 100,
		bulk_value: 1,
		quantity: 1,
		equipped: false,
		...overrides
	};
}

const SAMPLE_EQUIPMENT: CharacterEquipmentItem[] = [
	makeItem({
		name: 'Longbow',
		category: 'Bows',
		size: 'Large',
		damage: '2d8',
		damage_type: 'Piercing',
		equipped: true,
		description: 'A tall war bow.'
	}),
	makeItem({
		name: 'Quilted Doublet',
		category: 'Light Armour',
		equipped: true,
		description: 'A padded gambeson.'
	}),
	makeItem({
		name: 'Targe',
		category: 'Shields',
		equipped: false,
		description: 'A sturdy round shield.'
	}),
	makeItem({
		name: 'Arcane Primer',
		category: 'Tomes',
		fields_of_study: 'Arcane',
		equipped: true,
		description: 'Notes on elementary spellcraft.'
	}),
	makeItem({
		name: 'Malachite Ring',
		category: 'Accessories',
		slot: 'Finger',
		equipped: true,
		effect: '+1 Perception'
	}),
	makeItem({
		name: 'Silver Spectacles',
		category: 'Accessories',
		slot: 'Eyes',
		equipped: false,
		description: 'Allows sight in pitch darkness.'
	}),
	makeItem({
		name: 'Hi-Potion',
		category: 'Potions',
		quantity: 3,
		equipped: false,
		effect: 'Restores 15 HP.'
	})
];

describe('classifyEquipageFilterGroup & countEquipmentBySlotFilter', () => {
	it('groups equipment into expected slot buckets and counts each accurately', () => {
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[0])).toBe('weapons');
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[1])).toBe('armour');
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[2])).toBe('shields');
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[3])).toBe('tome');
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[4])).toBe('accessory');
		expect(classifyEquipageFilterGroup(SAMPLE_EQUIPMENT[6])).toBe('other');

		expect(countEquipmentBySlotFilter(SAMPLE_EQUIPMENT)).toEqual({
			all: 7,
			weapons: 1,
			armour: 1,
			shields: 1,
			tome: 1,
			accessory: 2,
			other: 1
		});
	});
});

describe('filterCharacterEquipment', () => {
	it('filters by slot group and preserves original inventory indices', () => {
		const accessories = filterCharacterEquipment(SAMPLE_EQUIPMENT, { filter: 'accessory' });
		expect(accessories.map((e) => ({ name: e.item.name, index: e.index }))).toEqual([
			{ name: 'Malachite Ring', index: 4 },
			{ name: 'Silver Spectacles', index: 5 }
		]);

		const tomes = filterCharacterEquipment(SAMPLE_EQUIPMENT, { filter: 'tome' });
		expect(tomes.map((e) => ({ name: e.item.name, index: e.index }))).toEqual([
			{ name: 'Arcane Primer', index: 3 }
		]);

		const armour = filterCharacterEquipment(SAMPLE_EQUIPMENT, { filter: 'armour' });
		expect(armour.map((e) => ({ name: e.item.name, index: e.index }))).toEqual([
			{ name: 'Quilted Doublet', index: 1 }
		]);
	});

	it('combines slot/category filter with search query and equipped state', () => {
		const silverAccessory = filterCharacterEquipment(SAMPLE_EQUIPMENT, {
			filter: 'accessory',
			searchQuery: 'darkness'
		});
		expect(silverAccessory.map((e) => e.item.name)).toEqual(['Silver Spectacles']);
		expect(silverAccessory[0].index).toBe(5);

		// Search term that matches a Tome should not return results when Accessories filter is active
		const mismatch = filterCharacterEquipment(SAMPLE_EQUIPMENT, {
			filter: 'accessory',
			searchQuery: 'spellcraft'
		});
		expect(mismatch).toEqual([]);

		// Equipped filter works alongside slot filter
		const equippedAccessories = filterCharacterEquipment(SAMPLE_EQUIPMENT, {
			filter: 'accessory',
			equippedFilter: 'equipped'
		});
		expect(equippedAccessories.map((e) => e.item.name)).toEqual(['Malachite Ring']);

		const stowedAccessories = filterCharacterEquipment(SAMPLE_EQUIPMENT, {
			filter: 'accessory',
			equippedFilter: 'unequipped'
		});
		expect(stowedAccessories.map((e) => e.item.name)).toEqual(['Silver Spectacles']);
	});

	it('supports exact category filtering', () => {
		const potions = filterCharacterEquipment(SAMPLE_EQUIPMENT, { filter: 'category:Potions' });
		expect(potions.map((e) => ({ name: e.item.name, index: e.index }))).toEqual([
			{ name: 'Hi-Potion', index: 6 }
		]);
	});
});

describe('getEquipageFilterLabel & resolveBuySheetCategoryForFilter', () => {
	it('maps tab filters to display labels and Buy Equipment pre-filters', () => {
		expect(getEquipageFilterLabel('tome')).toBe('Tomes');
		expect(getEquipageFilterLabel('armour')).toBe('Armour');
		expect(getEquipageFilterLabel('accessory')).toBe('Accessories');
		expect(getEquipageFilterLabel('category:Bows')).toBe('Bows');

		expect(resolveBuySheetCategoryForFilter('all')).toBeNull();
		expect(resolveBuySheetCategoryForFilter('weapons')).toBeNull();
		expect(resolveBuySheetCategoryForFilter('tome')).toBe('Tomes');
		expect(resolveBuySheetCategoryForFilter('armour')).toBe('Armour');
		expect(resolveBuySheetCategoryForFilter('accessory')).toBe('Accessories');
		expect(resolveBuySheetCategoryForFilter('shields')).toBe('Shields');
		expect(resolveBuySheetCategoryForFilter('category:Crossbows')).toBe('Crossbows');
	});
});
