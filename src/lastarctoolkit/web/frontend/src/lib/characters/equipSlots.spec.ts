import { describe, expect, it } from 'vitest';
import { applyEquipWithReplacement, detectEquipSlotConflict } from './equipSlots.js';
import type { CharacterEquipmentItem } from './types.js';

function makeItem(
	overrides: Partial<CharacterEquipmentItem> & { name: string; category: string }
): CharacterEquipmentItem {
	return {
		cost_value: 0,
		bulk_value: 1,
		quantity: 1,
		equipped: false,
		...overrides
	};
}

describe('Equipment slot conflict detection and replacement', () => {
	it('returns null when equipping into open slots or unequipping an item', () => {
		const equipment = [
			makeItem({ name: 'Longsword', category: 'Swords', size: 'Medium', equipped: true }),
			makeItem({ name: 'Dagger', category: 'Knives', size: 'Tiny', equipped: false }),
			makeItem({ name: 'Chain Shirt', category: 'Light Armour', equipped: false }),
			makeItem({ name: 'Ruby Ring', category: 'Accessories', equipped: false }),
			makeItem({ name: 'Tome of Fire', category: 'Tomes', equipped: false }),
			makeItem({ name: 'Potion', category: 'Potions', equipped: false })
		];

		// Already equipped (unequip) -> no conflict
		expect(detectEquipSlotConflict(equipment, 0)).toBeNull();
		// 1 hand still free -> equipping 1H Dagger has no conflict
		expect(detectEquipSlotConflict(equipment, 1)).toBeNull();
		// Armour, Accessory, Tome, Other all open -> no conflict
		expect(detectEquipSlotConflict(equipment, 2)).toBeNull();
		expect(detectEquipSlotConflict(equipment, 3)).toBeNull();
		expect(detectEquipSlotConflict(equipment, 4)).toBeNull();
		expect(detectEquipSlotConflict(equipment, 5)).toBeNull();
	});

	it('prompts to choose between Primary Hand and Off-Hand when equipping a 1H weapon with both hands full', () => {
		const equipment = [
			makeItem({ name: 'Longsword', category: 'Swords', size: 'Medium', equipped: true }),
			makeItem({ name: 'Iron Buckler', category: 'Shields', equipped: true }),
			makeItem({ name: 'Handaxe', category: 'Axes', size: 'Medium', equipped: false })
		];

		const conflict = detectEquipSlotConflict(equipment, 2);
		expect(conflict).not.toBeNull();
		expect(conflict?.slotGroup).toBe('hands');
		expect(conflict?.choices.map((c) => c.slotLabel)).toEqual(['Primary Hand', 'Off-Hand']);
		expect(conflict?.choices[0].replaceIndices).toEqual([0]);
		expect(conflict?.choices[1].replaceIndices).toEqual([1]);

		const replaced = applyEquipWithReplacement(equipment, 2, conflict!.choices[1].replaceIndices);
		expect(replaced.map((e) => e.equipped)).toEqual([true, false, true]);
	});

	it('requires replacing both hands when equipping a 2-handed weapon while hands are occupied', () => {
		const equipment = [
			makeItem({ name: 'Longsword', category: 'Swords', size: 'Medium', equipped: true }),
			makeItem({ name: 'Iron Buckler', category: 'Shields', equipped: true }),
			makeItem({ name: 'Halberd', category: 'Polearms', size: 'Large', equipped: false })
		];

		const conflict = detectEquipSlotConflict(equipment, 2);
		expect(conflict).not.toBeNull();
		expect(conflict?.choices).toHaveLength(1);
		expect(conflict?.choices[0].slotLabel).toBe('Both Hands');
		expect(conflict?.choices[0].replaceIndices).toEqual([0, 1]);

		const replaced = applyEquipWithReplacement(equipment, 2, conflict!.choices[0].replaceIndices);
		expect(replaced.map((e) => e.equipped)).toEqual([false, false, true]);
	});

	it('prompts to replace the existing shield even if the other hand is free', () => {
		const equipment = [
			makeItem({ name: 'Iron Buckler', category: 'Shields', equipped: true }),
			makeItem({ name: 'Tower Shield', category: 'Shields', equipped: false })
		];

		const conflict = detectEquipSlotConflict(equipment, 1);
		expect(conflict).not.toBeNull();
		expect(conflict?.choices).toHaveLength(1);
		expect(conflict?.choices[0].replaceIndices).toEqual([0]);
	});

	it('prompts to choose Accessory 1 or Accessory 2 when both accessory slots are full', () => {
		const equipment = [
			makeItem({ name: 'Ruby Ring', category: 'Accessories', equipped: true }),
			makeItem({ name: 'Hermes Sandals', category: 'Accessories', equipped: true }),
			makeItem({ name: 'Aegis Amulet', category: 'Accessories', equipped: false })
		];

		const conflict = detectEquipSlotConflict(equipment, 2);
		expect(conflict).not.toBeNull();
		expect(conflict?.slotGroup).toBe('accessory');
		expect(conflict?.choices.map((c) => c.slotLabel)).toEqual(['Accessory 1', 'Accessory 2']);
		expect(conflict?.choices[0].replaceIndices).toEqual([0]);
		expect(conflict?.choices[1].replaceIndices).toEqual([1]);

		const replaced = applyEquipWithReplacement(equipment, 2, conflict!.choices[0].replaceIndices);
		expect(replaced.map((e) => e.equipped)).toEqual([false, true, true]);
	});

	it('prompts to replace Armour and Tome when their single slots are occupied', () => {
		const equipment = [
			makeItem({ name: 'Chain Shirt', category: 'Light Armour', equipped: true }),
			makeItem({ name: 'Plate Mail', category: 'Heavy Armour', equipped: false }),
			makeItem({ name: 'Tome of Fire', category: 'Tomes', equipped: true }),
			makeItem({ name: 'Tome of Ice', category: 'Tomes', equipped: false })
		];

		const armourConflict = detectEquipSlotConflict(equipment, 1);
		expect(armourConflict?.slotGroup).toBe('armour');
		expect(armourConflict?.choices[0].replaceIndices).toEqual([0]);

		const tomeConflict = detectEquipSlotConflict(equipment, 3);
		expect(tomeConflict?.slotGroup).toBe('tome');
		expect(tomeConflict?.choices[0].replaceIndices).toEqual([2]);
	});

	it('never conflicts for Other Equipment items even when many are equipped', () => {
		const equipment = [
			makeItem({ name: 'Potion', category: 'Potions', equipped: true }),
			makeItem({ name: 'Elixir', category: 'Potions', equipped: true }),
			makeItem({ name: 'Gilded Volto', category: 'Masks', equipped: false })
		];

		expect(detectEquipSlotConflict(equipment, 2)).toBeNull();
	});

	it('treats Heavy Shields as 2-handed below 15 Str and 1-handed at 15+ Str', () => {
		const equipment = [
			makeItem({ name: 'Longsword', category: 'Swords', size: 'Medium', equipped: true }),
			makeItem({ name: 'War-Door', category: 'Shields', size: 'Large', equipped: false })
		];

		// STR 14: Heavy Shield needs both hands -> conflicts with Longsword
		const lowStrConflict = detectEquipSlotConflict(equipment, 1, 'Medium', 14);
		expect(lowStrConflict).not.toBeNull();
		expect(lowStrConflict?.choices[0].replaceIndices).toEqual([0]);

		// STR 15: Heavy Shield can be wielded 1-handed -> fits cleanly in off-hand
		expect(detectEquipSlotConflict(equipment, 1, 'Medium', 15)).toBeNull();
	});

	it('treats Larger weapons & crossbows as 1-handed at 15+ Str while keeping Bows 2-handed', () => {
		const swordAndLargeBlade = [
			makeItem({ name: 'Heater Shield', category: 'Shields', size: 'Medium', equipped: true }),
			makeItem({ name: 'Greatsword', category: 'Swords', size: 'Large', equipped: false })
		];
		// STR 14: Large Greatsword needs both hands -> conflicts with equipped shield
		expect(detectEquipSlotConflict(swordAndLargeBlade, 1, 'Medium', 14)).not.toBeNull();
		// STR 15: Large Greatsword can be wielded 1-handed -> fits alongside shield
		expect(detectEquipSlotConflict(swordAndLargeBlade, 1, 'Medium', 15)).toBeNull();

		const shieldAndLargeXbow = [
			makeItem({ name: 'Heater Shield', category: 'Shields', size: 'Medium', equipped: true }),
			makeItem({ name: 'Arbalest', category: 'Crossbows', size: 'Large', equipped: false })
		];
		expect(detectEquipSlotConflict(shieldAndLargeXbow, 1, 'Medium', 14)).not.toBeNull();
		expect(detectEquipSlotConflict(shieldAndLargeXbow, 1, 'Medium', 15)).toBeNull();

		// Bows remain strictly 2-handed even at STR 18
		const shieldAndBow = [
			makeItem({ name: 'Heater Shield', category: 'Shields', size: 'Medium', equipped: true }),
			makeItem({ name: 'Shortbow', category: 'Bows', size: 'Small', equipped: false })
		];
		expect(detectEquipSlotConflict(shieldAndBow, 1, 'Medium', 18)).not.toBeNull();
	});
});
