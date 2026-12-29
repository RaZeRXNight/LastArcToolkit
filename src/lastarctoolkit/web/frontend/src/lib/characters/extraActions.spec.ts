import { describe, expect, it } from 'vitest';
import { calculateCharacterSheet } from './calculator.js';
import {
	buildGeneralCombatActions,
	countAvailableSkillActions,
	extractAvailableSkillActions,
	groupSkillActionGroupsByAttribute,
	SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT,
	truncateSkillActionDescription
} from './extraActions.js';
import type { SkillOption } from './types.js';

const SAMPLE_SKILLS_CATALOG: SkillOption[] = [
	{
		name: 'Acrobatics',
		attribute: 'Agi',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Keep balance and tumble.',
		actions: [
			{ name: 'Balance', trained_only: false, description: 'Move across a narrow surface.' },
			{ name: 'Escape Bonds', trained_only: false, description: 'Slip free of restraints.' },
			{ name: 'Fall Prone', trained_only: true, description: 'Drop prone as a free action.' },
			{ name: 'Juke', trained_only: true, description: 'Move through threatened squares.' }
		]
	},
	{
		name: 'Alchemy',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: true,
		description: 'Brew potions and elixirs.',
		actions: [
			{ name: 'Craft Item', trained_only: false, description: 'Brew an alchemical item.' },
			{ name: 'Identify Item', trained_only: false, description: 'Identify special properties.' }
		]
	},
	{
		name: 'Athletics',
		attribute: 'Str',
		trained_only: false,
		armour_check_penalty: true,
		description: 'Climb, jump, and swim.',
		actions: [{ name: 'Climb Surface', trained_only: false, description: 'Scale a wall or slope.' }]
	},
	{
		name: 'Lore (Arcane)',
		attribute: 'Int',
		trained_only: true,
		armour_check_penalty: false,
		description: 'Arcane knowledge.',
		actions: [{ name: 'Monster Lore', trained_only: false, description: 'Identify arcane foes.' }]
	}
];

describe('Extra Actions extraction from character skills', () => {
	it('includes untrained-accessible actions and hides trained-only skills and trained-only actions when untrained', () => {
		const sheet = calculateCharacterSheet(
			{
				level: 2,
				attribute_method: 'manual',
				base_attributes: { str: 14, vit: 10, agi: 16, int: 12, mnd: 10, chr: 10 },
				trained_skills: []
			},
			{ skillsCatalog: SAMPLE_SKILLS_CATALOG }
		);

		const groups = extractAvailableSkillActions(sheet.skills.list, SAMPLE_SKILLS_CATALOG);
		expect(groups.map((g) => g.skill.name)).toEqual(['Acrobatics', 'Athletics']);

		const acro = groups.find((g) => g.skill.name === 'Acrobatics')!;
		expect(acro.actions.map((a) => a.name)).toEqual(['Balance', 'Escape Bonds']);
		expect(countAvailableSkillActions(groups)).toBe(3);
	});

	it('unlocks trained-only actions and trained-only skills when trained, and sorts trained skills first', () => {
		const sheet = calculateCharacterSheet(
			{
				level: 4,
				attribute_method: 'manual',
				base_attributes: { str: 12, vit: 10, agi: 16, int: 14, mnd: 10, chr: 10 },
				trained_skills: ['Acrobatics', 'Alchemy']
			},
			{ skillsCatalog: SAMPLE_SKILLS_CATALOG }
		);

		const groups = extractAvailableSkillActions(sheet.skills.list, SAMPLE_SKILLS_CATALOG);
		expect(groups.map((g) => g.skill.name)).toEqual(['Acrobatics', 'Alchemy', 'Athletics']);

		const acro = groups.find((g) => g.skill.name === 'Acrobatics')!;
		expect(acro.actions.map((a) => a.name)).toEqual([
			'Balance',
			'Escape Bonds',
			'Fall Prone',
			'Juke'
		]);

		const alchemy = groups.find((g) => g.skill.name === 'Alchemy')!;
		expect(alchemy.actions.map((a) => a.name)).toEqual(['Craft Item', 'Identify Item']);
		expect(countAvailableSkillActions(groups)).toBe(7);
	});

	it('includes Lore actions unlocked untrained via Educated talent', () => {
		const sheet = calculateCharacterSheet(
			{
				level: 2,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 10, int: 14, mnd: 10, chr: 16 },
				talents: ['Educated'],
				trained_skills: []
			},
			{ skillsCatalog: SAMPLE_SKILLS_CATALOG }
		);

		const groups = extractAvailableSkillActions(sheet.skills.list, SAMPLE_SKILLS_CATALOG);
		const lore = groups.find((g) => g.skill.name === 'Lore (Arcane)');
		expect(lore).toBeDefined();
		expect(lore?.actions.map((a) => a.name)).toEqual(['Monster Lore']);
	});
});

describe('Skill action description truncation', () => {
	it('does not truncate descriptions at or under 200 characters', () => {
		const shortText = 'Move across a narrow or slippery surface without falling.';
		expect(truncateSkillActionDescription(shortText)).toEqual({
			text: shortText,
			isTruncated: false
		});

		const exactLimit = 'a'.repeat(SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT);
		expect(truncateSkillActionDescription(exactLimit)).toEqual({
			text: exactLimit,
			isTruncated: false
		});
	});

	it('truncates descriptions over 200 characters cleanly with an ellipsis on a word boundary', () => {
		const longText =
			'When attempting to move across a narrow ledge, icy floor, or swaying tightrope, make an Acrobatics check against the surface DC. On a success you move at half speed without losing footing, and on a failure by 5 or more you fall prone immediately.';
		const result = truncateSkillActionDescription(longText);
		expect(result.isTruncated).toBe(true);
		expect(result.text.endsWith('...')).toBe(true);
		expect(result.text.length).toBeLessThanOrEqual(SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT + 3);
		expect(longText.startsWith(result.text.slice(0, -3))).toBe(true);
	});

	it('handles unbroken strings longer than the preview limit without losing content', () => {
		const token = 'x'.repeat(240);
		const result = truncateSkillActionDescription(token);
		expect(result.isTruncated).toBe(true);
		expect(result.text).toBe(`${'x'.repeat(SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT)}...`);
	});
});

describe('Attribute sectioning and General Actions cheat sheet', () => {
	it('groups skill action groups in canonical attribute order with accurate action counts', () => {
		const sheet = calculateCharacterSheet(
			{
				level: 4,
				attribute_method: 'manual',
				base_attributes: { str: 14, vit: 12, agi: 16, int: 14, mnd: 10, chr: 10 },
				trained_skills: ['Acrobatics', 'Alchemy']
			},
			{ skillsCatalog: SAMPLE_SKILLS_CATALOG }
		);

		const groups = extractAvailableSkillActions(sheet.skills.list, SAMPLE_SKILLS_CATALOG);
		const sections = groupSkillActionGroupsByAttribute(groups);

		expect(sections.map((s) => s.attribute)).toEqual(['str', 'agi', 'int']);
		expect(sections.map((s) => s.abbr)).toEqual(['STR', 'AGI', 'INT']);
		expect(sections.find((s) => s.attribute === 'str')?.actionCount).toBe(1);
		expect(sections.find((s) => s.attribute === 'agi')?.actionCount).toBe(4);
		expect(sections.find((s) => s.attribute === 'int')?.actionCount).toBe(2);
	});

	it('builds the General Actions cheat sheet with live Second Wind and speed values', () => {
		const general = buildGeneralCombatActions({
			speed: 6,
			secondWindHeal: 12,
			secondWindRemaining: 1,
			secondWindMax: 2
		});

		expect(general.length).toBeGreaterThanOrEqual(8);
		const sw = general.find((a) => a.id === 'general::second-wind');
		const disengage = general.find((a) => a.id === 'general::disengage');
		const move = general.find((a) => a.id === 'general::move');

		expect(sw?.description).toContain('12 HP');
		expect(sw?.description).toContain('1/2');
		expect(disengage).toBeDefined();
		expect(move?.description).toContain('6 squares');

		const shieldBlock = general.find((a) => a.id === 'general::shield-block');
		expect(shieldBlock?.actionCost).toBe('Reaction');
		expect(shieldBlock?.description).toContain('Ref Defence');
	});

	it('interpolates equipped shield block modifier and proficiency into Shield Block general action', () => {
		const sheet = calculateCharacterSheet({
			level: 4,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['1-Handed'],
			character_technicks: ['Shield Proficiency'],
			equipment: [
				{
					name: 'Bone Shield',
					category: 'Shields',
					attack_bonus: '+2',
					size: 'Medium',
					cost_value: 9100,
					bulk_value: 1,
					quantity: 1,
					equipped: true
				}
			]
		});

		const general = buildGeneralCombatActions({
			speed: 6,
			secondWindHeal: 10,
			secondWindRemaining: 1,
			secondWindMax: 1,
			equippedShieldName: sheet.equipment.equipped_shield?.name,
			equippedShieldBlock: sheet.equipment.equipped_shield_block
		});
		const sb = general.find((a) => a.id === 'general::shield-block');
		expect(sb?.description).toContain('Bone Shield');
		expect(sb?.description).toContain('1-Handed +11');
		expect(sb?.description).toContain('-5 penalty');
	});
});
