import { describe, expect, it } from 'vitest';
import type { CharacterEquipmentItem } from '#lib/characters/types.js';
import {
	applyLearnRepertoireEntry,
	extractMagickSchoolFromScrollCategory,
	hasLearnedEntry,
	isLearnableScrollOrScore,
	isMagickScrollCategory,
	isOrchestralScoreCategory,
	resolveScrollOrScoreTarget
} from './scrollLinks.js';

function makeEquipment(overrides: Partial<CharacterEquipmentItem> = {}): CharacterEquipmentItem {
	return {
		name: 'Fireball',
		category: 'Red Magick Scrolls',
		cost: '200',
		cost_value: 200,
		bulk_value: 0,
		quantity: 1,
		equipped: false,
		description: 'Learn Fireball.',
		effect: 'Learn Fireball.',
		...overrides
	};
}

describe('scrollLinks', () => {
	it('identifies all Magick Scroll categories and Orchestral Scores', () => {
		for (const cat of [
			'Black Magick Scrolls',
			'Blue Magick Scrolls',
			'Green Magick Scrolls',
			'Red Magick Scrolls',
			'White Magick Scrolls',
			'Spell Scrolls'
		]) {
			expect(isMagickScrollCategory(cat)).toBe(true);
			expect(isOrchestralScoreCategory(cat)).toBe(false);
			expect(isLearnableScrollOrScore({ category: cat })).toBe(true);
		}

		expect(isOrchestralScoreCategory('Orchestral Scores')).toBe(true);
		expect(isMagickScrollCategory('Orchestral Scores')).toBe(false);
		expect(isLearnableScrollOrScore({ category: 'Orchestral Scores' })).toBe(true);

		expect(isLearnableScrollOrScore({ category: 'Swords' })).toBe(false);
		expect(isLearnableScrollOrScore({ category: 'Potions' })).toBe(false);
	});

	it('extracts school names from Magick Scroll categories', () => {
		expect(extractMagickSchoolFromScrollCategory('Black Magick Scrolls')).toBe('Black Magick');
		expect(extractMagickSchoolFromScrollCategory('White Magick Scrolls')).toBe('White Magick');
		expect(extractMagickSchoolFromScrollCategory('Orchestral Scores')).toBeUndefined();
	});

	it('resolves Magick Scroll and Orchestral Score targets from explicit fields, effect text, or name', () => {
		expect(
			resolveScrollOrScoreTarget({
				name: 'Aphasia',
				category: 'Black Magick Scrolls',
				description: 'Learn Aphasia.'
			})
		).toEqual({
			kind: 'magick',
			name: 'Aphasia',
			school: 'Black Magick'
		});

		expect(
			resolveScrollOrScoreTarget({
				name: 'Scroll of Haste',
				category: 'Blue Magick Scrolls',
				description: 'A shimmering blue parchment.'
			})
		).toEqual({
			kind: 'magick',
			name: 'Haste',
			school: 'Blue Magick'
		});

		expect(
			resolveScrollOrScoreTarget({
				name: 'Champion’s Virelai',
				category: 'Orchestral Scores',
				effect: 'Learn Champion’s Virelai.'
			})
		).toEqual({
			kind: 'performances',
			name: 'Champion’s Virelai'
		});

		expect(
			resolveScrollOrScoreTarget({
				name: 'Potion',
				category: 'Potions',
				description: 'Restores HP.'
			})
		).toBeNull();
	});

	it('checks learned entries case-insensitively', () => {
		expect(hasLearnedEntry(['Fireball', 'Cure'], 'fireball')).toBe(true);
		expect(hasLearnedEntry(['Fireball', 'Cure'], 'Haste')).toBe(false);
	});

	it('learns a spell regularly and decrements multi-quantity scroll inventory', () => {
		const equipment = [makeEquipment({ name: 'Fireball', quantity: 2 })];
		const res = applyLearnRepertoireEntry({
			entries: ['Ember'],
			newName: 'Fireball',
			equipment,
			consumeEquipmentIndex: 0
		});

		expect(res.added).toBe(true);
		expect(res.replacedName).toBeNull();
		expect(res.entries).toEqual(['Ember', 'Fireball']);
		expect(res.consumedItemName).toBe('Fireball');
		expect(res.remainingAfterUse).toBe(1);
		expect(res.equipment).toHaveLength(1);
		expect(res.equipment[0].quantity).toBe(1);
	});

	it('overrides an existing spell when over limit and removes last scroll copy', () => {
		const equipment = [makeEquipment({ name: 'Blizzard', quantity: 1 })];
		const res = applyLearnRepertoireEntry({
			entries: ['Ember', 'Shock'],
			newName: 'Blizzard',
			overrideName: 'Ember',
			equipment,
			consumeEquipmentIndex: 0
		});

		expect(res.added).toBe(true);
		expect(res.replacedName).toBe('Ember');
		expect(res.entries).toEqual(['Blizzard', 'Shock']);
		expect(res.consumedItemName).toBe('Blizzard');
		expect(res.remainingAfterUse).toBe(0);
		expect(res.equipment).toHaveLength(0);
	});

	it('supports learning directly without consuming inventory and ignores duplicates', () => {
		const equipment = [makeEquipment({ name: 'Fireball', quantity: 1 })];

		const direct = applyLearnRepertoireEntry({
			entries: [],
			newName: 'Beau Capriccio',
			equipment,
			consumeEquipmentIndex: null
		});
		expect(direct.added).toBe(true);
		expect(direct.entries).toEqual(['Beau Capriccio']);
		expect(direct.consumedItemName).toBeNull();
		expect(direct.equipment).toHaveLength(1);

		const dup = applyLearnRepertoireEntry({
			entries: ['Fireball'],
			newName: 'fireball',
			equipment,
			consumeEquipmentIndex: 0
		});
		expect(dup.added).toBe(false);
		expect(dup.entries).toEqual(['Fireball']);
		expect(dup.consumedItemName).toBeNull();
		expect(dup.equipment).toHaveLength(1);
	});
});
