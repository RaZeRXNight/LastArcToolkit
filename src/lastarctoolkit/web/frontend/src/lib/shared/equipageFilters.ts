import {
	isAccessoryCategory,
	isArmourCategory,
	isShieldCategory,
	isTomeCategory,
	isWeaponCategory
} from '#lib/characters/equipSlots.js';
import type { CharacterEquipmentItem } from '#lib/characters/types.js';

export type EquipageSlotFilterKey =
	'all' | 'weapons' | 'armour' | 'shields' | 'tome' | 'accessory' | 'other';

export type EquipageTabFilter = EquipageSlotFilterKey | `category:${string}`;
export type EquipageEquippedFilter = 'all' | 'equipped' | 'unequipped';

export interface EquipageSlotFilterDef {
	id: EquipageSlotFilterKey;
	label: string;
	shortLabel: string;
}

export const EQUIPAGE_SLOT_FILTERS: readonly EquipageSlotFilterDef[] = [
	{ id: 'all', label: 'All Gear', shortLabel: 'All' },
	{ id: 'weapons', label: 'Weapons', shortLabel: 'Weapons' },
	{ id: 'armour', label: 'Armour', shortLabel: 'Armour' },
	{ id: 'shields', label: 'Shields', shortLabel: 'Shields' },
	{ id: 'tome', label: 'Tomes', shortLabel: 'Tomes' },
	{ id: 'accessory', label: 'Accessories', shortLabel: 'Accessories' },
	{ id: 'other', label: 'Other Gear', shortLabel: 'Other' }
] as const;

export interface IndexedEquipmentItem {
	item: CharacterEquipmentItem;
	index: number;
}

export function classifyEquipageFilterGroup(
	item: Pick<CharacterEquipmentItem, 'category'>
): Exclude<EquipageSlotFilterKey, 'all'> {
	if (isWeaponCategory(item.category)) return 'weapons';
	if (isArmourCategory(item.category)) return 'armour';
	if (isShieldCategory(item.category)) return 'shields';
	if (isTomeCategory(item.category)) return 'tome';
	if (isAccessoryCategory(item.category)) return 'accessory';
	return 'other';
}

export function matchesEquipageFilter(
	item: Pick<CharacterEquipmentItem, 'category'>,
	filter: EquipageTabFilter
): boolean {
	if (filter === 'all') return true;
	if (filter.startsWith('category:')) {
		const targetCat = filter.slice('category:'.length).trim().toLowerCase();
		return (item.category ?? '').trim().toLowerCase() === targetCat;
	}
	return classifyEquipageFilterGroup(item) === filter;
}

export function matchesEquipageSearch(item: CharacterEquipmentItem, searchQuery: string): boolean {
	const q = searchQuery.trim().toLowerCase();
	if (!q) return true;
	const haystack = [
		item.name,
		item.category,
		item.description,
		item.effect,
		item.slot,
		item.fields_of_study,
		item.damage,
		item.damage_type,
		item.size,
		item.availability
	]
		.filter((part): part is string => Boolean(part && part.trim()))
		.join(' ')
		.toLowerCase();
	return haystack.includes(q);
}

export function filterCharacterEquipment(
	items: readonly CharacterEquipmentItem[],
	params: {
		filter?: EquipageTabFilter;
		searchQuery?: string;
		equippedFilter?: EquipageEquippedFilter;
	} = {}
): IndexedEquipmentItem[] {
	const filter = params.filter ?? 'all';
	const searchQuery = params.searchQuery ?? '';
	const equippedFilter = params.equippedFilter ?? 'all';

	const results: IndexedEquipmentItem[] = [];
	for (let index = 0; index < items.length; index += 1) {
		const item = items[index];
		if (!matchesEquipageFilter(item, filter)) continue;
		if (equippedFilter === 'equipped' && !item.equipped) continue;
		if (equippedFilter === 'unequipped' && item.equipped) continue;
		if (!matchesEquipageSearch(item, searchQuery)) continue;
		results.push({ item, index });
	}
	return results;
}

export function countEquipmentBySlotFilter(
	items: readonly CharacterEquipmentItem[]
): Record<EquipageSlotFilterKey, number> {
	const counts: Record<EquipageSlotFilterKey, number> = {
		all: items.length,
		weapons: 0,
		armour: 0,
		shields: 0,
		tome: 0,
		accessory: 0,
		other: 0
	};
	for (const item of items) {
		counts[classifyEquipageFilterGroup(item)] += 1;
	}
	return counts;
}

export function getEquipageFilterLabel(filter: EquipageTabFilter): string {
	if (filter.startsWith('category:')) {
		return filter.slice('category:'.length);
	}
	return EQUIPAGE_SLOT_FILTERS.find((f) => f.id === filter)?.label ?? 'All Gear';
}

/**
 * Resolve a pre-selected Compendium category filter for the Buy Equipment sheet
 * when opened from a filtered Equipage Tab view.
 */
export function resolveBuySheetCategoryForFilter(filter: EquipageTabFilter): string | null {
	if (filter === 'tome') return 'Tomes';
	if (filter === 'accessory') return 'Accessories';
	if (filter === 'shields') return 'Shields';
	if (filter === 'armour') return 'Armour';
	if (filter.startsWith('category:')) {
		const cat = filter.slice('category:'.length).trim();
		return cat || null;
	}
	return null;
}
