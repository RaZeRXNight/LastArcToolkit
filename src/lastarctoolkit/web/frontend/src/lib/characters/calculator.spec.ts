import { describe, expect, it } from 'vitest';
import {
	LEVEL_XP_THRESHOLDS,
	WEAPON_CATEGORIES,
	applyEquipmentAcquisition,
	calculateAttributeModifier,
	calculateCharacterSheet,
	calculateHeroPoints,
	calculatePointBuyCost,
	calculateStartingGold,
	calculateXpProgress,
	canDualWieldEquippedWeapons,
	classifyShieldForWielder,
	classifyWeaponForWielder,
	createDefaultBuildData,
	evaluatePrerequisites,
	extractBuildDataFromRecord,
	getBreakGaugePenalties,
	getDualWieldSummary,
	getShieldBlockSummary,
	getShieldHandsRequired,
	getWeaponAttackSummary,
	getWeaponHandsRequired,
	hydrateEquipmentFromCatalog,
	matchesClassEntry,
	rollAttributePairs,
	serializeBuildDataToPayload,
	stepDownInitDie,
	validateStandardArray,
	xpThresholdForLevel
} from './calculator.js';
import { getEquipageSourceKey, previewEntryEffects } from './effects.js';
import { detectEquipSlotConflict } from './equipSlots.js';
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
			classes: [
				{ class_id: 3, class_name: 'Mage', level: 3, starting_technick_choice: null },
				{
					class_id: 1,
					class_name: 'Warrior',
					level: 1,
					starting_technick_choice: 'Armour Proficiency (Heavy)'
				}
			],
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
		expect(restored.classes).toEqual([
			{
				class_id: 3,
				class_name: 'Mage',
				level: 3,
				starting_technick_choice: null,
				talent_tree: null
			},
			{
				class_id: 1,
				class_name: 'Warrior',
				level: 1,
				starting_technick_choice: 'Armour Proficiency (Heavy)',
				talent_tree: null
			}
		]);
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

		// Toggle Steel Gorget ON using its collision-safe ID -> +5 DR applies
		const toggledSheet = calculateCharacterSheet({
			level: 1,
			attribute_method: 'manual',
			base_attributes: { str: 10, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 },
			equipment,
			play_state: { active_effect_ids: [gorgetEff!.id] }
		});
		expect(toggledSheet.stats.damage_reduction).toBe(5);
	});

	it('handles clause-scoped conditionals, multi-immunities, MP costs, weapon-scoping, quick-create equipage HP/MP, and __proto__ preview safety', () => {
		// 1. Prototype-safe preview dispatch
		expect(previewEntryEffects({ sourceType: 'technick', name: '__proto__' })).toEqual([]);
		expect(previewEntryEffects({ sourceType: 'talent', name: 'toString' })).toEqual([]);

		// 2. Clause-scoped conditional + multi-immunity + MP cost non-false-positive + Second Wind healing vs uses
		const sheet = calculateCharacterSheet(
			{
				level: 2,
				attribute_method: 'manual',
				base_attributes: { str: 12, vit: 10, agi: 12, int: 10, mnd: 10, chr: 10 },
				character_technicks: ['Arcane Strike', 'Wind Recovery', 'Master Duelist'],
				equipment: [
					{
						id: 501,
						name: 'Runed Blade',
						category: 'Swords',
						size: 'Medium',
						damage: '2d8',
						cost_value: 500,
						bulk_value: 1,
						quantity: 1,
						equipped: true,
						description: 'You gain a +2 bonus to melee attack rolls and +2 bonus to melee damage.'
					},
					{
						id: 502,
						name: 'Iron Sword',
						category: 'Swords',
						size: 'Medium',
						damage: '2d8',
						cost_value: 50,
						bulk_value: 1,
						quantity: 1,
						equipped: true,
						description: 'A standard iron blade.'
					},
					{
						id: 503,
						name: 'Dragon Robes',
						category: 'Mystic Armour',
						cost_value: 900,
						bulk_value: 1,
						quantity: 1,
						equipped: true,
						description:
							'You gain immunity to poison, sleep, and paralysis. While flanking, you gain +2 DR.'
					}
				]
			},
			{
				technicksCatalog: [
					{
						id: 301,
						source_id: 'b',
						name: 'Arcane Strike',
						description: 'Spend 5 MP to deal extra damage on your next hit.'
					},
					{
						id: 302,
						source_id: 'b',
						name: 'Wind Recovery',
						description: 'You gain +5 extra Second Wind healing.'
					},
					{
						id: 303,
						source_id: 'b',
						name: 'Master Duelist',
						description: 'You gain a +1 bonus to attack rolls and a +2 bonus to melee attack rolls.'
					}
				]
			}
		);

		// Spend 5 MP must NOT create a Max MP bonus
		expect(sheet.effects.some((e) => e.source_name === 'Arcane Strike' && e.target === 'mp')).toBe(
			false
		);
		// Extra Second Wind healing must NOT increment uses
		expect(sheet.stats.second_wind_uses).toBe(1);
		// Dragon Robes: 3 passive immunities + 1 conditional DR
		const robeImmunities = sheet.effects.filter(
			(e) => e.source_name === 'Dragon Robes' && e.target === 'immunity'
		);
		expect(robeImmunities).toHaveLength(3);
		expect(robeImmunities.every((e) => e.active && !e.toggleable)).toBe(true);
		const robeDr = sheet.effects.find((e) => e.source_name === 'Dragon Robes' && e.target === 'dr');
		expect(robeDr?.active).toBe(false);
		expect(robeDr?.toggleable).toBe(true);

		// Weapon-scoped bonuses: Runed Blade gets +2 melee atk +2 melee dmg (+ general +1 & +2 from Master Duelist = +5 atk)
		// Iron Sword ONLY gets Master Duelist (+3 atk), NOT Runed Blade's +2
		const runedAtk = getWeaponAttackSummary(
			{ id: 501, name: 'Runed Blade', category: 'Swords', size: 'Medium', damage: '2d8' },
			sheet
		);
		const ironAtk = getWeaponAttackSummary(
			{ id: 502, name: 'Iron Sword', category: 'Swords', size: 'Medium', damage: '2d8' },
			sheet
		);
		expect(runedAtk.effect_attack_bonus).toBe(5);
		expect(runedAtk.effect_damage_bonus).toBe(2);
		expect(ironAtk.effect_attack_bonus).toBe(3);
		expect(ironAtk.effect_damage_bonus).toBe(0);

		// Quick-create custom max HP/MP + equipped Blessed Ankh (+10 HP)
		const quickSheet = calculateCharacterSheet({
			level: 1,
			is_quick_create: true,
			custom_max_hp: 30,
			custom_max_mp: 10,
			equipment: [
				{
					name: 'Blessed Ankh',
					category: 'Accessories',
					cost_value: 200,
					bulk_value: 0,
					quantity: 1,
					equipped: true,
					description: 'Increases your maximum HP by +10.'
				}
			]
		});
		expect(quickSheet.stats.max_hp).toBe(40);
		expect(quickSheet.stats.max_mp).toBe(10);
	});

	it('tracks XP thresholds, level-up readiness, and persists xp_current in play_state', () => {
		expect(LEVEL_XP_THRESHOLDS[1]).toBe(0);
		expect(LEVEL_XP_THRESHOLDS[2]).toBe(1000);
		expect(LEVEL_XP_THRESHOLDS[3]).toBe(3000);
		expect(LEVEL_XP_THRESHOLDS[4]).toBe(6000);
		expect(LEVEL_XP_THRESHOLDS[5]).toBe(10000);
		expect(LEVEL_XP_THRESHOLDS[10]).toBe(45000);
		expect(xpThresholdForLevel(20)).toBe(190000);

		const lv1Mid = calculateXpProgress(1, 500);
		expect(lv1Mid.can_level_up).toBe(false);
		expect(lv1Mid.progress_percent).toBe(50);
		expect(lv1Mid.xp_to_next_level).toBe(500);

		const lv1Ready = calculateXpProgress(1, 1000);
		expect(lv1Ready.can_level_up).toBe(true);
		expect(lv1Ready.eligible_level).toBe(2);
		expect(lv1Ready.levels_available).toBe(1);
		expect(lv1Ready.progress_percent).toBe(100);

		const lv1Multi = calculateXpProgress(1, 6500);
		expect(lv1Multi.can_level_up).toBe(true);
		expect(lv1Multi.eligible_level).toBe(4);
		expect(lv1Multi.levels_available).toBe(3);

		const lv20Max = calculateXpProgress(20, 200000);
		expect(lv20Max.is_max_level).toBe(true);
		expect(lv20Max.can_level_up).toBe(false);
		expect(lv20Max.next_level).toBeNull();

		const sheet = calculateCharacterSheet({
			level: 2,
			play_state: { xp_current: 3200 }
		});
		expect(sheet.play_state.xp_current).toBe(3200);
		expect(sheet.progression.can_level_up).toBe(true);
		expect(sheet.progression.eligible_level).toBe(3);

		const payload = serializeBuildDataToPayload(
			{
				name: 'Aerin',
				level: 2,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				attribute_method: 'standard_array',
				base_attributes: { str: 16, vit: 14, agi: 12, int: 10, mnd: 10, chr: 8 },
				rolled_pairs: [],
				rolled_pool: [],
				racial_attribute_choice: 'str',
				elven_heritage_defence: 'will',
				level_attribute_increases: {},
				trained_skills: [],
				focused_skills: [],
				character_technicks: [],
				class_bonus_technicks: [],
				talents: [],
				equipment: [],
				starting_gold_override: null,
				allow_uncommon_gear: false,
				spells: [],
				performances: [],
				bonus_languages: [],
				bio: {
					ethos: '',
					gender: '',
					age: '',
					height: '',
					weight: '',
					eye_colour: '',
					skin_colour: '',
					hair_colour: '',
					deity: '',
					background: '',
					notes: '',
					languages: ['Common']
				},
				misc_modifiers: { hp: 0, mp: 0, ref: 0, fort: 0, will: 0, break_threshold: 0 },
				classes: [],
				play_state: { xp_current: 3200 }
			},
			sheet
		);
		expect(payload.data.play_state.xp_current).toBe(3200);
	});

	it('computes Last Arc multiclassing rules accurately (HP/MP, non-stacking defences, primary class init die, skills, technicks, talents)', () => {
		const rogue: ClassOption = {
			id: 10,
			source_id: 'book-1',
			name: 'Rogue',
			hit_points: 'Rogues begin with 24+Vit. Every level gain 5+Vit.',
			mana_points: 'Rogues begin with 6+Mnd. Every level gain 2+Mnd.',
			defence_bonuses: '+1 Fort, +2 Ref.',
			initiative: '1d6',
			starting_gold: '750 gp',
			class_skills: { trained: '8 + Int modifier', skills: ['Acrobatics', 'Deception', 'Stealth'] },
			starting_technicks: ['Armour Proficiency (Light)', 'Weapon Finesse'],
			bonus_technicks: ['Dodge', 'Skill Focus'],
			talent_trees: [
				{
					name: 'Thief',
					talents: [{ name: 'Quick Fingers', description: 'Sleight of hand.' }]
				}
			]
		};
		const ranger: ClassOption = {
			id: 11,
			source_id: 'book-1',
			name: 'Ranger',
			hit_points: 'Rangers begin with 30+Vit. Every level gain 6+Vit.',
			mana_points: 'Rangers begin with 6+Mnd. Every level gain 2+Mnd.',
			defence_bonuses: '+2 Fort, +1 Ref.',
			initiative: '1d8',
			starting_gold: '750 gp',
			class_skills: { trained: '6 + Int modifier', skills: ['Perception', 'Survival', 'Ranged'] },
			starting_technicks: ['Armour Proficiency (Light)', 'Point Blank Shot'],
			bonus_technicks: ['Precise Shot', 'Rapid Shot'],
			talent_trees: [
				{
					name: 'Scout',
					talents: [{ name: 'Keen Eyes', description: 'Sharp vision.' }]
				}
			]
		};

		const sheet = calculateCharacterSheet(
			{
				level: 5,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 12, agi: 14, int: 10, mnd: 10, chr: 10 },
				classes: [
					{ class_id: 10, class_name: 'Rogue', level: 3 },
					{
						class_id: 11,
						class_name: 'Ranger',
						level: 2,
						starting_technick_choice: 'Point Blank Shot'
					}
				],
				talents: ['Quick Fingers', 'Keen Eyes']
			},
			{ cls: rogue, classesCatalog: [rogue, ranger] }
		);

		expect(sheet.level).toBe(5);
		expect(sheet.is_multiclass).toBe(true);
		expect(sheet.class_summary).toBe('Rogue 3 / Ranger 2');
		// HP: Rogue Lv1 (24+1=25) + 2*(5+1=6) + Ranger 2*(6+1=7) = 25 + 12 + 14 = 51
		expect(sheet.stats.max_hp).toBe(51);
		// MP: Rogue Lv1 (6+0=6) + 2*(2) + Ranger 2*(2) = 14
		expect(sheet.stats.max_mp).toBe(14);
		// Defences: max(+1 Fort/+2 Ref, +2 Fort/+1 Ref) -> +2 Fort, +2 Ref, 0 Will
		expect(sheet.stats.defences.breakdown.class).toEqual({ ref: 2, fort: 2, will: 0 });
		// Initiative: uses base/primary (starting) class die (Rogue 1d6, ignoring multiclass Ranger 1d8)
		expect(sheet.stats.init_die).toBe('d6');
		// Skills: Rogue base 8 + Int 0 = 8 slots; Survival from Ranger is now a class skill
		expect(sheet.skills.slots_total).toBe(8);
		expect(sheet.skills.list.find((s) => s.name === 'Survival')?.class_skill).toBe(true);
		// Starting technicks: Rogue's 2 + chosen Point Blank Shot; unchosen Armour Proficiency (Light) added to bonus_pool
		expect(sheet.technicks.starting).toContain('Point Blank Shot');
		expect(sheet.technicks.bonus_pool).toContain('Armour Proficiency (Light)');
		// Slots: Char technicks (Lv5 -> 3), Class bonus (Rogue 3//2=1 + Ranger 2//2=1 -> 2), Talents (Rogue 2 + Ranger 1 -> 3)
		expect(sheet.technicks.character_slots_total).toBe(3);
		expect(sheet.technicks.class_bonus_slots_total).toBe(2);
		expect(sheet.talents.slots_total).toBe(3);
		expect(sheet.talents.by_class).toHaveLength(2);
		expect(sheet.talents.by_class[0].slots_total).toBe(2);
		expect(sheet.talents.by_class[1].slots_total).toBe(1);

		// Minimum 1 MP/level even with negative Mnd modifier & Lv 1 multiclass bonus pool gating
		const lowMndSheet = calculateCharacterSheet(
			{
				level: 3,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 14, int: 10, mnd: 6, chr: 10 },
				classes: [
					{ class_id: 10, class_name: 'Rogue', level: 2 },
					{
						class_id: 11,
						class_name: 'Ranger',
						level: 1,
						starting_technick_choice: 'Point Blank Shot'
					}
				]
			},
			{
				cls: rogue,
				classesCatalog: [rogue, ranger],
				technicksCatalog: [
					{
						id: 1,
						source_id: 'book-1',
						name: 'Point Blank Shot',
						prerequisites: ['Agi 17']
					}
				]
			}
		);
		// MP: Rogue Lv1 (6 + -2 = 4) + Rogue Lv2 (min 1) + Ranger Lv1 (min 1) = 6
		expect(lowMndSheet.stats.max_mp).toBe(6);
		// Ranger is Lv 1 (0 bonus technick slots), so Ranger's bonus technicks are not in bonus_pool
		expect(lowMndSheet.technicks.bonus_pool).toContain('Dodge');
		expect(lowMndSheet.technicks.bonus_pool).not.toContain('Precise Shot');
		// Prerequisite warning for multiclass starting technick
		expect(
			lowMndSheet.warnings.some(
				(w) => w.includes('Point Blank Shot') && w.includes('prerequisites')
			)
		).toBe(true);

		// Reverse class order: Ranger primary (1d8) + Rogue multiclass (1d6) -> d8
		// and Improved Initiative steps down from the primary class's die (d8 -> d6)
		const rangerPrimary = calculateCharacterSheet(
			{
				level: 3,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 12, agi: 14, int: 10, mnd: 10, chr: 10 },
				classes: [
					{ class_id: 11, class_name: 'Ranger', level: 2 },
					{ class_id: 10, class_name: 'Rogue', level: 1 }
				]
			},
			{ cls: ranger, classesCatalog: [ranger, rogue] }
		);
		expect(rangerPrimary.stats.init_die).toBe('d8');

		const rangerPrimaryImproved = calculateCharacterSheet(
			{
				level: 3,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 12, agi: 14, int: 10, mnd: 10, chr: 10 },
				classes: [
					{ class_id: 11, class_name: 'Ranger', level: 2 },
					{ class_id: 10, class_name: 'Rogue', level: 1 }
				],
				character_technicks: ['Improved Initiative']
			},
			{ cls: ranger, classesCatalog: [ranger, rogue] }
		);
		expect(rangerPrimaryImproved.stats.init_die).toBe('d6');
	});

	it('covers review fixes: >20 classes rejection, Armor US spelling, per-class bonus technick capacity, effects engine edge cases, Ward emoji hash, classless restore, quick-create equipment, and class ID matching', () => {
		// 1. Shared non-ASCII Ward emoji equipage source key (matches Python _equipage_source_key)
		expect(getEquipageSourceKey({ name: 'Ward 🛡', category: 'Accessories' })).toBe('ward-200231ee');

		// 2. Reject > 20 distinct classes before calculating stats
		const twentyOneClasses = Array.from({ length: 21 }, (_, idx) => ({
			class_id: idx + 1,
			class_name: `Class ${idx + 1}`,
			level: 1
		}));
		expect(() => calculateCharacterSheet({ level: 20, classes: twentyOneClasses })).toThrow(
			/distinct classes/i
		);

		// 3. US-spelling "Heavy Armor" selected as equipped_armour and effects applied while second armor excluded
		const armorSheet = calculateCharacterSheet({
			level: 2,
			attribute_method: 'manual',
			base_attributes: { str: 12, vit: 10, agi: 12, int: 10, mnd: 10, chr: 10 },
			equipment: [
				{
					id: 601,
					name: 'Aegis Plate',
					category: 'Heavy Armor',
					cost_value: 500,
					bulk_value: 4,
					reflex_bonus: '+1',
					damage_reduction: '4',
					quantity: 1,
					equipped: true,
					description: 'You gain +2 to Fortitude Defence.'
				},
				{
					id: 602,
					name: 'Backup Mail',
					category: 'Light Armor',
					cost_value: 150,
					bulk_value: 2,
					reflex_bonus: '+2',
					damage_reduction: '1',
					quantity: 1,
					equipped: true,
					description: 'You gain +3 to Will Defence.'
				}
			]
		});
		expect(armorSheet.equipment.equipped_armour?.name).toBe('Aegis Plate');
		expect(
			armorSheet.effects.some((e) => e.source_name === 'Aegis Plate' && e.target === 'fort')
		).toBe(true);
		expect(armorSheet.effects.some((e) => e.source_name === 'Backup Mail')).toBe(false);

		// 4. Per-class bonus technick pool & capacity assignment validation
		const clsA: ClassOption = {
			id: 21,
			source_id: 'b1',
			name: 'Blade',
			bonus_technicks: ['Power Attack', 'Cleave']
		};
		const clsB: ClassOption = {
			id: 22,
			source_id: 'b1',
			name: 'Sage',
			bonus_technicks: ['MP Up', 'Spell Focus']
		};
		const badPoolSheet = calculateCharacterSheet(
			{
				level: 4,
				classes: [
					{ class_id: 21, class_name: 'Blade', level: 2 },
					{ class_id: 22, class_name: 'Sage', level: 2 }
				],
				class_bonus_technicks: ['Power Attack', 'Cleave']
			},
			{ cls: clsA, classesCatalog: [clsA, clsB] }
		);
		expect(badPoolSheet.technicks.class_bonus_slots_total).toBe(2);
		expect(badPoolSheet.warnings.some((w) => w.includes("each class's bonus technick pool"))).toBe(
			true
		);

		const okPoolSheet = calculateCharacterSheet(
			{
				level: 4,
				classes: [
					{ class_id: 21, class_name: 'Blade', level: 2 },
					{ class_id: 22, class_name: 'Sage', level: 2 }
				],
				class_bonus_technicks: ['Power Attack', 'MP Up']
			},
			{ cls: clsA, classesCatalog: [clsA, clsB] }
		);
		expect(okPoolSheet.warnings.some((w) => w.includes("each class's bonus technick pool"))).toBe(
			false
		);

		// 5. Effects engine: passive + conditional same stat get distinct stable IDs; immunity stops before following grant; Max MP grant + separate spend clause
		const effectsList = previewEntryEffects({
			sourceType: 'equipage',
			name: 'Ward 🛡',
			description:
				'You gain +1 to Reflex Defence. While flanking, you gain +2 to Reflex Defence. You gain immunity to Poison and Blind and you gain +2 DR. You gain +5 Max MP, and you may spend 2 MP to reroll.'
		});
		const refEffects = effectsList.filter((e) => e.target === 'ref');
		expect(refEffects).toHaveLength(2);
		expect(new Set(refEffects.map((e) => e.id)).size).toBe(2);
		expect(refEffects.some((e) => e.active && !e.toggleable && e.value === 1)).toBe(true);
		expect(refEffects.some((e) => !e.active && e.toggleable && e.value === 2)).toBe(true);

		const immEffects = effectsList.filter((e) => e.target === 'immunity');
		expect(immEffects.map((e) => e.skill_name?.toLowerCase())).toEqual(['poison', 'blind']);
		expect(effectsList.some((e) => e.target === 'dr' && e.value === 2)).toBe(true);
		expect(effectsList.some((e) => e.target === 'mp' && e.value === 5)).toBe(true);

		const spendOnly = previewEntryEffects({
			sourceType: 'technick',
			name: 'Mana Burn',
			description: 'Spend 4 MP to deal fire damage.'
		});
		expect(spendOnly.some((e) => e.target === 'mp')).toBe(false);

		// 6. Classless saved record restores empty classes and keeps saved level; new build keeps default first class
		const newDefaults = createDefaultBuildData({ classes: [clsA] });
		expect(newDefaults.classes).toHaveLength(1);

		const classlessRecord: CharacterFullRecord = {
			id: 'char-classless',
			user_id: 'user-1',
			name: 'Wanderer',
			level: 5,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 40,
			max_mp: 10,
			init_bonus: 'd8',
			data: {
				equipment: [
					{
						name: 'Blessed Ankh',
						category: 'Accessories',
						quantity: 1,
						equipped: true,
						description: 'You gain +5 Max HP.'
					}
				]
			},
			created_at: '2026-01-01T00:00:00Z',
			updated_at: '2026-01-01T00:00:00Z'
		};
		const restoredClassless = extractBuildDataFromRecord(classlessRecord, { classes: [clsA] });
		expect(restoredClassless.classes).toEqual([]);
		expect(restoredClassless.level).toBe(5);
		expect(restoredClassless.is_quick_create).toBe(true);

		// 7. Class identity matcher keeps distinct IDs with same name separate
		expect(
			matchesClassEntry({ class_id: 1, class_name: 'Warrior' }, { id: 2, name: 'Warrior' })
		).toBe(false);
		expect(
			matchesClassEntry({ class_id: 2, class_name: 'Warrior' }, { id: 2, name: 'Warrior' })
		).toBe(true);
		expect(
			matchesClassEntry({ class_id: null, class_name: 'Warrior' }, { id: 2, name: 'Warrior' })
		).toBe(true);
	});

	it('categorizes all equipped slots (weapons, armour, shield, accessories, tomes, other) and computes free hands & unarmed strike', () => {
		const smallRace: RaceOption = {
			id: 10,
			source_id: 'src',
			name: 'Halfling',
			metadata: { size: 'Small' }
		};

		// 1. Empty hands default to Unarmed Strike (Medium 1d4, Small 1d3, Brawler stepping)
		const bareHandsMedium = calculateCharacterSheet({
			level: 4,
			attribute_method: 'manual',
			base_attributes: { str: 16, vit: 12, agi: 12, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['Unarmed'],
			character_technicks: ['Brawler I', 'Brawler II']
		});
		expect(bareHandsMedium.equipment.free_hands).toBe(2);
		expect(bareHandsMedium.equipment.unarmed_strike.damage_die).toBe('1d8');
		expect(bareHandsMedium.equipment.unarmed_strike.damage_mod).toBe(3);
		expect(bareHandsMedium.equipment.unarmed_strike.attack_mod).toBe(10); // floor(4/2) + 3 Str + 5 Trained
		expect(bareHandsMedium.equipment.unarmed_strike.brawler_tier).toBe(2);
		expect(bareHandsMedium.equipment.unarmed_strike.provokes_counterattack).toBe(false);

		const bareHandsSmall = calculateCharacterSheet(
			{
				level: 1,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 16, int: 10, mnd: 10, chr: 10 },
				character_technicks: ['Agile Manoeuvres']
			},
			{ race: smallRace }
		);
		expect(bareHandsSmall.equipment.free_hands).toBe(2);
		expect(bareHandsSmall.equipment.unarmed_strike.damage_die).toBe('1d3');
		expect(bareHandsSmall.equipment.unarmed_strike.attack_mod).toBe(3); // Agi mod via Agile Manoeuvres
		expect(bareHandsSmall.equipment.unarmed_strike.uses_agi).toBe(true);
		expect(bareHandsSmall.equipment.unarmed_strike.provokes_counterattack).toBe(true);

		// 2. Full equipped loadout showcasing weapons (including Whip), armour, 2 accessories, tome, and other slots
		const loadedSheet = calculateCharacterSheet({
			level: 3,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 12, agi: 14, int: 12, mnd: 12, chr: 10 },
			equipment: [
				{
					name: 'Thorn Lash',
					category: 'Whips',
					size: 'Small',
					damage: '1d4+1',
					damage_type: 'Slashing',
					cost_value: 3100,
					bulk_value: 0.1,
					quantity: 1,
					equipped: true
				},
				{
					name: 'Brigandine',
					category: 'Light Armour',
					reflex_bonus: '3',
					damage_reduction: '6',
					cost_value: 300,
					bulk_value: 1,
					quantity: 1,
					equipped: true
				},
				{
					name: "Thieves' Gloves",
					category: 'Accessories',
					slot: 'Hands',
					cost_value: 1800,
					bulk_value: 0,
					quantity: 1,
					equipped: true
				},
				{
					name: 'Olympian Belt',
					category: 'Accessories',
					slot: 'Waist',
					cost_value: 2400,
					bulk_value: 0,
					quantity: 1,
					equipped: true
				},
				{
					name: 'Book of Elements',
					category: 'Tomes',
					fields_of_study: 'Arcane',
					cost_value: 1900,
					bulk_value: 0.1,
					quantity: 1,
					equipped: true
				},
				{
					name: 'Gilded Volto',
					category: 'Masks',
					cost_value: 1000,
					bulk_value: 0,
					quantity: 1,
					equipped: true
				},
				{
					name: 'Backpack Potion',
					category: 'Potions',
					cost_value: 50,
					bulk_value: 0.1,
					quantity: 2,
					equipped: false
				}
			]
		});

		expect(loadedSheet.equipment.equipped_weapons.map((w) => w.name)).toEqual(['Thorn Lash']);
		expect(loadedSheet.equipment.equipped_armour?.name).toBe('Brigandine');
		expect(loadedSheet.equipment.equipped_shield).toBeNull();
		expect(loadedSheet.equipment.equipped_accessories.map((a) => a.name)).toEqual([
			"Thieves' Gloves",
			'Olympian Belt'
		]);
		expect(loadedSheet.equipment.equipped_tomes.map((t) => t.name)).toEqual(['Book of Elements']);
		expect(loadedSheet.equipment.equipped_other.map((o) => o.name)).toEqual(['Gilded Volto']);
		// 1-handed weapon equipped, no shield => 1 empty hand left for Unarmed Strike
		expect(loadedSheet.equipment.free_hands).toBe(1);

		// 3. Handedness for weapons: bows always 2H; larger weapons 2H below 15 Str and 1H at 15+ Str
		expect(getWeaponHandsRequired({ category: 'Bows', size: 'Medium' }, 'Medium', 18)).toBe(2);
		expect(getWeaponHandsRequired({ category: 'Polearms', size: 'Large' }, 'Medium', 14)).toBe(2);
		expect(getWeaponHandsRequired({ category: 'Polearms', size: 'Large' }, 'Medium', 15)).toBe(1);
		expect(getWeaponHandsRequired({ category: 'Swords', size: 'Large' }, 'Medium', 14)).toBe(2);
		expect(getWeaponHandsRequired({ category: 'Swords', size: 'Large' }, 'Medium', 15)).toBe(1);
		expect(getWeaponHandsRequired({ category: 'Swords', size: 'Medium' }, 'Medium', 10)).toBe(1);
		expect(getWeaponHandsRequired({ category: 'Crossbows', size: 'Small' }, 'Medium', 10)).toBe(1);
		expect(getWeaponHandsRequired({ category: 'Crossbows', size: 'Medium' }, 'Medium', 10)).toBe(1);
		expect(getWeaponHandsRequired({ category: 'Crossbows', size: 'Large' }, 'Medium', 14)).toBe(2);
		expect(getWeaponHandsRequired({ category: 'Crossbows', size: 'Large' }, 'Medium', 15)).toBe(1);
	});

	it('deducts gil on buy, blocks unaffordable purchases, and preserves gil on give', () => {
		const sword = {
			name: 'Iron Sword',
			category: 'Swords',
			cost: '400',
			cost_value: 400,
			bulk_value: 1,
			quantity: 1,
			equipped: false
		};

		// Buying deducts cost from gil
		const bought = applyEquipmentAcquisition({
			equipment: [],
			currentGold: 750,
			item: sword,
			mode: 'buy'
		});
		expect(bought.ok).toBe(true);
		expect(bought.gold_current).toBe(350);
		expect(bought.cost).toBe(400);
		expect(bought.equipment).toHaveLength(1);
		expect(bought.equipment[0].quantity).toBe(1);

		// Buying again without enough gil fails without mutating equipment or gil
		const cantAfford = applyEquipmentAcquisition({
			equipment: bought.equipment,
			currentGold: bought.gold_current,
			item: sword,
			mode: 'buy'
		});
		expect(cantAfford.ok).toBe(false);
		expect(cantAfford.gold_current).toBe(350);
		expect(cantAfford.equipment[0].quantity).toBe(1);

		// Giving adds/increments item without deducting any gil (even when cost > currentGold)
		const given = applyEquipmentAcquisition({
			equipment: bought.equipment,
			currentGold: bought.gold_current,
			item: sword,
			mode: 'give'
		});
		expect(given.ok).toBe(true);
		expect(given.gold_current).toBe(350);
		expect(given.cost).toBe(0);
		expect(given.equipment).toHaveLength(1);
		expect(given.equipment[0].quantity).toBe(2);
	});

	it('applies Last Arc Shield size rules, STR 15 1-handed rule, automatic bulk, attack_bonus, and Shield Proficiency penalties', () => {
		const smallRace: RaceOption = {
			id: 21,
			source_id: 'src',
			name: 'Halfling',
			metadata: { size: 'Small' }
		};

		// Light Shields (1 or 2 sizes smaller than Medium)
		const pelta = classifyShieldForWielder({ size: 'Tiny' }, 'Medium', 10);
		expect(pelta.size_class).toBe('light');
		expect(pelta.must_use_light_skill).toBe(true);
		expect(pelta.allowed_skills).toEqual(['Light Weapon']);
		expect(pelta.bulk).toBe(0.1);
		expect(pelta.hands_required).toBe(1);

		const targe = classifyShieldForWielder({ size: 'Small' }, 'Medium', 10);
		expect(targe.size_class).toBe('light');
		expect(targe.must_use_light_skill).toBe(false);
		expect(targe.allowed_skills).toEqual(['Light Weapon', '1-Handed']);
		expect(targe.bulk).toBe(0.1);

		// Standard Shield (same size as wielder)
		const heater = classifyShieldForWielder({ size: 'Medium' }, 'Medium', 10);
		expect(heater.size_class).toBe('standard');
		expect(heater.allowed_skills).toEqual(['1-Handed']);
		expect(heater.bulk).toBe(1);
		expect(heater.hands_required).toBe(1);

		// Small wielder: Small shield is Standard (1 Bulk), Medium shield is Heavy (2 Bulk)
		expect(classifyShieldForWielder({ size: 'Small' }, 'Small', 10).size_class).toBe('standard');
		expect(classifyShieldForWielder({ size: 'Medium' }, 'Small', 12).size_class).toBe('heavy');
		expect(getShieldHandsRequired({ size: 'Medium' }, 'Small', 12)).toBe(2);
		expect(getShieldHandsRequired({ size: 'Medium' }, 'Small', 15)).toBe(1);

		// Heavy Shield (Large for Medium): STR < 15 => 2-Handed (2H); STR >= 15 => 1-Handed or 2-Handed (1H)
		const pridwenLowStr = classifyShieldForWielder({ size: 'Large' }, 'Medium', 14);
		expect(pridwenLowStr.size_class).toBe('heavy');
		expect(pridwenLowStr.can_use_one_handed_with_str).toBe(false);
		expect(pridwenLowStr.allowed_skills).toEqual(['2-Handed']);
		expect(pridwenLowStr.bulk).toBe(2);
		expect(pridwenLowStr.hands_required).toBe(2);

		const pridwenHighStr = classifyShieldForWielder({ size: 'Large' }, 'Medium', 15);
		expect(pridwenHighStr.size_class).toBe('heavy');
		expect(pridwenHighStr.can_use_one_handed_with_str).toBe(true);
		expect(pridwenHighStr.allowed_skills).toEqual(['1-Handed', '2-Handed']);
		expect(pridwenHighStr.hands_required).toBe(1);

		// Proficient character with Heavy Shield (Pridwen +5) and STR 16
		const profSheet = calculateCharacterSheet({
			level: 4,
			attribute_method: 'manual',
			base_attributes: { str: 16, vit: 12, agi: 10, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['1-Handed'],
			character_technicks: ['Shield Proficiency'],
			equipment: [
				{
					name: 'Pridwen',
					category: 'Shields',
					cost: '30,700',
					cost_value: 30700,
					attack_bonus: '+5',
					size: 'Large',
					bulk_value: 0,
					quantity: 1,
					equipped: true
				}
			]
		});
		expect(profSheet.equipment.shield_proficient).toBe(true);
		expect(profSheet.equipment.bulk_total).toBe(2);
		expect(profSheet.equipment.free_hands).toBe(1);
		const block = profSheet.equipment.equipped_shield_block!;
		expect(block.size_class).toBe('heavy');
		expect(block.proficient).toBe(true);
		expect(block.proficiency_penalty).toBe(0);
		expect(block.cumulative_block_penalty).toBe(-5);
		expect(block.skill_name).toBe('1-Handed');
		// floor(4/2)=2 + Str(+3) + Trained(+5) + Shield(+5) = +15
		expect(block.block_mod).toBe(15);
		expect(block.consecutive_block_mods).toEqual([15, 10, 5]);

		// Override to 2-Handed skill
		const twoHandedOpt = getShieldBlockSummary(
			profSheet.equipment.equipped_shield!,
			profSheet,
			'2-Handed'
		);
		expect(twoHandedOpt.skill_name).toBe('2-Handed');
		expect(twoHandedOpt.block_mod).toBe(10); // 2 + 3 + 0 + 5

		// Non-proficient Small character with Tiny Light Shield (Orcish Madu +1)
		const unprofSmall = calculateCharacterSheet(
			{
				level: 2,
				attribute_method: 'manual',
				base_attributes: { str: 10, vit: 10, agi: 16, int: 10, mnd: 10, chr: 10 },
				trained_skills: ['Light Weapon'],
				equipment: [
					{
						name: 'Orcish Madu',
						category: 'Shields',
						cost: '1,300',
						cost_value: 1300,
						attack_bonus: '+1',
						size: 'Tiny',
						bulk_value: 0,
						quantity: 1,
						equipped: true
					}
				]
			},
			{ race: smallRace }
		);
		expect(unprofSmall.equipment.shield_proficient).toBe(false);
		expect(unprofSmall.equipment.bulk_total).toBe(0.1);
		const smallBlock = unprofSmall.equipment.equipped_shield_block!;
		expect(smallBlock.size_class).toBe('light');
		expect(smallBlock.must_use_light_skill).toBe(false); // 1 size smaller than Small
		expect(smallBlock.allowed_skills).toEqual(['Light Weapon', '1-Handed']);
		expect(smallBlock.skill_name).toBe('Light Weapon');
		// floor(2/2)=1 + Agi(+3) + Trained(+5) + Shield(+1) - Non-prof(5) = +5
		expect(smallBlock.block_mod).toBe(5);
		expect(smallBlock.cumulative_block_penalty).toBe(-10);
		expect(smallBlock.consecutive_block_mods).toEqual([5, -5, -15]);

		// Switching Light Shield skill between Light Weapon and 1-Handed mirrors weapon skill switching
		const oneHandedSmallBlock = getShieldBlockSummary(
			unprofSmall.equipment.equipped_shield!,
			unprofSmall,
			'1-Handed'
		);
		expect(oneHandedSmallBlock.skill_name).toBe('1-Handed');
		// floor(2/2)=1 + Str(0) + Untrained(0) + Shield(+1) - Non-prof(5) = -3
		expect(oneHandedSmallBlock.block_mod).toBe(-3);
		expect(oneHandedSmallBlock.skill_options).toEqual([
			{ skill_name: 'Light Weapon', block_mod: 5, trained: true },
			{ skill_name: '1-Handed', block_mod: -3, trained: false }
		]);

		// Light Shield (Small for Medium) with equal Str/Agi tie-breaks toward Light Weapon when Weapon Finesse is taken
		const tieSheet = calculateCharacterSheet({
			level: 2,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 10, agi: 14, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['Light Weapon', '1-Handed'],
			character_technicks: ['Shield Proficiency', 'Weapon Finesse'],
			equipment: [
				{
					name: 'Spiked Pavis',
					category: 'Shields',
					attack_bonus: '+1',
					size: 'Small',
					cost_value: 3100,
					bulk_value: 0,
					quantity: 1,
					equipped: true
				}
			]
		});
		expect(tieSheet.equipment.equipped_shield_block?.allowed_skills).toEqual([
			'Light Weapon',
			'1-Handed'
		]);
		expect(tieSheet.equipment.equipped_shield_block?.skill_name).toBe('Light Weapon');
		expect(
			getShieldBlockSummary(tieSheet.equipment.equipped_shield!, tieSheet, '1-Handed').skill_name
		).toBe('1-Handed');
	});

	it('applies the shared 15+ Str oversized one-handed rule to larger weapons and crossbows, with bows as the only outlier', () => {
		const lowStrSheet = calculateCharacterSheet({
			level: 4,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 10, agi: 12, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['1-Handed', '2-Handed', 'Ranged'],
			equipment: [
				{
					name: 'Greatsword',
					category: 'Swords',
					size: 'Large',
					damage: '2d6',
					cost_value: 500,
					bulk_value: 2,
					quantity: 1,
					equipped: true
				}
			]
		});
		expect(lowStrSheet.equipment.free_hands).toBe(0);
		const lowStrGs = getWeaponAttackSummary(lowStrSheet.equipment.equipped_weapons[0], lowStrSheet);
		expect(lowStrGs.hands_required).toBe(2);
		expect(lowStrGs.can_use_one_handed_with_str).toBe(false);
		expect(lowStrGs.allowed_skills).toEqual(['2-Handed']);
		expect(lowStrGs.damage_mod).toBe(4); // 2x Str (+2)

		const highStrSheet = calculateCharacterSheet({
			level: 4,
			attribute_method: 'manual',
			base_attributes: { str: 16, vit: 10, agi: 12, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['1-Handed', 'Ranged'],
			equipment: [
				{
					name: 'Greatsword',
					category: 'Swords',
					size: 'Large',
					damage: '2d6',
					cost_value: 500,
					bulk_value: 2,
					quantity: 1,
					equipped: true
				}
			]
		});
		// STR 16 wields Large Greatsword in 1 hand -> 1 free hand remains
		expect(highStrSheet.equipment.free_hands).toBe(1);
		const highStrGs1H = getWeaponAttackSummary(
			highStrSheet.equipment.equipped_weapons[0],
			highStrSheet
		);
		expect(highStrGs1H.hands_required).toBe(1);
		expect(highStrGs1H.can_use_one_handed_with_str).toBe(true);
		expect(highStrGs1H.allowed_skills).toEqual(['1-Handed', '2-Handed']);
		expect(highStrGs1H.skill_name).toBe('1-Handed');
		expect(highStrGs1H.damage_mod).toBe(3); // 1x Str (+3)

		const highStrGs2H = getWeaponAttackSummary(
			highStrSheet.equipment.equipped_weapons[0],
			highStrSheet,
			'2-Handed'
		);
		expect(highStrGs2H.skill_name).toBe('2-Handed');
		expect(highStrGs2H.damage_mod).toBe(6); // 2x Str (+3)

		// Crossbows follow size + 15+ Str; Bows always require 2 hands
		const largeXbowLow = getWeaponAttackSummary(
			{ name: 'Arbalest', category: 'Crossbows', size: 'Large', damage: '2d8' },
			lowStrSheet
		);
		expect(largeXbowLow.hands_required).toBe(2);
		expect(largeXbowLow.can_use_one_handed_with_str).toBe(false);

		const largeXbowHigh = getWeaponAttackSummary(
			{ name: 'Arbalest', category: 'Crossbows', size: 'Large', damage: '2d8' },
			highStrSheet
		);
		expect(largeXbowHigh.hands_required).toBe(1);
		expect(largeXbowHigh.can_use_one_handed_with_str).toBe(true);

		const bowHigh = getWeaponAttackSummary(
			{ name: 'Longbow', category: 'Bows', size: 'Medium', damage: '2d6' },
			highStrSheet
		);
		expect(bowHigh.hands_required).toBe(2);
		expect(bowHigh.can_use_one_handed_with_str).toBe(false);
		expect(bowHigh.requires_str_15_for_1h).toBe(false);
	});

	it('never leaks excess equipped armours or shields into equipped_other and respects hydrated sizes for slot conflicts', () => {
		expect(WEAPON_CATEGORIES.has('whips')).toBe(true);

		const sheet = calculateCharacterSheet({
			level: 3,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 12, agi: 12, int: 10, mnd: 10, chr: 10 },
			equipment: [
				{
					id: 701,
					name: 'Brigandine',
					category: 'Light Armour',
					reflex_bonus: '3',
					damage_reduction: '6',
					cost_value: 300,
					bulk_value: 1,
					quantity: 1,
					equipped: true
				},
				{
					id: 702,
					name: 'Chainmail',
					category: 'Heavy Armour',
					reflex_bonus: '4',
					damage_reduction: '8',
					cost_value: 600,
					bulk_value: 2,
					quantity: 1,
					equipped: true
				},
				{
					id: 703,
					name: 'Plate Armor',
					category: 'Heavy Armor',
					reflex_bonus: '5',
					damage_reduction: '10',
					cost_value: 1200,
					bulk_value: 3,
					quantity: 1,
					equipped: true
				},
				{
					id: 704,
					name: 'Buckler',
					category: 'Shields',
					size: 'Small',
					cost_value: 100,
					bulk_value: 0.1,
					quantity: 1,
					equipped: true
				},
				{
					id: 705,
					name: 'Kite Shield',
					category: 'Shields',
					size: 'Medium',
					cost_value: 300,
					bulk_value: 1,
					quantity: 1,
					equipped: true
				},
				{
					id: 706,
					name: 'Gilded Volto',
					category: 'Masks',
					cost_value: 1000,
					bulk_value: 0,
					quantity: 1,
					equipped: true
				}
			]
		});

		expect(sheet.equipment.equipped_armour?.name).toBe('Brigandine');
		expect(sheet.equipment.equipped_shield?.name).toBe('Buckler');
		expect(sheet.equipment.equipped_other.map((i) => i.name)).toEqual(['Gilded Volto']);

		// Hydrated legacy items missing `size` still trigger 2H / Heavy Shield slot conflicts
		const legacyEquipment = [
			{
				id: 801,
				name: 'Longsword',
				category: 'Swords',
				cost_value: 200,
				bulk_value: 1,
				quantity: 1,
				equipped: true
			},
			{
				id: 802,
				name: 'Greatsword',
				category: 'Swords',
				cost_value: 500,
				bulk_value: 2,
				quantity: 1,
				equipped: false
			},
			{
				id: 803,
				name: 'Tower Shield',
				category: 'Shields',
				cost_value: 800,
				bulk_value: 2,
				quantity: 1,
				equipped: false
			}
		];
		const catalog = [
			{
				id: 801,
				source_id: 'book-1',
				name: 'Longsword',
				category: 'Swords',
				cost_value: 200,
				size: 'Medium'
			},
			{
				id: 802,
				source_id: 'book-1',
				name: 'Greatsword',
				category: 'Swords',
				cost_value: 500,
				size: 'Large'
			},
			{
				id: 803,
				source_id: 'book-1',
				name: 'Tower Shield',
				category: 'Shields',
				cost_value: 800,
				size: 'Large'
			}
		];
		const hydrated = hydrateEquipmentFromCatalog(legacyEquipment, catalog);
		const greatswordConflict = detectEquipSlotConflict(hydrated, 1, 'Medium', 12);
		expect(greatswordConflict?.slotGroupLabel).toBe('Hand Slots (Two-Handed)');
		const towerShieldConflict = detectEquipSlotConflict(hydrated, 2, 'Medium', 12);
		expect(towerShieldConflict?.slotGroupLabel).toBe('Hand Slots (Heavy Shield · 2H)');
	});

	it('applies Dual Wield attack penalties to 1H melee weapons in both hands and scales with Dual Wield I-III', () => {
		expect(getDualWieldSummary([])).toEqual({ tier: 0, technick_label: null, penalty: -10 });
		expect(getDualWieldSummary(['Dual Wield I*'])).toEqual({
			tier: 1,
			technick_label: 'Dual Wield I',
			penalty: -5
		});
		expect(getDualWieldSummary(['Dual Wield I', 'Dual Wield II'])).toEqual({
			tier: 2,
			technick_label: 'Dual Wield II',
			penalty: -2
		});
		expect(getDualWieldSummary(['Dual Wield I', 'Dual Wield II', 'Dual Wield III'])).toEqual({
			tier: 3,
			technick_label: 'Dual Wield III',
			penalty: 0
		});

		const longsword = {
			id: 901,
			name: 'Longsword',
			category: 'Swords',
			size: 'Medium',
			damage: '1d8',
			cost_value: 200,
			bulk_value: 1,
			quantity: 1,
			equipped: true
		};
		const dagger = {
			id: 902,
			name: 'Dagger',
			category: 'Knives',
			size: 'Tiny',
			damage: '1d4',
			cost_value: 50,
			bulk_value: 0.1,
			quantity: 1,
			equipped: true
		};

		const baseBuild: Partial<CharacterBuildData> = {
			level: 6,
			attribute_method: 'manual',
			base_attributes: { str: 14, vit: 12, agi: 18, int: 10, mnd: 10, chr: 10 },
			trained_skills: ['1-Handed', 'Light Weapon'],
			equipment: [longsword, dagger],
			play_state: {
				hp_current: 40,
				mp_current: 10,
				break_gauge: 0,
				hero_points_current: 3,
				second_wind_used: 0,
				gold_current: 100,
				xp_current: 0,
				dual_wielding: true
			}
		};

		const noTechSheet = calculateCharacterSheet(baseBuild);
		expect(canDualWieldEquippedWeapons(noTechSheet)).toBe(true);
		expect(noTechSheet.play_state.dual_wielding).toBe(true);

		const swordOff = getWeaponAttackSummary(longsword, noTechSheet, null, { dualWielding: false });
		const swordOn = getWeaponAttackSummary(longsword, noTechSheet, null, { dualWielding: true });
		const daggerOff = getWeaponAttackSummary(dagger, noTechSheet, null, { dualWielding: false });
		const daggerOn = getWeaponAttackSummary(dagger, noTechSheet, null, { dualWielding: true });

		expect(swordOn.dual_wield_applied).toBe(true);
		expect(swordOn.dual_wield_penalty).toBe(-10);
		expect(swordOn.attack_mod).toBe(swordOff.attack_mod - 10);
		expect(daggerOn.dual_wield_applied).toBe(true);
		expect(daggerOn.dual_wield_penalty).toBe(-10);
		expect(daggerOn.attack_mod).toBe(daggerOff.attack_mod - 10);
		expect(daggerOn.skill_options[0].attack_mod).toBe(daggerOff.skill_options[0].attack_mod - 10);

		// Dual Wield I reduces penalty from -10 to -5
		const dw1Sheet = calculateCharacterSheet({
			...baseBuild,
			character_technicks: ['Dual Wield I']
		});
		const dw1Sword = getWeaponAttackSummary(longsword, dw1Sheet, null, { dualWielding: true });
		const dw1Dagger = getWeaponAttackSummary(dagger, dw1Sheet, null, { dualWielding: true });
		expect(dw1Sword.dual_wield_penalty).toBe(-5);
		expect(dw1Sword.attack_mod).toBe(swordOff.attack_mod - 5);
		expect(dw1Dagger.attack_mod).toBe(daggerOff.attack_mod - 5);

		// Dual Wield II reduces penalty to -2
		const dw2Sheet = calculateCharacterSheet({
			...baseBuild,
			character_technicks: ['Dual Wield I', 'Dual Wield II']
		});
		const dw2Sword = getWeaponAttackSummary(longsword, dw2Sheet, null, { dualWielding: true });
		expect(dw2Sword.dual_wield_penalty).toBe(-2);
		expect(dw2Sword.attack_mod).toBe(swordOff.attack_mod - 2);

		// Dual Wield III eliminates penalty (0)
		const dw3Sheet = calculateCharacterSheet({
			...baseBuild,
			character_technicks: ['Dual Wield I', 'Dual Wield II', 'Dual Wield III']
		});
		const dw3Sword = getWeaponAttackSummary(longsword, dw3Sheet, null, { dualWielding: true });
		expect(dw3Sword.dual_wield_applied).toBe(true);
		expect(dw3Sword.dual_wield_penalty).toBe(0);
		expect(dw3Sword.attack_mod).toBe(swordOff.attack_mod);

		// Ranged & 2H weapons never receive melee dual-wield penalties
		const bowOn = getWeaponAttackSummary(
			{ name: 'Longbow', category: 'Bows', size: 'Medium', damage: '2d6' },
			noTechSheet,
			null,
			{ dualWielding: true }
		);
		expect(bowOn.dual_wield_applied).toBe(false);
		expect(bowOn.dual_wield_penalty).toBe(0);

		// Eligibility: stacked pair of 1H melee weapons with free off-hand is eligible; weapon+shield is not
		const pairedDaggersSheet = calculateCharacterSheet({
			...baseBuild,
			equipment: [{ ...dagger, quantity: 2 }]
		});
		expect(canDualWieldEquippedWeapons(pairedDaggersSheet)).toBe(true);

		const swordAndShieldSheet = calculateCharacterSheet({
			...baseBuild,
			equipment: [
				longsword,
				{
					id: 903,
					name: 'Buckler',
					category: 'Shields',
					size: 'Small',
					cost_value: 100,
					bulk_value: 0.1,
					quantity: 1,
					equipped: true
				}
			]
		});
		expect(canDualWieldEquippedWeapons(swordAndShieldSheet)).toBe(false);
	});

	it('enforces the 1 talent tree per class restriction across single-class and multiclass sheets', () => {
		const mageOpt: ClassOption = {
			id: 31,
			source_id: 'core',
			name: 'Mage',
			talent_trees: [
				{
					name: 'Elementalist',
					talents: [{ name: 'Arcane Surge', description: '' }]
				},
				{
					name: 'Stargazer',
					is_supplemental: true,
					source_name: 'Atlas & Gazetteer',
					talents: [{ name: 'Astral Omen', description: '' }]
				}
			]
		};
		const rangerOpt: ClassOption = {
			id: 32,
			source_id: 'core',
			name: 'Ranger',
			talent_trees: [
				{
					name: 'Mariner',
					is_supplemental: true,
					talents: [{ name: 'Sea Legs', description: '' }]
				}
			]
		};

		// Single-class with talents from two different Mage trees produces a restriction warning
		const conflict = calculateCharacterSheet(
			{
				level: 3,
				classes: [{ class_id: 31, class_name: 'Mage', level: 3 }],
				talents: ['Arcane Surge', 'Astral Omen']
			},
			{ cls: mageOpt, classesCatalog: [mageOpt] }
		);
		expect(conflict.talents.by_class[0].used_talent_trees).toEqual(['Elementalist', 'Stargazer']);
		expect(conflict.warnings.some((w) => w.includes('restricted to 1 talent tree'))).toBe(true);

		// Multiclass with 1 tree per class is valid and preserves selected_talent_tree on serialization
		const validMulti = calculateCharacterSheet(
			{
				level: 4,
				classes: [
					{ class_id: 31, class_name: 'Mage', level: 3, talent_tree: 'Stargazer' },
					{ class_id: 32, class_name: 'Ranger', level: 1, talent_tree: 'Mariner' }
				],
				talents: ['Astral Omen', 'Sea Legs']
			},
			{ cls: mageOpt, classesCatalog: [mageOpt, rangerOpt] }
		);
		expect(validMulti.warnings.some((w) => w.includes('restricted to 1 talent tree'))).toBe(false);
		expect(validMulti.classes[0].selected_talent_tree).toBe('Stargazer');
		expect(validMulti.classes[1].selected_talent_tree).toBe('Mariner');
	});

	it('calculates Starting Gold as class base + half level XP above Lv 1 and enforces availability rules', () => {
		expect(calculateStartingGold(1000, 1)).toBe(1000);
		expect(calculateStartingGold(1000, 2)).toBe(1500);
		expect(calculateStartingGold(1000, 3)).toBe(2500);
		expect(calculateStartingGold(1000, 7)).toBe(11500);
		expect(calculateStartingGold(500, 10)).toBe(23000);

		const warrior: ClassOption = {
			id: 4,
			source_id: 'core',
			name: 'Warrior',
			starting_gold: '1,000 gp',
			hit_points: '30+Vit (+6/lv)',
			mana_points: '6+Mnd (+2/lv)',
			defence_bonuses: '+2 Fort, +1 Will',
			initiative: 'd10'
		};

		const lv1 = calculateCharacterSheet(
			{
				level: 1,
				classes: [{ class_id: 4, class_name: 'Warrior', level: 1 }],
				equipment: [
					{
						name: 'Mythril Blade',
						category: 'Swords',
						cost: '1200',
						cost_value: 1200,
						availability: 'Rare',
						bulk_value: 1,
						quantity: 1,
						equipped: true
					}
				]
			},
			{ cls: warrior }
		);
		expect(lv1.equipment.starting_gold).toBe(1000);
		expect(lv1.equipment.gold_remaining).toBe(-200);
		expect(lv1.warnings.some((w) => w.includes('exceeds starting gold (1000 gp)'))).toBe(true);
		expect(
			lv1.warnings.some((w) => w.includes('Level 1 characters are restricted to Common gear'))
		).toBe(true);

		const lv7 = calculateCharacterSheet(
			{
				level: 7,
				classes: [{ class_id: 4, class_name: 'Warrior', level: 7 }],
				equipment: [
					{
						name: 'Mythril Blade',
						category: 'Swords',
						cost: '1200',
						cost_value: 1200,
						availability: 'Rare',
						bulk_value: 1,
						quantity: 1,
						equipped: true
					}
				]
			},
			{ cls: warrior }
		);
		expect(lv7.equipment.starting_gold).toBe(11500);
		expect(lv7.equipment.gold_remaining).toBe(10300);
		expect(lv7.warnings.some((w) => w.includes('exceeds starting gold'))).toBe(false);
		expect(lv7.warnings.some((w) => w.includes('requires GM discretion'))).toBe(true);

		const lv7Approved = calculateCharacterSheet(
			{
				level: 7,
				classes: [{ class_id: 4, class_name: 'Warrior', level: 7 }],
				allow_uncommon_gear: true,
				starting_gold_override: 2500,
				equipment: [
					{
						name: 'Mythril Blade',
						category: 'Swords',
						cost: '1200',
						cost_value: 1200,
						availability: 'Rare',
						bulk_value: 1,
						quantity: 1,
						equipped: true
					}
				]
			},
			{ cls: warrior }
		);
		expect(lv7Approved.equipment.starting_gold).toBe(2500);
		expect(lv7Approved.warnings.some((w) => w.includes('GM discretion'))).toBe(false);
	});

	it('enforces advanced class min_level using only prior lower-tier class levels', () => {
		const bard: ClassOption = {
			id: 1,
			source_id: 'book-1',
			name: 'Bard',
			class_tier: 'base',
			hit_points: '24+Vit (+5/lv)',
			mana_points: '8+Mnd (+3/lv)',
			defence_bonuses: '+2 Ref, +1 Will',
			initiative: 'd8',
			starting_gold: '750 gold',
			talent_trees: []
		};
		const summoner: ClassOption = {
			id: 20,
			source_id: 'book-1',
			name: 'Summoner',
			class_tier: 'advanced',
			hit_points: '5+Vit at each level.',
			mana_points: '3+Mnd at each level.',
			defence_bonuses: '+2 Ref, +4 Will',
			requirements: { min_level: 7 },
			talent_trees: []
		};
		const bladeDancer: ClassOption = {
			id: 21,
			source_id: 'book-1',
			name: 'Blade Dancer',
			class_tier: 'advanced',
			hit_points: '5+Vit at each level.',
			mana_points: '2+Mnd at each level.',
			defence_bonuses: '+2 Ref',
			requirements: { min_level: 7 },
			talent_trees: []
		};

		const underBase = calculateCharacterSheet(
			{
				level: 7,
				classes: [
					{ class_id: 1, class_name: 'Bard', level: 5 },
					{ class_id: 20, class_name: 'Summoner', level: 1 },
					{ class_id: 21, class_name: 'Blade Dancer', level: 1 }
				]
			},
			{ cls: bard, classesCatalog: [bard, summoner, bladeDancer] }
		);
		expect(
			underBase.warnings.some((w) =>
				w.includes(
					'Summoner prerequisite not met: Minimum Character Level: 7 (have 5 prior base/lower-tier levels'
				)
			)
		).toBe(true);
		expect(
			underBase.warnings.some((w) =>
				w.includes(
					'Blade Dancer prerequisite not met: Minimum Character Level: 7 (have 5 prior base/lower-tier levels'
				)
			)
		).toBe(true);

		const valid = calculateCharacterSheet(
			{
				level: 9,
				classes: [
					{ class_id: 1, class_name: 'Bard', level: 7 },
					{ class_id: 20, class_name: 'Summoner', level: 1 },
					{ class_id: 21, class_name: 'Blade Dancer', level: 1 }
				]
			},
			{ cls: bard, classesCatalog: [bard, summoner, bladeDancer] }
		);
		expect(valid.warnings.some((w) => w.includes('Minimum Character Level'))).toBe(false);
	});
});
