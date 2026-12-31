import { describe, expect, it } from 'vitest';
import {
	buildTalentTreeLookup,
	calculateCharacterSheet,
	compareClassesForCatalog,
	createDefaultBuildData,
	evaluateAdvancedClassRequirements,
	extractBuildDataFromRecord,
	extractTalentTreeNames,
	parseClassRules,
	serializeBuildDataToPayload
} from '#lib/characters/calculator.js';
import { applyToggleClassTalent } from '#lib/characters/builder/classAllocation.js';
import {
	detectMpCostFromText,
	detectUsageRuleFromText,
	resetFeatureUsesForRest,
	resolveAeonStatsForLevel,
	resolveUnlockedClassFeatures
} from '#lib/characters/features.js';
import type { AeonOption, CharacterFullRecord, ClassOption } from '#lib/characters/types.js';

const MAGE_CLASS: ClassOption = {
	id: 1,
	source_id: 'book-1',
	name: 'Mage',
	class_tier: 'base',
	hit_points: 'Mages begin play with 18+Vit modifier HP, and gain 4+Vit modifier at each level.',
	mana_points: 'Mages begin play with 12+Mnd modifier MP, and gain 4+Mnd modifier at each level.',
	defence_bonuses: '+1 Ref, +2 Will',
	initiative: 'd10',
	starting_gold: '500 gold',
	class_skills: { trained: '4 + Int', skills: ['Lore (taken individually)', 'Spellcraft'] },
	starting_technicks: ['Arcane Study'],
	bonus_technicks: ['Arcane Study'],
	talent_trees: [
		{
			name: 'Conjurer',
			talents: [
				{
					name: 'Summon Elemental',
					description: 'Spend 6 MP to summon an elemental once per encounter.'
				},
				{ name: 'Elemental Bond', description: 'Boost summoned elementals.' }
			]
		}
	]
};

const SUMMONER_CLASS: ClassOption = {
	id: 2,
	source_id: 'book-1',
	name: 'Summoner',
	class_tier: 'advanced',
	hit_points: 'Summoners gain HP equal to 5+Vit modifier at each level.',
	mana_points: 'Summoners gain MP equal to 3+Mnd modifier at each level.',
	defence_bonuses:
		'At 1st level, summoners gain a +2 bonus to their Ref Defence and a +4 to their Will Defence.',
	requirements: {
		min_level: 7,
		trained_skills: ['Lore (arcane)', 'Spellcraft'],
		technicks: ['Arcane Study'],
		talents: 'Summon Elemental and at least one other talent from the Conjurer talent tree.',
		special: [{ name: 'The Old Gods Waken', description: 'Obtain a primal idol.' }]
	},
	class_features: [
		{
			name: 'Summon Aeon',
			description: 'Each Aeon may be summoned once per day for 5 + Mnd modifier turns.'
		},
		{
			name: 'Astral Conduit',
			description: 'Starting at 2nd level, summon any Aeon one additional time per day.'
		}
	],
	progression: [
		{ level: 1, features: ['Defence Bonuses', 'Summon Aeon', 'Talent'] },
		{ level: 2, features: ['Astral Conduit 1'] },
		{ level: 4, features: ['Astral Conduit 2'] },
		{ level: 10, features: ['Astral Conduit 5'] }
	],
	talent_trees: [
		{
			name: 'Evoker',
			talents: [{ name: 'Call Forth', description: 'Reduce summoning cost.' }]
		}
	]
};

const SIRIUS_AEON: AeonOption = {
	id: 10,
	source_id: 'book-1',
	name: 'Sirius',
	category: 'primal',
	affinity: 'Fire',
	idol_name: 'Ember Idol',
	summon_cost: '5x Summoner Class Level MP',
	stat_progression: [
		{
			level: 1,
			hp: '105',
			mp: '63',
			attack: '+22',
			damage: '2d12+12 (B)',
			ref: '23',
			fort: '27',
			will: '23',
			dr: '5',
			skills: 'Perception +14, Spellcraft +19'
		},
		{
			level: 3,
			hp: '135',
			mp: '81',
			attack: '+24',
			damage: '2d12+14 (B)',
			ref: '25',
			fort: '29',
			will: '25',
			dr: '10',
			skills: 'Perception +16, Spellcraft +21'
		}
	]
};

describe('Phase 5 Advanced Classes, Feature Trackers & Aeons', () => {
	it('parses Advanced Class per-level stats, defences, and max level 10', () => {
		const rules = parseClassRules(SUMMONER_CLASS);
		expect(rules.class_tier).toBe('advanced');
		expect(rules.max_level).toBe(10);
		expect(rules.hp_per_level).toBe(5);
		expect(rules.mp_per_level).toBe(3);
		expect(rules.defence_bonuses).toEqual({ ref: 2, fort: 0, will: 4 });
	});

	it('evaluates Advanced Class prerequisites accurately', () => {
		const treeLookup = buildTalentTreeLookup([MAGE_CLASS, SUMMONER_CLASS]);
		const unmet = evaluateAdvancedClassRequirements(SUMMONER_CLASS, {
			level: 6,
			trainedSkills: ['Spellcraft'],
			activeTechnicks: [],
			selectedTalents: ['Summon Elemental'],
			talentTreesByName: treeLookup
		});
		expect(unmet.mechanical_met).toBe(false);

		const met = evaluateAdvancedClassRequirements(SUMMONER_CLASS, {
			level: 8,
			trainedSkills: ['Lore (Arcane)', 'Spellcraft'],
			activeTechnicks: ['Arcane Study'],
			selectedTalents: ['Summon Elemental', 'Elemental Bond'],
			talentTreesByName: treeLookup
		});
		expect(met.mechanical_met).toBe(true);
	});

	it('resolves unlocked class features, usage rules, MP costs, and rest resets', () => {
		const build = createDefaultBuildData({ classes: [MAGE_CLASS, SUMMONER_CLASS] });
		build.level = 9;
		build.classes = [
			{ class_id: 1, class_name: 'Mage', level: 7, talent_tree: 'Conjurer' },
			{ class_id: 2, class_name: 'Summoner', level: 2, talent_tree: 'Evoker' }
		];
		build.aeons = ['Sirius'];
		const sheet = calculateCharacterSheet(build, {
			cls: MAGE_CLASS,
			classesCatalog: [MAGE_CLASS, SUMMONER_CLASS]
		});

		const features = resolveUnlockedClassFeatures(sheet, [MAGE_CLASS, SUMMONER_CLASS], MAGE_CLASS);
		expect(features.map((f) => f.name)).toEqual(['Summon Aeon', 'Astral Conduit']);
		expect(features[0].detectedUses).toEqual({ max: 1, reset: 'day', label: '1/Day' });
		expect(features[1].currentRank).toBe(1);

		expect(detectUsageRuleFromText('Can be used twice per encounter.')).toEqual({
			max: 2,
			reset: 'encounter',
			label: '2/Encounter'
		});
		expect(detectMpCostFromText('Spend 6 MP to summon an elemental.')).toBe(6);

		const resetEnc = resetFeatureUsesForRest(
			{
				a: { used: 1, max: 1, reset: 'encounter' },
				b: { used: 2, max: 3, reset: 'day' },
				c: { used: 1, max: 2, reset: 'custom' }
			},
			'encounter'
		);
		expect(resetEnc.a.used).toBe(0);
		expect(resetEnc.b.used).toBe(2);
		expect(resetEnc.c.used).toBe(1);

		const resetDay = resetFeatureUsesForRest(resetEnc, 'day');
		expect(resetDay.b.used).toBe(0);
		expect(resetDay.c.used).toBe(1);
	});

	it('scales Aeon stats by Summoner level and round-trips Aeons & feature play_state', () => {
		const stats = resolveAeonStatsForLevel(SIRIUS_AEON, 3, 2);
		expect(stats.effectiveLevel).toBe(3);
		expect(stats.maxHp).toBe(135);
		expect(stats.maxMp).toBe(81);
		expect(stats.summonMpCost).toBe(15);
		expect(stats.durationTurns).toBe(7);

		const build = createDefaultBuildData({ classes: [MAGE_CLASS, SUMMONER_CLASS] });
		build.name = 'Yuna';
		build.level = 8;
		build.classes = [
			{ class_id: 1, class_name: 'Mage', level: 7, talent_tree: 'Conjurer' },
			{ class_id: 2, class_name: 'Summoner', level: 1, talent_tree: 'Evoker' }
		];
		build.aeons = ['Sirius'];
		build.play_state = {
			feature_uses: { 'class_feature:summoner:summon aeon': { used: 1, max: 1, reset: 'day' } },
			pinned_features: ['class_feature:summoner:summon aeon'],
			active_aeon: {
				name: 'Sirius',
				hp_current: 90,
				mp_current: 50,
				turns_remaining: 5,
				summoned: true
			}
		};

		const sheet = calculateCharacterSheet(build, {
			cls: MAGE_CLASS,
			classesCatalog: [MAGE_CLASS, SUMMONER_CLASS]
		});
		expect(sheet.spellbook.can_summon_aeons).toBe(true);
		expect(sheet.spellbook.summoner_level).toBe(1);
		expect(sheet.spellbook.aeons).toEqual(['Sirius']);

		const payload = serializeBuildDataToPayload(build, sheet);
		const record: CharacterFullRecord = {
			id: 'char-1',
			user_id: 'user-1',
			name: payload.name,
			level: payload.level,
			race_id: payload.race_id,
			race_name: null,
			class_id: payload.class_id,
			class_name: 'Mage',
			max_hp: payload.max_hp,
			max_mp: payload.max_mp,
			init_bonus: payload.init_bonus,
			data: payload.data as Record<string, unknown>,
			created_at: null,
			updated_at: null
		};
		const restored = extractBuildDataFromRecord(record, { classes: [MAGE_CLASS, SUMMONER_CLASS] });
		expect(restored.aeons).toEqual(['Sirius']);
		expect(restored.play_state?.pinned_features).toEqual(['class_feature:summoner:summon aeon']);
		expect(restored.play_state?.active_aeon?.name).toBe('Sirius');
	});

	it('parses Gladiator, Troubadour, Scholar, Skill Focus, and shared talent-tree prerequisites accurately', () => {
		expect(extractTalentTreeNames('the Defender talent tree or Fighter talent tree')).toEqual([
			'defender',
			'fighter'
		]);
		expect(extractTalentTreeNames('the Fighter or Defender talent tree')).toEqual([
			'fighter',
			'defender'
		]);
		expect(
			extractTalentTreeNames(
				'either the Charlatan talent tree, Footpad talent tree, or the Thief talent tree'
			)
		).toEqual(['charlatan', 'footpad', 'thief']);

		const warriorClass: ClassOption = {
			id: 4,
			source_id: 'book-1',
			name: 'Warrior',
			class_tier: 'base',
			hit_points: '30+Vit (+6/lv)',
			mana_points: '6+Mnd (+2/lv)',
			defence_bonuses: '+2 Fort, +1 Will',
			initiative: 'd10',
			starting_gold: '1000 gold',
			starting_technicks: ['Armour Proficiency (light)', 'Weapon Proficiency (Swords)'],
			talent_trees: [
				{
					name: 'Fighter',
					talents: [
						{ name: 'Armour Training', description: '' },
						{ name: 'Advanced Armour Training', description: '' },
						{ name: 'Weapon Specialization', description: '' },
						{ name: 'Counterstrike', description: '' }
					]
				},
				{
					name: 'Defender',
					talents: [{ name: 'Provoke', description: '' }]
				},
				{
					name: 'Academic',
					talents: [
						{ name: 'Educated', description: '' },
						{ name: 'Lore Master', description: '' }
					]
				},
				{
					name: 'Minstrel',
					talents: [
						{ name: 'Fortissimo', description: '' },
						{ name: 'Marcato', description: '' }
					]
				}
			]
		};

		const gladiatorClass: ClassOption = {
			id: 16,
			source_id: 'book-1',
			name: 'Gladiator',
			class_tier: 'advanced',
			requirements: {
				min_level: 7,
				trained_skills: [],
				technicks: ['Shake it Off'],
				talents: 'Any two talents from the Defender talent tree or Fighter talent tree',
				special: [{ name: 'Blood Sport', description: 'Win 8 arena fights.' }]
			},
			talent_trees: [
				{
					name: 'Champion',
					talents: [{ name: 'Adrenaline Rush', description: '' }]
				},
				warriorClass.talent_trees![0]
			]
		};

		const berserkerClass: ClassOption = {
			id: 17,
			source_id: 'book-1',
			name: 'Berserker',
			class_tier: 'advanced',
			requirements: {
				min_level: 7,
				trained_skills: [],
				technicks: ['Cleave', 'Mighty Strikes'],
				talents: 'Rage, and at least one other talent from the Barbarian talent tree.'
			},
			talent_trees: []
		};

		const troubadourClass: ClassOption = {
			id: 18,
			source_id: 'book-1',
			name: 'Troubadour',
			class_tier: 'advanced',
			requirements: {
				min_level: 7,
				trained_skills: ['Perform (instrument)'],
				technicks: ['Bardic Study', 'Skill Focus (perform instrument)'],
				talents:
					'Any one talent from the Minstrel talent tree, and at least one other talent from the Academic talent tree or Minstrel talent tree.'
			},
			talent_trees: []
		};

		const scholarClass: ClassOption = {
			id: 19,
			source_id: 'book-1',
			name: 'Scholar',
			class_tier: 'advanced',
			requirements: {
				min_level: 7,
				trained_skills: ['Lore (arcane)', 'Spellcraft'],
				technicks: ['Arcane Study', 'Linguist'],
				talents: 'Educated, Loremaster.'
			},
			talent_trees: []
		};

		const treeLookup = buildTalentTreeLookup([warriorClass, gladiatorClass]);

		// Ramza: Lv 7 Warrior with 4 Fighter talents + Shake it Off + Skill Focus (1-Handed)
		const gladEval = evaluateAdvancedClassRequirements(gladiatorClass, {
			level: 7,
			trainedSkills: ['1-Handed', 'Athletics'],
			activeTechnicks: ['Shake it Off', 'Cleave', 'Mighty Strikes', 'Skill Focus'],
			selectedTalents: [
				'Armour Training',
				'Advanced Armour Training',
				'Weapon Specialization',
				'Counterstrike'
			],
			talentTreesByName: treeLookup,
			focusedSkills: ['1-Handed']
		});
		expect(gladEval.mechanical_met).toBe(true);
		expect(gladEval.mechanical_met_count).toBe(3);
		expect(gladEval.mechanical_total_count).toBe(3);
		expect(gladEval.completion_ratio).toBe(1);

		const bersEval = evaluateAdvancedClassRequirements(berserkerClass, {
			level: 7,
			trainedSkills: ['1-Handed'],
			activeTechnicks: ['Cleave', 'Mighty Strikes'],
			selectedTalents: ['Armour Training', 'Counterstrike'],
			talentTreesByName: treeLookup,
			focusedSkills: ['1-Handed']
		});
		expect(bersEval.mechanical_met).toBe(false);
		expect(bersEval.mechanical_met_count).toBe(3);
		expect(bersEval.mechanical_total_count).toBe(4);
		expect(bersEval.completion_ratio).toBe(0.75);

		// Troubadour: 1 Minstrel alone fails; 1 Minstrel + 1 Academic + focused Perform (Instrument) passes
		expect(
			evaluateAdvancedClassRequirements(troubadourClass, {
				level: 7,
				trainedSkills: ['Perform (Instrument)'],
				activeTechnicks: ['Bardic Study', 'Skill Focus'],
				selectedTalents: ['Fortissimo'],
				talentTreesByName: treeLookup,
				focusedSkills: ['Perform (Instrument)']
			}).mechanical_met
		).toBe(false);
		expect(
			evaluateAdvancedClassRequirements(troubadourClass, {
				level: 7,
				trainedSkills: ['Perform (Instrument)'],
				activeTechnicks: ['Bardic Study', 'Skill Focus'],
				selectedTalents: ['Fortissimo', 'Educated'],
				talentTreesByName: treeLookup,
				focusedSkills: ['1-Handed']
			}).mechanical_met
		).toBe(false);
		expect(
			evaluateAdvancedClassRequirements(troubadourClass, {
				level: 7,
				trainedSkills: ['Perform (Instrument)'],
				activeTechnicks: ['Bardic Study', 'Skill Focus'],
				selectedTalents: ['Fortissimo', 'Educated'],
				talentTreesByName: treeLookup,
				focusedSkills: ['Perform (Instrument)']
			}).mechanical_met
		).toBe(true);

		// Scholar: "Loremaster" matches "Lore Master"
		expect(
			evaluateAdvancedClassRequirements(scholarClass, {
				level: 7,
				trainedSkills: ['Lore (Arcane)', 'Spellcraft'],
				activeTechnicks: ['Arcane Study', 'Linguist'],
				selectedTalents: ['Educated', 'Lore Master'],
				talentTreesByName: treeLookup
			}).mechanical_met
		).toBe(true);

		// Catalog sorting: prereqs_desc puts 100% met Gladiator first, then 75% Berserker, then 20% Troubadour, then Base Warrior
		const troubEval = evaluateAdvancedClassRequirements(troubadourClass, {
			level: 7,
			trainedSkills: ['1-Handed'],
			activeTechnicks: ['Skill Focus'],
			selectedTalents: [],
			talentTreesByName: treeLookup,
			focusedSkills: ['1-Handed']
		});
		const items = [
			{ cls: warriorClass, evalResult: null },
			{ cls: troubadourClass, evalResult: troubEval },
			{ cls: berserkerClass, evalResult: bersEval },
			{ cls: gladiatorClass, evalResult: gladEval }
		];
		expect(
			[...items]
				.sort((a, b) => compareClassesForCatalog(a, b, 'prereqs_desc'))
				.map((x) => x.cls.name)
		).toEqual(['Gladiator', 'Berserker', 'Troubadour', 'Warrior']);
		expect(
			[...items].sort((a, b) => compareClassesForCatalog(a, b, 'default')).map((x) => x.cls.name)
		).toEqual(['Warrior', 'Gladiator', 'Berserker', 'Troubadour']);

		// Shared talent-tree attribution when Ramza (Warrior 7, 4 Fighter talents) adds Gladiator 1
		const build = createDefaultBuildData({ classes: [warriorClass, gladiatorClass] });
		build.level = 8;
		build.classes = [
			{ class_id: 4, class_name: 'Warrior', level: 7, talent_tree: 'Fighter' },
			{ class_id: 16, class_name: 'Gladiator', level: 1, talent_tree: null }
		];
		build.class_bonus_technicks = ['Shake it Off'];
		build.talents = [
			'Armour Training',
			'Advanced Armour Training',
			'Weapon Specialization',
			'Counterstrike'
		];
		const sheetBefore = calculateCharacterSheet(build, {
			cls: warriorClass,
			classesCatalog: [warriorClass, gladiatorClass]
		});
		expect(sheetBefore.talents.by_class[0].selected_count).toBe(4);
		expect(sheetBefore.talents.by_class[0].assigned_talents).toHaveLength(4);
		expect(sheetBefore.talents.by_class[1].selected_count).toBe(0);
		expect(sheetBefore.talents.by_class[1].assigned_talents).toEqual([]);
		expect(sheetBefore.talents.by_class[1].selected_talent_tree).toBeNull();

		// Toggling a Champion talent on Gladiator succeeds without being blocked by Warrior's Fighter talents
		const toggled = applyToggleClassTalent(
			build,
			[warriorClass, gladiatorClass],
			{ classId: 16, className: 'Gladiator' },
			'Champion',
			'Adrenaline Rush'
		);
		expect(toggled).not.toBeNull();
		expect(toggled!.classes[1].talent_tree).toBe('Champion');
		expect(toggled!.talents).toContain('Adrenaline Rush');
	});
});
