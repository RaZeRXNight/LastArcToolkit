import {
	ACCESSORY_SLOT_COUNT,
	WEAPON_CATEGORIES,
	classifyShieldForWielder,
	getShieldHandsRequired,
	getWeaponHandsRequired
} from './calculator.js';
import type { CharacterEquipmentItem } from './types.js';

export type EquipmentSlotGroup = 'armour' | 'hands' | 'accessory' | 'tome' | 'other';

export interface OccupiedSlotChoice {
	/** Unique key for this slot replacement choice. */
	id: string;
	/** Indices in `equipment[]` that will be unequipped when this choice is confirmed. */
	replaceIndices: number[];
	/** Human-readable slot label (e.g. "Primary Hand", "Off-Hand", "Both Hands", "Armour", "Accessory 1"). */
	slotLabel: string;
	/** Items currently occupying this slot choice. */
	items: CharacterEquipmentItem[];
	/** Compact stat summary for quick comparison. */
	summary: string;
}

export interface EquipSlotConflict {
	targetIndex: number;
	targetItem: CharacterEquipmentItem;
	slotGroup: Exclude<EquipmentSlotGroup, 'other'>;
	slotGroupLabel: string;
	reason: string;
	choices: OccupiedSlotChoice[];
}

export function isArmourCategory(category: string | null | undefined): boolean {
	const catLow = (category ?? '').trim().toLowerCase();
	return catLow.includes('armour') || catLow.includes('armor');
}

export function isShieldCategory(category: string | null | undefined): boolean {
	const catLow = (category ?? '').trim().toLowerCase();
	return catLow.includes('shield');
}

export function isWeaponCategory(category: string | null | undefined): boolean {
	const catLow = (category ?? '').trim().toLowerCase();
	return WEAPON_CATEGORIES.has(catLow);
}

export function isAccessoryCategory(category: string | null | undefined): boolean {
	const catLow = (category ?? '').trim().toLowerCase();
	return catLow === 'accessories' || catLow === 'accessory';
}

export function isTomeCategory(category: string | null | undefined): boolean {
	const catLow = (category ?? '').trim().toLowerCase();
	return catLow === 'tomes' || catLow === 'tome';
}

export function getEquipmentSlotGroup(
	item: Pick<CharacterEquipmentItem, 'category'>
): EquipmentSlotGroup {
	if (isArmourCategory(item.category)) return 'armour';
	if (isShieldCategory(item.category) || isWeaponCategory(item.category)) return 'hands';
	if (isAccessoryCategory(item.category)) return 'accessory';
	if (isTomeCategory(item.category)) return 'tome';
	return 'other';
}

export function summarizeEquipmentItem(
	item: CharacterEquipmentItem,
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): string {
	const parts: string[] = [];
	if (item.category) parts.push(item.category);
	if (isWeaponCategory(item.category)) {
		const hands = getWeaponHandsRequired(item, wielderSize, wielderStr);
		parts.push(hands === 2 ? '2H' : '1H');
		if (item.damage) {
			parts.push(`${item.damage}${item.damage_type ? ` ${item.damage_type}` : ''}`);
		}
	} else if (isShieldCategory(item.category)) {
		const shieldClass = classifyShieldForWielder(item, wielderSize, wielderStr);
		parts.push(shieldClass.size_label);
		parts.push(shieldClass.hands_required === 2 ? '2H' : '1H');
		parts.push(shieldClass.bulk_label);
		if (item.attack_bonus && item.attack_bonus.trim() !== '-') {
			parts.push(`${item.attack_bonus} Atk`);
		}
	} else if (isArmourCategory(item.category)) {
		if (item.reflex_bonus) parts.push(`+${item.reflex_bonus} Ref`);
		if (item.damage_reduction) parts.push(`DR ${item.damage_reduction}`);
	} else if (isTomeCategory(item.category)) {
		if (item.fields_of_study) parts.push(item.fields_of_study);
	} else if (item.effect) {
		parts.push(item.effect);
	}
	return parts.join(' · ');
}

interface OccupiedHandEntry {
	index: number;
	item: CharacterEquipmentItem;
	kind: 'weapon' | 'shield';
	hands: 1 | 2;
	slotLabel: string;
}

function collectOccupiedHands(
	equipment: readonly CharacterEquipmentItem[],
	wielderSize: string | null | undefined,
	wielderStr: number = 10
): OccupiedHandEntry[] {
	const weaponEntries: OccupiedHandEntry[] = [];
	const shieldEntries: OccupiedHandEntry[] = [];

	equipment.forEach((item, index) => {
		if (!item.equipped) return;
		if (isWeaponCategory(item.category)) {
			const hands = getWeaponHandsRequired(item, wielderSize, wielderStr);
			const slotLabel =
				hands === 2 ? 'Two-Handed' : weaponEntries.length === 0 ? 'Primary Hand' : 'Off-Hand';
			weaponEntries.push({ index, item, kind: 'weapon', hands, slotLabel });
		} else if (isShieldCategory(item.category)) {
			const hands = getShieldHandsRequired(item, wielderSize, wielderStr);
			shieldEntries.push({
				index,
				item,
				kind: 'shield',
				hands,
				slotLabel: hands === 2 ? 'Two-Handed' : 'Off-Hand'
			});
		}
	});

	for (const shd of shieldEntries) {
		if (shd.hands === 2) {
			shd.slotLabel = 'Two-Handed';
		} else {
			shd.slotLabel = weaponEntries.length === 0 ? 'Primary Hand' : 'Off-Hand';
		}
	}

	return [...weaponEntries, ...shieldEntries];
}

/**
 * Inspect whether equipping `equipment[targetIndex]` has an available slot or requires
 * replacing one or more currently equipped items.
 *
 * Returns `null` when the item is being unequipped or has an open slot available.
 */
export function detectEquipSlotConflict(
	equipment: readonly CharacterEquipmentItem[],
	targetIndex: number,
	wielderSize: string | null | undefined = 'Medium',
	wielderStr: number = 10
): EquipSlotConflict | null {
	const targetItem = equipment[targetIndex];
	if (!targetItem || targetItem.equipped) {
		return null;
	}

	const slotGroup = getEquipmentSlotGroup(targetItem);
	if (slotGroup === 'other') {
		return null;
	}

	if (slotGroup === 'armour') {
		const equippedArmour = equipment
			.map((item, index) => ({ item, index }))
			.filter(({ item }) => item.equipped && isArmourCategory(item.category));
		if (equippedArmour.length === 0) return null;

		return {
			targetIndex,
			targetItem,
			slotGroup: 'armour',
			slotGroupLabel: 'Armour Slot',
			reason: `Your Armour slot is already occupied. Equipping ${targetItem.name} will replace your current armour.`,
			choices: [
				{
					id: `armour:${equippedArmour.map((e) => e.index).join(',')}`,
					replaceIndices: equippedArmour.map((e) => e.index),
					slotLabel: 'Armour',
					items: equippedArmour.map((e) => e.item),
					summary: equippedArmour
						.map((e) => summarizeEquipmentItem(e.item, wielderSize))
						.join(' / ')
				}
			]
		};
	}

	if (slotGroup === 'tome') {
		const equippedTomes = equipment
			.map((item, index) => ({ item, index }))
			.filter(({ item }) => item.equipped && isTomeCategory(item.category));
		if (equippedTomes.length === 0) return null;

		return {
			targetIndex,
			targetItem,
			slotGroup: 'tome',
			slotGroupLabel: 'Tome Slot',
			reason: `Your Tome slot is already occupied. Equipping ${targetItem.name} will replace your current tome.`,
			choices:
				equippedTomes.length === 1
					? [
							{
								id: `tome:${equippedTomes[0].index}`,
								replaceIndices: [equippedTomes[0].index],
								slotLabel: 'Tome',
								items: [equippedTomes[0].item],
								summary: summarizeEquipmentItem(equippedTomes[0].item, wielderSize)
							}
						]
					: [
							{
								id: `tome:all:${equippedTomes.map((e) => e.index).join(',')}`,
								replaceIndices: equippedTomes.map((e) => e.index),
								slotLabel: 'Tome',
								items: equippedTomes.map((e) => e.item),
								summary: equippedTomes
									.map((e) => summarizeEquipmentItem(e.item, wielderSize))
									.join(' / ')
							}
						]
		};
	}

	if (slotGroup === 'accessory') {
		const equippedAccessories = equipment
			.map((item, index) => ({ item, index }))
			.filter(({ item }) => item.equipped && isAccessoryCategory(item.category));

		if (equippedAccessories.length < ACCESSORY_SLOT_COUNT) {
			return null;
		}

		return {
			targetIndex,
			targetItem,
			slotGroup: 'accessory',
			slotGroupLabel: 'Accessory Slots',
			reason: `All ${ACCESSORY_SLOT_COUNT} Accessory slots are full. Choose which equipped accessory to replace with ${targetItem.name}.`,
			choices: equippedAccessories.map(({ item, index }, slotIdx) => ({
				id: `accessory:${index}`,
				replaceIndices: [index],
				slotLabel: `Accessory ${slotIdx + 1}`,
				items: [item],
				summary: summarizeEquipmentItem(item, wielderSize)
			}))
		};
	}

	// Hands (Weapons & Shields share 2 hands; max 1 shield at a time)
	const occupiedHands = collectOccupiedHands(equipment, wielderSize, wielderStr);
	const handsUsed = occupiedHands.reduce((sum, entry) => sum + entry.hands, 0);
	const freeHands = Math.max(0, 2 - handsUsed);

	if (isShieldCategory(targetItem.category)) {
		const neededHands = getShieldHandsRequired(targetItem, wielderSize, wielderStr);
		const existingShields = occupiedHands.filter((entry) => entry.kind === 'shield');

		if (neededHands === 2 && occupiedHands.length > 0) {
			return {
				targetIndex,
				targetItem,
				slotGroup: 'hands',
				slotGroupLabel: 'Hand Slots (Heavy Shield · 2H)',
				reason: `${targetItem.name} is a Heavy Shield requiring both hands (15 Str needed for 1-Handed). Equipping it will unequip your currently held ${occupiedHands.length === 1 ? 'item' : 'items'}.`,
				choices: [
					{
						id: `hands:both:${occupiedHands.map((e) => e.index).join(',')}`,
						replaceIndices: occupiedHands.map((e) => e.index),
						slotLabel: occupiedHands.length === 1 ? occupiedHands[0].slotLabel : 'Both Hands',
						items: occupiedHands.map((e) => e.item),
						summary: occupiedHands
							.map((e) => summarizeEquipmentItem(e.item, wielderSize, wielderStr))
							.join(' / ')
					}
				]
			};
		}

		if (existingShields.length > 0) {
			return {
				targetIndex,
				targetItem,
				slotGroup: 'hands',
				slotGroupLabel: 'Shield / Hand Slot',
				reason: `You already have a shield equipped. Equipping ${targetItem.name} will replace your current shield.`,
				choices: [
					{
						id: `shield:${existingShields.map((e) => e.index).join(',')}`,
						replaceIndices: existingShields.map((e) => e.index),
						slotLabel: existingShields[0].slotLabel,
						items: existingShields.map((e) => e.item),
						summary: existingShields
							.map((e) => summarizeEquipmentItem(e.item, wielderSize, wielderStr))
							.join(' / ')
					}
				]
			};
		}

		if (freeHands >= neededHands) return null;

		const singleSlotChoices: OccupiedSlotChoice[] = occupiedHands
			.filter((entry) => handsUsed - entry.hands <= 1)
			.map((entry) => ({
				id: `hand:${entry.index}`,
				replaceIndices: [entry.index],
				slotLabel: entry.slotLabel,
				items: [entry.item],
				summary: summarizeEquipmentItem(entry.item, wielderSize, wielderStr)
			}));

		const choices =
			singleSlotChoices.length > 0
				? singleSlotChoices
				: [
						{
							id: `hands:all:${occupiedHands.map((e) => e.index).join(',')}`,
							replaceIndices: occupiedHands.map((e) => e.index),
							slotLabel: 'Both Hands',
							items: occupiedHands.map((e) => e.item),
							summary: occupiedHands
								.map((e) => summarizeEquipmentItem(e.item, wielderSize, wielderStr))
								.join(' / ')
						}
					];

		return {
			targetIndex,
			targetItem,
			slotGroup: 'hands',
			slotGroupLabel: 'Hand Slots',
			reason:
				choices.length > 1
					? `Both hands are occupied. Choose which hand slot to replace with ${targetItem.name}.`
					: `Both hands are occupied. Equipping ${targetItem.name} requires unequipping your current held gear.`,
			choices
		};
	}

	// Target is a Weapon (1H or 2H)
	const neededHands = getWeaponHandsRequired(targetItem, wielderSize, wielderStr);
	if (freeHands >= neededHands) {
		return null;
	}

	if (neededHands === 2) {
		return {
			targetIndex,
			targetItem,
			slotGroup: 'hands',
			slotGroupLabel: 'Hand Slots (Two-Handed)',
			reason: `${targetItem.name} requires both hands. Equipping it will unequip your currently held ${occupiedHands.length === 1 ? 'item' : 'items'}.`,
			choices: [
				{
					id: `hands:both:${occupiedHands.map((e) => e.index).join(',')}`,
					replaceIndices: occupiedHands.map((e) => e.index),
					slotLabel: occupiedHands.length === 1 ? occupiedHands[0].slotLabel : 'Both Hands',
					items: occupiedHands.map((e) => e.item),
					summary: occupiedHands
						.map((e) => summarizeEquipmentItem(e.item, wielderSize, wielderStr))
						.join(' / ')
				}
			]
		};
	}

	// 1H weapon with 0 free hands
	const singleSlotChoices: OccupiedSlotChoice[] = occupiedHands
		.filter((entry) => handsUsed - entry.hands <= 1)
		.map((entry) => ({
			id: `hand:${entry.index}`,
			replaceIndices: [entry.index],
			slotLabel: entry.slotLabel,
			items: [entry.item],
			summary: summarizeEquipmentItem(entry.item, wielderSize, wielderStr)
		}));

	const choices =
		singleSlotChoices.length > 0
			? singleSlotChoices
			: [
					{
						id: `hands:all:${occupiedHands.map((e) => e.index).join(',')}`,
						replaceIndices: occupiedHands.map((e) => e.index),
						slotLabel: 'Both Hands',
						items: occupiedHands.map((e) => e.item),
						summary: occupiedHands
							.map((e) => summarizeEquipmentItem(e.item, wielderSize, wielderStr))
							.join(' / ')
					}
				];

	return {
		targetIndex,
		targetItem,
		slotGroup: 'hands',
		slotGroupLabel: 'Hand Slots',
		reason:
			choices.length > 1
				? `Both hands are occupied. Choose which hand slot to replace with ${targetItem.name}.`
				: `Both hands are occupied. Equipping ${targetItem.name} will replace your currently held gear.`,
		choices
	};
}

/**
 * Return a new equipment array with `replaceIndices` unequipped and `targetIndex` equipped.
 */
export function applyEquipWithReplacement(
	equipment: readonly CharacterEquipmentItem[],
	targetIndex: number,
	replaceIndices: readonly number[]
): CharacterEquipmentItem[] {
	const replaceSet = new Set(replaceIndices);
	return equipment.map((item, idx) => {
		if (idx === targetIndex) {
			return { ...item, equipped: true };
		}
		if (replaceSet.has(idx)) {
			return { ...item, equipped: false };
		}
		return item;
	});
}
