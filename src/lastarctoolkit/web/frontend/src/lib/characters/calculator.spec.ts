import { describe, expect, it } from 'vitest';
import {
	calculateAttributeModifier,
	calculateCharacterSheet,
	calculateHeroPoints,
	calculatePointBuyCost,
	classifyWeaponForWielder,
	evaluatePrerequisites,
	extractBuildDataFromRecord,
	getBreakGaugePenalties,
	getWeaponAttackSummary,
	rollAttributePairs,
	serializeBuildDataToPayload,
	stepDownInitDie,
	validateStandardArray
} from './calculator.js';
import { previewEntryEffects } from './effects.js';
import type { CharacterBuildData, CharacterFullRecord, ClassOption, RaceOption } from './types.js';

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

	it('supports manual base attribute allocation without point-buy or standard-array warnings', () => {
		const sheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: {
				str: 18,
				vit: 15,
				agi: 17,
				int: 12,
				mnd: 9,
				chr: 14
			}
		});

		expect(sheet.attribute_method).toBe('manual');
		expect(sheet.attributes.str).toBe(18);
		expect(sheet.attributes.agi).toBe(17);
		expect(sheet.attribute_modifiers.str).toBe(4);
		expect(sheet.attribute_modifiers.agi).toBe(3);
		expect(
			sheet.warnings.some((w) => w.includes('Point Buy') || w.includes('Standard Array'))
		).toBe(false);
	});

	it('applies Last Arc Light weapon size rules, 1/10 bulk, and Weapon Finesse compatibility', () => {
		const mediumRace: RaceOption = {
			id: 1,
			source_id: 'src',
			name: 'Human',
			metadata: { size: 'Medium' }
		};
		const smallRace: RaceOption = {
			id: 2,
			source_id: 'src',
			name: 'Halfling',
			metadata: { size: 'Small' }
		};

		// Medium wielder: Tiny is 2 smaller (must use Light Weapon), Small is 1 smaller (Light Weapon or 1-Handed)
		const tinyForMedium = classifyWeaponForWielder({ category: 'Knives', size: 'Tiny' }, 'Medium');
		expect(tinyForMedium.is_light).toBe(true);
		expect(tinyForMedium.must_use_light_skill).toBe(true);
		expect(tinyForMedium.can_be_thrown).toBe(true);
		expect(tinyForMedium.allowed_skills).toEqual(['Light Weapon']);
		expect(tinyForMedium.light_bulk).toBe(0.1);

		const smallSwordForMedium = classifyWeaponForWielder(
			{ category: 'Swords', size: 'Small' },
			'Medium'
		);
		expect(smallSwordForMedium.is_light).toBe(true);
		expect(smallSwordForMedium.must_use_light_skill).toBe(false);
		expect(smallSwordForMedium.can_be_thrown).toBe(true);
		expect(smallSwordForMedium.allowed_skills).toEqual(['Light Weapon', '1-Handed']);
		expect(smallSwordForMedium.light_bulk).toBe(0.1);

		// Small wielder: Tiny is 1 smaller (Light Weapon or 1-Handed), Small is same size (NOT light)
		const tinyForSmall = classifyWeaponForWielder({ category: 'Knives', size: 'Tiny' }, 'Small');
		expect(tinyForSmall.is_light).toBe(true);
		expect(tinyForSmall.must_use_light_skill).toBe(false);
		expect(tinyForSmall.allowed_skills).toEqual(['Light Weapon', '1-Handed']);

		const smallSwordForSmall = classifyWeaponForWielder(
			{ category: 'Swords', size: 'Small' },
			'Small'
		);
		expect(smallSwordForSmall.is_light).toBe(false);
		expect(smallSwordForSmall.allowed_skills).toEqual(['1-Handed']);

		// Weapon Finesse applies Agi to damage for any Light weapon (e.g., Small Sword for Medium wielder)
		const mediumFinesseSheet = calculateCharacterSheet(
			{
				level: 1,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 18, int: 10, mnd: 10, chr: 10 },
				trained_skills: ['Light Weapon'],
				character_technicks: ['Weapon Finesse'],
				equipment: [
					{
						name: 'Copper Sword',
						category: 'Swords',
						size: 'Small',
						damage: '2d6-1',
						cost_value: 20,
						bulk_value: 0,
						quantity: 1,
						equipped: true
					},
					{
						name: 'Longsword',
						category: 'Swords',
						size: 'Medium',
						damage: '2d8',
						cost_value: 50,
						bulk_value: 0,
						quantity: 1,
						equipped: true
					}
				]
			},
			{ race: mediumRace }
		);

		// Light weapon gets 1/10 Bulk automatically
		expect(mediumFinesseSheet.equipment.bulk_total).toBe(0.1);

		const smallSwordAtk = getWeaponAttackSummary(
			{ category: 'Swords', size: 'Small', damage: '2d6-1' },
			mediumFinesseSheet
		);
		expect(smallSwordAtk.is_light).toBe(true);
		expect(smallSwordAtk.finesse_applied).toBe(true);
		expect(smallSwordAtk.damage_mod).toBe(4); // Agi 18 -> +4 instead of Str +0
		expect(smallSwordAtk.skill_name).toBe('Light Weapon');
		expect(smallSwordAtk.allowed_skills).toEqual(['Light Weapon', '1-Handed']);

		// Can explicitly choose 1-Handed for a 1-size-smaller Light weapon
		const smallSwordOneHanded = getWeaponAttackSummary(
			{ category: 'Swords', size: 'Small', damage: '2d6-1' },
			mediumFinesseSheet,
			'1-Handed'
		);
		expect(smallSwordOneHanded.skill_name).toBe('1-Handed');
		expect(smallSwordOneHanded.finesse_applied).toBe(true);
		expect(smallSwordOneHanded.damage_mod).toBe(4);

		// Medium sword for Medium wielder is NOT light -> Weapon Finesse does NOT apply
		const mediumSwordAtk = getWeaponAttackSummary(
			{ category: 'Swords', size: 'Medium', damage: '2d8' },
			mediumFinesseSheet
		);
		expect(mediumSwordAtk.is_light).toBe(false);
		expect(mediumSwordAtk.finesse_applied).toBe(false);
		expect(mediumSwordAtk.damage_mod).toBe(0); // Str +0

		// Small wielder with Small sword -> NOT light -> Weapon Finesse does NOT apply
		const smallFinesseSheet = calculateCharacterSheet(
			{
				level: 1,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 18, int: 10, mnd: 10, chr: 10 },
				character_technicks: ['Weapon Finesse']
			},
			{ race: smallRace }
		);
		const smallOnSmallAtk = getWeaponAttackSummary(
			{ category: 'Swords', size: 'Small', damage: '2d6-1' },
			smallFinesseSheet
		);
		expect(smallOnSmallAtk.is_light).toBe(false);
		expect(smallOnSmallAtk.finesse_applied).toBe(false);
		expect(smallOnSmallAtk.damage_mod).toBe(0);
	});

	it('computes Break Gauge penalties across steps 0 to -5', () => {
		expect(getBreakGaugePenalties(0)).toMatchObject({
			step: 0,
			roll_penalty: 0,
			defence_penalty: 0,
			half_speed: false,
			single_action_only: false,
			is_broken: false
		});
		expect(getBreakGaugePenalties(-1)).toMatchObject({
			step: -1,
			roll_penalty: -1,
			defence_penalty: -1,
			half_speed: false
		});
		expect(getBreakGaugePenalties(-2)).toMatchObject({
			step: -2,
			roll_penalty: -2,
			defence_penalty: -2,
			half_speed: false
		});
		expect(getBreakGaugePenalties(-3)).toMatchObject({
			step: -3,
			roll_penalty: -5,
			defence_penalty: -5,
			half_speed: true,
			single_action_only: false
		});
		expect(getBreakGaugePenalties(-4)).toMatchObject({
			step: -4,
			roll_penalty: -10,
			defence_penalty: -10,
			half_speed: true,
			single_action_only: true,
			is_broken: false
		});
		expect(getBreakGaugePenalties(-5)).toMatchObject({
			step: -5,
			roll_penalty: -10,
			defence_penalty: -10,
			half_speed: true,
			single_action_only: true,
			is_broken: true
		});
	});

	it('warns when learned spells or performances exceed Arcane Study / Bardic Study limits', () => {
		const sheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: { str: 10, vit: 10, agi: 10, int: 12, mnd: 10, chr: 10 },
			character_technicks: ['Arcane Study', 'Bardic Study'],
			spells: ['Fire', 'Ice', 'Bolt'],
			performances: ['Heroic Ballad', 'Lullaby', 'March']
		});

		expect(sheet.spellbook.max_spells_known).toBe(2);
		expect(sheet.spellbook.max_performances_known).toBe(2);
		expect(sheet.warnings).toContain('Selected 3 spell(s), exceeding Arcane Study limit of 2.');
		expect(sheet.warnings).toContain(
			'Selected 3 performance(s), exceeding Bardic Study limit of 2.'
		);
	});

	it('preserves all 10-step builder fields and play_state across serialize -> extract round-trip', () => {
		const originalBuild: CharacterBuildData = {
			name: 'Lyra Vance',
			level: 4,
			race_id: 2,
			race_name: 'Half-Elf',
			class_id: 3,
			class_name: 'Mage',
			attribute_method: 'point_buy',
			base_attributes: { str: 8, vit: 12, agi: 12, int: 16, mnd: 14, chr: 10 },
			rolled_pairs: [],
			rolled_pool: [],
			racial_attribute_choice: 'int',
			elven_heritage_defence: 'ref',
			level_attribute_increases: { '4': ['int', 'mnd'] },
			trained_skills: ['Lore (Arcane)', 'Spellcraft'],
			focused_skills: ['Spellcraft'],
			character_technicks: ['Skill Focus', 'Arcane Study'],
			class_bonus_technicks: ['MP Up'],
			talents: ['Elemental Mastery'],
			equipment: [
				{
					name: 'Oak Staff',
					category: 'Staves',
					cost: '50 gp',
					cost_value: 50,
					availability: 'Common',
					bulk: '1',
					bulk_value: 1,
					quantity: 1,
					equipped: true
				}
			],
			starting_gold_override: 600,
			allow_uncommon_gear: true,
			spells: ['Fire', 'Barrier'],
			performances: [],
			bonus_languages: ['Elven', 'Draconic'],
			bio: {
				ethos: 'Curious',
				gender: 'Female',
				age: '24',
				height: '5\'7"',
				weight: '130 lbs',
				eye_colour: 'Amber',
				skin_colour: 'Olive',
				hair_colour: 'Black',
				deity: 'Aether',
				background: 'Academy archivist',
				notes: 'Met the guildmaster in Port Sol.',
				languages: ['Common', 'Elven', 'Draconic']
			},
			misc_modifiers: { hp: 2, mp: 3, ref: 1, fort: 0, will: 1, break_threshold: 2 },
			play_state: {
				hp_current: 19,
				mp_current: 7,
				break_gauge: -2,
				hero_points_current: 0,
				gold_current: 425,
				second_wind_used: 1
			}
		};

		const computed = calculateCharacterSheet(originalBuild);
		const payload = serializeBuildDataToPayload(originalBuild, computed);
		const simulatedRecord: CharacterFullRecord = {
			id: 'char-123',
			user_id: 'user-1',
			name: payload.name,
			level: payload.level,
			race_id: payload.race_id,
			race_name: 'Half-Elf',
			class_id: payload.class_id,
			class_name: 'Mage',
			max_hp: payload.max_hp,
			max_mp: payload.max_mp,
			init_bonus: payload.init_bonus,
			data: payload.data as unknown as Record<string, unknown>,
			created_at: '2026-01-01T00:00:00Z',
			updated_at: '2026-01-01T00:00:00Z'
		};

		const restored = extractBuildDataFromRecord(simulatedRecord);
		expect(restored.name).toBe('Lyra Vance');
		expect(restored.level).toBe(4);
		expect(restored.attribute_method).toBe('point_buy');
		expect(restored.base_attributes).toEqual(originalBuild.base_attributes);
		expect(restored.racial_attribute_choice).toBe('int');
		expect(restored.elven_heritage_defence).toBe('ref');
		expect(restored.level_attribute_increases).toEqual({ '4': ['int', 'mnd'] });
		expect(restored.trained_skills).toEqual(['Lore (Arcane)', 'Spellcraft']);
		expect(restored.focused_skills).toEqual(['Spellcraft']);
		expect(restored.character_technicks).toEqual(['Skill Focus', 'Arcane Study']);
		expect(restored.class_bonus_technicks).toEqual(['MP Up']);
		expect(restored.talents).toEqual(['Elemental Mastery']);
		expect(restored.equipment).toHaveLength(1);
		expect(restored.equipment[0].name).toBe('Oak Staff');
		expect(restored.starting_gold_override).toBe(600);
		expect(restored.allow_uncommon_gear).toBe(true);
		expect(restored.spells).toEqual(['Fire', 'Barrier']);
		expect(restored.bonus_languages).toEqual(['Elven', 'Draconic']);
		expect(restored.bio.ethos).toBe('Curious');
		expect(restored.bio.notes).toBe('Met the guildmaster in Port Sol.');
		expect(restored.misc_modifiers).toEqual(originalBuild.misc_modifiers);
		expect(restored.play_state).toEqual(computed.play_state);
		expect(restored.is_quick_create).toBe(false);
	});

	it('applies keyword-extracted Technick and Talent effects while keeping situational triggers inactive', () => {
		const rogueClass: ClassOption = {
			id: 5,
			source_id: 'book-1',
			name: 'Rogue',
			hit_points: 'Rogues begin with 24+Vit. Every level gain 5+Vit.',
			mana_points: 'Rogues begin with 4+Mnd. Every level gain 1+Mnd.',
			defence_bonuses: '+2 Ref, +1 Fort.',
			initiative: '1d6',
			starting_gold: '750 gp',
			talent_trees: [
				{
					name: 'Shadow',
					talents: [
						{
							name: 'Ghost Step',
							description:
								'Your base speed increases by 2 squares and you gain a +2 bonus to Stealth checks.'
						},
						{
							name: 'Ambush Guard',
							description: 'While flanking, you gain a +3 bonus to Ref defence.'
						}
					]
				}
			]
		};

		const sheet = calculateCharacterSheet(
			{
				level: 2,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 14, int: 10, mnd: 10, chr: 10 },
				character_technicks: ['Iron Resolve', 'HP Up'],
				talents: ['Ghost Step', 'Ambush Guard']
			},
			{
				cls: rogueClass,
				technicksCatalog: [
					{
						id: 101,
						source_id: 'book-1',
						name: 'Iron Resolve',
						description: 'You gain a +2 bonus to Will defence and +2 DR.'
					}
				]
			}
		);

		// Registry effect: HP Up (+5 + level = +7)
		expect(sheet.stats.technick_hp_bonus).toBe(7);
		// Keyword-extracted passive technick: +2 Will, +2 DR
		expect(sheet.stats.defences.breakdown.technick.will).toBe(2);
		expect(sheet.stats.damage_reduction).toBe(2);
		// Keyword-extracted passive talent: +2 sq speed (base 6 -> 8), +2 Stealth
		expect(sheet.stats.speed).toBe(8);
		const stealth = sheet.skills.list.find((s) => s.name === 'Stealth');
		expect(stealth?.breakdown.talent_bonus).toBe(2);
		// Situational talent ("While flanking") is extracted as inactive and does NOT inflate passive Ref
		expect(sheet.stats.defences.breakdown.technick.ref).toBe(0);
		const ambushEff = sheet.effects.find((e) => e.source_name === 'Ambush Guard');
		expect(ambushEff).toBeDefined();
		expect(ambushEff?.active).toBe(false);
		expect(ambushEff?.keywords).toContain('conditional:while');
	});

	it('toggles situational effects via play_state.active_effect_ids and applies combat/utility effects', () => {
		const technicksCatalog = [
			{
				id: 201,
				source_id: 'book-1',
				name: 'Acrobatic Strike',
				description:
					'You gain a +2 bonus to any melee attacks made against a target that you successfully juked past.'
			},
			{
				id: 202,
				source_id: 'book-1',
				name: 'Pack Mule',
				description: 'You gain a +4 bonus to your carrying capacity and +5 to Second Wind healing.'
			},
			{
				id: 203,
				source_id: 'book-1',
				name: 'Deadly Aim',
				description: 'You gain a +3 bonus to ranged weapon damage rolls.'
			}
		];

		const baseBuild = {
			level: 2,
			attribute_method: 'manual' as const,
			base_attributes: { str: 12, vit: 10, agi: 14, int: 14, mnd: 10, chr: 10 },
			character_technicks: ['Acrobatic Strike', 'Pack Mule', 'Deadly Aim', 'Arcane Study']
		};

		const inactiveSheet = calculateCharacterSheet(baseBuild, { technicksCatalog });
		const acrobaticEff = inactiveSheet.effects.find((e) => e.source_name === 'Acrobatic Strike');
		expect(acrobaticEff?.id).toBe('technick:acrobatic-strike:melee_attack');
		expect(acrobaticEff?.toggleable).toBe(true);
		expect(acrobaticEff?.active).toBe(false);

		// Utility effects applied passively
		expect(inactiveSheet.equipment.bulk_limit).toBe(10); // 5 + Str(+1) + Pack Mule(+4)
		expect(inactiveSheet.effects.some((e) => e.source_name === 'Arcane Study')).toBe(true);

		// Sword attack before activating Acrobatic Strike
		const sword = { category: 'Swords', size: 'Medium', damage: '2d8' };
		const bow = { category: 'Bows', size: 'Medium', damage: '2d6' };
		const swordInactive = getWeaponAttackSummary(sword, inactiveSheet);
		const bowSummary = getWeaponAttackSummary(bow, inactiveSheet);
		expect(swordInactive.effect_attack_bonus).toBe(0);
		expect(bowSummary.effect_damage_bonus).toBe(3);

		// Toggle Acrobatic Strike ON via play_state.active_effect_ids
		const activeSheet = calculateCharacterSheet(
			{
				...baseBuild,
				play_state: { active_effect_ids: ['technick:acrobatic-strike:melee_attack'] }
			},
			{ technicksCatalog }
		);
		const swordActive = getWeaponAttackSummary(sword, activeSheet);
		expect(swordActive.effect_attack_bonus).toBe(2);
		expect(swordActive.attack_mod).toBe(swordInactive.attack_mod + 2);
		expect(swordActive.applied_weapon_effects).toContain('Acrobatic Strike: +2 Melee Atk');

		// Preview helper returns expected badges before selection
		const preview = previewEntryEffects({
			sourceType: 'technick',
			name: 'HP Up',
			level: 4
		});
		expect(preview[0]?.label).toBe('+9 Max HP');
	});

	it('melds equipped Equipage bonuses (Blessed Ankh, Talisman of Wisdom, Seven-League Boots, etc.) into sheet stats', () => {
		const equipment = [
			{
				name: 'Blessed Ankh',
				category: 'Accessories',
				cost_value: 200,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description:
					'These old charms are oft given to soldiers by their loved ones. Increases your maximum HP by +10.'
			},
			{
				name: 'Talisman of Wisdom',
				category: 'Accessories',
				cost_value: 500,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'A magickal talisman of great power. Increases your maximum MP by +15.'
			},
			{
				name: 'Battle Harness',
				category: 'Accessories',
				cost_value: 200,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'You gain a +2 bonus to your Break Threshold.'
			},
			{
				name: "Scholar's Specs",
				category: 'Accessories',
				cost_value: 400,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'You gain a +2 bonus to Lore checks.'
			},
			{
				name: 'Seven-League Boots',
				category: 'Accessories',
				cost_value: 800,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'Your movement speed is increased by 2 squares.'
			},
			{
				name: 'Silver Spectacles',
				category: 'Accessories',
				cost_value: 400,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'You gain Dark Vision.'
			},
			{
				name: 'Steel Gorget',
				category: 'Accessories',
				cost_value: 300,
				bulk_value: 0,
				quantity: 1,
				equipped: true,
				description: 'While at or below 1/4 your maximum HP, you gain 5 DR.'
			},
			{
				name: 'Unequipped Ankh',
				category: 'Accessories',
				cost_value: 200,
				bulk_value: 0,
				quantity: 1,
				equipped: false,
				description: 'Increases your maximum HP by +10.'
			}
		];

		const baseSheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: { str: 10, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 }
		});
		const gearedSheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: { str: 10, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 },
			equipment
		});

		expect(gearedSheet.stats.max_hp).toBe(baseSheet.stats.max_hp + 10);
		expect(gearedSheet.stats.max_mp).toBe(baseSheet.stats.max_mp + 15);
		expect(gearedSheet.stats.break_threshold).toBe(baseSheet.stats.break_threshold + 2);
		expect(gearedSheet.stats.speed).toBe(baseSheet.stats.speed + 2);
		expect(gearedSheet.stats.special_senses).toContain('Dark Vision');

		const loreArcane = gearedSheet.skills.list.find((s) => s.name === 'Lore (Arcane)');
		expect(loreArcane?.breakdown.technick_bonus).toBe(2);

		// Steel Gorget is conditional -> inactive until toggled ON
		expect(gearedSheet.stats.damage_reduction).toBe(0);
		const gorgetEff = gearedSheet.effects.find((e) => e.source_name === 'Steel Gorget');
		expect(gorgetEff?.toggleable).toBe(true);
		expect(gorgetEff?.active).toBe(false);

		// Toggle Steel Gorget ON -> +5 DR applies
		const toggledSheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: { str: 10, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 },
			equipment,
			play_state: { active_effect_ids: ['equipage:steel-gorget:dr'] }
		});
		expect(toggledSheet.stats.damage_reduction).toBe(5);
	});
});
