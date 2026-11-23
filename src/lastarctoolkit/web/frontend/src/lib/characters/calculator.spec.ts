import { describe, expect, it } from 'vitest';
import {
	calculateAttributeModifier,
	calculateCharacterSheet,
	calculateHeroPoints,
	calculatePointBuyCost,
	evaluatePrerequisites,
	rollAttributePairs,
	stepDownInitDie,
	validateStandardArray
} from './calculator.js';
import type { ClassOption, RaceOption } from './types.js';

describe('Last Arc Character Calculator', () => {
	it('computes attribute modifiers matching the Last Arc rulebook table', () => {
		expect(calculateAttributeModifier(1)).toBe(-5);
		expect(calculateAttributeModifier(2)).toBe(-4);
		expect(calculateAttributeModifier(3)).toBe(-4);
		expect(calculateAttributeModifier(6)).toBe(-2);
		expect(calculateAttributeModifier(7)).toBe(-2);
		expect(calculateAttributeModifier(8)).toBe(-1);
		expect(calculateAttributeModifier(9)).toBe(-1);
		expect(calculateAttributeModifier(10)).toBe(0);
		expect(calculateAttributeModifier(11)).toBe(0);
		expect(calculateAttributeModifier(12)).toBe(1);
		expect(calculateAttributeModifier(13)).toBe(1);
		expect(calculateAttributeModifier(14)).toBe(2);
		expect(calculateAttributeModifier(16)).toBe(3);
		expect(calculateAttributeModifier(18)).toBe(4);
		expect(calculateAttributeModifier(20)).toBe(5);
		expect(calculateAttributeModifier(22)).toBe(6);
	});

	it('generates balanced 2d6 attribute pairs (b+6 and 19-b)', () => {
		const rolled = rollAttributePairs([2, 6, 10]);
		expect(rolled.base_rolls).toEqual([2, 6, 10]);
		expect(rolled.scores).toEqual([8, 17, 12, 13, 16, 9]);
	});

	it('validates 35-point buy and standard array', () => {
		const pb = calculatePointBuyCost({
			str: 16,
			vit: 14,
			agi: 14,
			int: 10,
			mnd: 11,
			chr: 7
		});
		expect(pb.spent).toBe(35);
		expect(pb.remaining).toBe(0);
		expect(pb.is_valid).toBe(true);

		expect(
			validateStandardArray({
				str: 16,
				vit: 14,
				agi: 12,
				int: 10,
				mnd: 10,
				chr: 8
			})
		).toBe(true);
		expect(
			validateStandardArray({
				str: 16,
				vit: 14,
				agi: 12,
				int: 12,
				mnd: 10,
				chr: 8
			})
		).toBe(false);
	});

	it('calculates hero points and initiative die stepping', () => {
		expect(calculateHeroPoints(1)).toBe(1);
		expect(calculateHeroPoints(5)).toBe(1);
		expect(calculateHeroPoints(6)).toBe(2);
		expect(calculateHeroPoints(11)).toBe(3);
		expect(calculateHeroPoints(16)).toBe(4);
		expect(calculateHeroPoints(20)).toBe(4);
		expect(calculateHeroPoints(16, true)).toBe(5);

		expect(stepDownInitDie(12, 1)).toBe(10);
		expect(stepDownInitDie(6, 1)).toBe(4);
		expect(stepDownInitDie(4, 2)).toBe(3);
	});

	it('calculates a full character sheet with racial traits, class scaling, skills, and equipment', () => {
		const humanRace: RaceOption = {
			id: 1,
			source_id: 'book-1',
			name: 'Human',
			metadata: {
				attribute_adjustments: 'Add +2 to any one attribute.',
				attribute_caps: 'Str 20, Agi 20, Vit 20, Int 20, Mnd 20, Chr 20',
				speed: 'Human base speed is 6 squares.'
			},
			traits: [
				{ name: 'Medium Size', description: 'No size bonuses.' },
				{ name: 'Skilled', description: 'Select one additional trained skill at 1st level.' },
				{ name: 'Versatile', description: 'Gaining one bonus technick at 1st level.' },
				{ name: 'Known Languages', description: 'Common.' }
			]
		};

		const bardClass: ClassOption = {
			id: 1,
			source_id: 'book-1',
			name: 'Bard',
			hit_points:
				'Bards begin play at 1st level with a number of HP equal to 24+Vit modifier. At every level thereafter, bards gain HP equal to 5+Vit.',
			mana_points:
				'Bards begin play at 1st level with a number of mana points equal to 6+Mnd modifier. At every level thereafter, bards gain mana points equal to 2+Mnd.',
			defence_bonuses:
				'At 1st level, bards gain a +2 bonus to their Ref Defence and a +1 bonus to their Will Defence.',
			initiative: 'Bards have an initiative of 1d6.',
			starting_gold: 'A 1st level bard begins play with 750 gold pieces.',
			class_skills: {
				trained: '6+Int modifier',
				skills: [
					'Acrobatics',
					'Lore (taken individually)',
					'Perform (taken individually)',
					'Persuasion'
				]
			},
			starting_technicks: ['Armour Proficiency (light)', 'Bardic Study*']
		};

		const sheet = calculateCharacterSheet(
			{
				level: 4,
				attribute_method: 'standard_array',
				base_attributes: {
					chr: 16,
					agi: 14,
					int: 12,
					vit: 10,
					mnd: 10,
					str: 8
				},
				racial_attribute_choice: 'chr',
				level_attribute_increases: { '4': ['chr', 'int'] },
				trained_skills: [
					'Acrobatics',
					'Perform (Instrument)',
					'Persuasion',
					'Lore (Arcane)',
					'Lore (Social)'
				],
				focused_skills: ['Perform (Instrument)'],
				character_technicks: ['Improved Initiative', 'Skill Focus', 'Threshold Up'],
				class_bonus_technicks: ['Dodge', 'Skill Training'],
				talents: ['Educated', 'Tenuto'],
				equipment: [
					{
						name: 'Brigandine',
						category: 'Light Armour',
						cost: '300',
						cost_value: 300,
						availability: 'Common',
						reflex_bonus: '3',
						max_agility_bonus: '+3',
						armour_check_penalty: '-5',
						damage_reduction: '6',
						bulk: 'Takes up 1 bulk',
						bulk_value: 1,
						equipped: true,
						quantity: 1
					}
				]
			},
			{ race: humanRace, cls: bardClass }
		);

		expect(sheet.attributes.chr).toBe(19);
		expect(sheet.attribute_modifiers.chr).toBe(4);
		expect(sheet.attributes.int).toBe(13);
		expect(sheet.attribute_modifiers.int).toBe(1);
		expect(sheet.stats.max_hp).toBe(39);
		expect(sheet.stats.max_mp).toBe(12);
		expect(sheet.stats.defences.ref).toBe(21);
		expect(sheet.stats.defences.fort).toBe(14);
		expect(sheet.stats.defences.will).toBe(15);
		expect(sheet.stats.break_threshold).toBe(19);
		expect(sheet.stats.init_die).toBe('d4');
		expect(sheet.skills.slots_total).toBe(9);

		const performSkill = sheet.skills.list.find((s) => s.name === 'Perform (Instrument)');
		expect(performSkill?.modifier).toBe(16);

		const loreMystic = sheet.skills.list.find((s) => s.name === 'Lore (Mystic)');
		expect(loreMystic?.can_use).toBe(true);
		expect(loreMystic?.modifier).toBe(8);

		const prereqs = evaluatePrerequisites(
			['Int 13', 'Educated', 'Trained in any one Performance skill'],
			{
				level: sheet.level,
				finalAttributes: sheet.attributes,
				trainedSkills: sheet.skills.trained_skills,
				activeTechnicks: sheet.technicks.all,
				selectedTalents: sheet.talents.selected
			}
		);
		expect(prereqs.met).toBe(true);
	});
});
