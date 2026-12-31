import { describe, expect, it } from 'vitest';
import type { ClassOption } from '#lib/characters/types.js';
import {
	applyAddMulticlass,
	applyAdjustClassLevel,
	applyRemoveClass,
	applySelectClassTalentTree,
	applySelectStartingClass,
	applySetMulticlassStartingTechnick,
	applyToggleClassTalent,
	applyTotalLevel,
	normalizeBuildClasses
} from './classAllocation.js';

const RANGER = { id: 2, name: 'Ranger' };
const MAGE = { id: 3, name: 'Mage' };

describe('classAllocation', () => {
	it('normalizes legacy single-class fields when classes array is empty', () => {
		const normalized = normalizeBuildClasses({
			classes: [],
			class_id: 1,
			class_name: 'Rogue',
			level: 3
		});
		expect(normalized).toEqual([
			{ class_id: 1, class_name: 'Rogue', level: 3, starting_technick_choice: null }
		]);
	});

	it('adjusts class levels up and down while respecting min 1 and max 20 total', () => {
		const base = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 2, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 1, starting_technick_choice: 'Track' }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 3
		};

		const raised = applyAdjustClassLevel(base, 1, 1);
		expect(raised?.level).toBe(4);
		expect(raised?.classes[1].level).toBe(2);

		const lowered = applyAdjustClassLevel(base, 0, -1);
		expect(lowered?.level).toBe(2);
		expect(lowered?.classes[0].level).toBe(1);

		// Cannot reduce below level 1
		expect(applyAdjustClassLevel(base, 1, -1)).toBeNull();

		// Cannot exceed level 20 total
		const maxed = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 19, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 1, starting_technick_choice: null }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 20
		};
		expect(applyAdjustClassLevel(maxed, 1, 1)).toBeNull();
	});

	it('removes a multiclass cleanly and recalculates total level', () => {
		const base = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 3, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 2, starting_technick_choice: 'Track' }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 5
		};

		const next = applyRemoveClass(base, 1);
		expect(next).toEqual({
			classes: [{ class_id: 1, class_name: 'Rogue', level: 3, starting_technick_choice: null }],
			class_id: 1,
			class_name: 'Rogue',
			level: 3
		});
	});

	it('removes the primary class and promotes the next multiclass to primary', () => {
		const base = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 3, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 2, starting_technick_choice: 'Track' },
				{ class_id: 3, class_name: 'Mage', level: 1, starting_technick_choice: 'Arcane Study' }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 6
		};

		const next = applyRemoveClass(base, 0);
		expect(next).toEqual({
			classes: [
				{ class_id: 2, class_name: 'Ranger', level: 2, starting_technick_choice: null },
				{ class_id: 3, class_name: 'Mage', level: 1, starting_technick_choice: 'Arcane Study' }
			],
			class_id: 2,
			class_name: 'Ranger',
			level: 3
		});
	});

	it('allows removing the sole active class and resets to unselected level 1', () => {
		const base = {
			classes: [{ class_id: 1, class_name: 'Rogue', level: 4, starting_technick_choice: null }],
			class_id: 1,
			class_name: 'Rogue',
			level: 4
		};

		const next = applyRemoveClass(base, 0);
		expect(next).toEqual({
			classes: [],
			class_id: null,
			class_name: null,
			level: 1
		});
	});

	it('adds a multiclass, borrowing a level when at level 20', () => {
		const base = {
			classes: [{ class_id: 1, class_name: 'Rogue', level: 20, starting_technick_choice: null }],
			class_id: 1,
			class_name: 'Rogue',
			level: 20
		};

		const next = applyAddMulticlass(base, RANGER);
		expect(next?.level).toBe(20);
		expect(next?.classes).toEqual([
			{ class_id: 1, class_name: 'Rogue', level: 19, starting_technick_choice: null },
			{ class_id: 2, class_name: 'Ranger', level: 1, starting_technick_choice: null }
		]);
	});

	it('promotes an existing multiclass when selected as starting class', () => {
		const base = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 2, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 1, starting_technick_choice: 'Track' }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 3
		};

		const next = applySelectStartingClass(base, RANGER);
		expect(next.class_id).toBe(2);
		expect(next.classes[0]).toEqual({
			class_id: 2,
			class_name: 'Ranger',
			level: 1,
			starting_technick_choice: null
		});
		expect(next.classes[1].class_name).toBe('Rogue');
	});

	it('updates multiclass starting technick and total level safely', () => {
		const base = {
			classes: [
				{ class_id: 1, class_name: 'Rogue', level: 2, starting_technick_choice: null },
				{ class_id: 3, class_name: 'Mage', level: 2, starting_technick_choice: null }
			],
			class_id: 1,
			class_name: 'Rogue',
			level: 4
		};

		const updatedTechs = applySetMulticlassStartingTechnick(base, 1, 'Arcane Study');
		expect(updatedTechs?.[1].starting_technick_choice).toBe('Arcane Study');
		expect(applySetMulticlassStartingTechnick(base, 0, 'Arcane Study')).toBeNull();

		const reducedTotal = applyTotalLevel(base, 2);
		expect(reducedTotal?.level).toBe(2);
		expect(reducedTotal?.classes.map((c) => c.level)).toEqual([1, 1]);
	});

	it('initializes primary class when adding to empty build', () => {
		const empty = { classes: [], class_id: null, class_name: null, level: 3 };
		const next = applyAddMulticlass(empty, MAGE);
		expect(next).toEqual({
			classes: [{ class_id: 3, class_name: 'Mage', level: 3, starting_technick_choice: null }],
			class_id: 3,
			class_name: 'Mage',
			level: 3
		});
	});

	it('enforces 1 talent tree per class and allows switching trees without affecting multiclass trees', () => {
		const catalog: ClassOption[] = [
			{
				id: 3,
				source_id: 'core',
				name: 'Mage',
				talent_trees: [
					{
						name: 'Elementalist',
						talents: [
							{ name: 'Fire Mastery', description: '' },
							{ name: 'Frost Nova', description: '' }
						]
					},
					{
						name: 'Stargazer',
						is_supplemental: true,
						source_name: 'Atlas & Gazetteer',
						talents: [{ name: 'Astral Omen', description: '' }]
					}
				]
			},
			{
				id: 2,
				source_id: 'core',
				name: 'Ranger',
				talent_trees: [
					{
						name: 'Mariner',
						is_supplemental: true,
						talents: [{ name: 'Sea Legs', description: '' }]
					}
				]
			}
		];

		const base = {
			classes: [
				{ class_id: 3, class_name: 'Mage', level: 3, starting_technick_choice: null },
				{ class_id: 2, class_name: 'Ranger', level: 1, starting_technick_choice: null }
			],
			class_id: 3,
			class_name: 'Mage',
			level: 4,
			talents: [] as string[]
		};

		// Picking first Mage talent locks Mage to Elementalist
		const step1 = applyToggleClassTalent(
			base,
			catalog,
			{ classId: 3 },
			'Elementalist',
			'Fire Mastery'
		);
		expect(step1).not.toBeNull();
		expect(step1!.talents).toEqual(['Fire Mastery']);
		expect(step1!.classes[0].talent_tree).toBe('Elementalist');

		// Picking a talent from another Mage tree while locked is rejected
		const blocked = applyToggleClassTalent(
			{ ...base, classes: step1!.classes, talents: step1!.talents },
			catalog,
			{ classId: 3 },
			'Stargazer',
			'Astral Omen'
		);
		expect(blocked).toBeNull();

		// Picking a Ranger talent independently works (1 tree per class)
		const step2 = applyToggleClassTalent(
			{ ...base, classes: step1!.classes, talents: step1!.talents },
			catalog,
			{ classId: 2 },
			'Mariner',
			'Sea Legs'
		);
		expect(step2).not.toBeNull();
		expect(step2!.talents).toEqual(['Fire Mastery', 'Sea Legs']);
		expect(step2!.classes[1].talent_tree).toBe('Mariner');

		// Switching Mage's tree to Stargazer clears Fire Mastery but keeps Ranger's Sea Legs
		const switched = applySelectClassTalentTree(
			{ ...base, classes: step2!.classes, talents: step2!.talents },
			catalog,
			{ classId: 3 },
			'Stargazer'
		);
		expect(switched).not.toBeNull();
		expect(switched!.classes[0].talent_tree).toBe('Stargazer');
		expect(switched!.classes[1].talent_tree).toBe('Mariner');
		expect(switched!.talents).toEqual(['Sea Legs']);
		expect(switched!.clearedTalents).toEqual(['Fire Mastery']);

		// Removing the sole selected talent unlocks the class tree
		const unlocked = applyToggleClassTalent(
			{ ...base, classes: switched!.classes, talents: switched!.talents },
			catalog,
			{ classId: 2 },
			'Mariner',
			'Sea Legs'
		);
		expect(unlocked!.talents).toEqual([]);
		expect(unlocked!.classes[1].talent_tree).toBeNull();
	});
});
