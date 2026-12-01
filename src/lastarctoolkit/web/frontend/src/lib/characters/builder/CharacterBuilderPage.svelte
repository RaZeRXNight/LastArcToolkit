<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		fetchCampaigns,
		upsertCampaignCharacterApi,
		type CampaignRecord
	} from '#lib/campaigns/types.js';
	import BuilderStepEquipmentBio from '#lib/characters/builder/BuilderStepEquipmentBio.svelte';
	import BuilderStepRaceClass from '#lib/characters/builder/BuilderStepRaceClass.svelte';
	import BuilderStepStatsSkills from '#lib/characters/builder/BuilderStepStatsSkills.svelte';
	import BuilderStepTechnicksTalents from '#lib/characters/builder/BuilderStepTechnicksTalents.svelte';
	import BuilderSummarySidebar from '#lib/characters/builder/BuilderSummarySidebar.svelte';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		ATTRIBUTE_SUMMARY,
		POINT_BUY_BUDGET,
		POINT_BUY_COSTS,
		POINT_BUY_MAX_SCORE,
		POINT_BUY_MIN_SCORE,
		STANDARD_ARRAY,
		calculateAttributeModifier,
		calculateCharacterSheet,
		createDefaultBuildData,
		evaluatePrerequisites,
		extractBuildDataFromRecord,
		formatSignedModifier,
		parseBulkValue,
		parseClassRules,
		parseCostValue,
		parseRaceRules,
		rollAttributePairs,
		serializeBuildDataToPayload
	} from '#lib/characters/calculator.js';
	import CompendiumEntrySheet, {
		resolveEquipageCompendiumEntry,
		resolveMagickCompendiumEntry,
		resolvePerformanceCompendiumEntry,
		resolveSkillCompendiumEntry,
		resolveTechnickCompendiumEntry
	} from '#lib/characters/CompendiumEntrySheet.svelte';
	import {
		createCharacterFullApi,
		fetchCharacterById,
		fetchCharacterOptionsSection,
		updateCharacterFullApi,
		type AttributeKey,
		type CharacterBuildData,
		type CharacterBuilderOptions,
		type CharacterEquipmentItem,
		type ComputedSkillEntry,
		type EquipageOption,
		type MagickOption,
		type PerformanceOption,
		type TechnickOption
	} from '#lib/characters/types.js';
	import type { CompendiumEntry, ElementType } from '#lib/compendium/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { cn } from '#lib/utils.js';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		ArrowRight01Icon,
		CheckmarkCircle02Icon,
		DiceFaces05Icon,
		MinusSignIcon,
		PlusSignIcon,
		SparklesIcon,
		Tick02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	const BUILDER_STEPS = [
		{ step: 1, id: 'generate', short: '1. Generate', title: 'Step 1: Generate Attributes' },
		{ step: 2, id: 'race', short: '2. Race', title: 'Step 2: Select Your Race' },
		{ step: 3, id: 'class', short: '3. Class', title: 'Step 3: Choose Your Class' },
		{ step: 4, id: 'assign', short: '4. Assign', title: 'Step 4: Assign Attributes' },
		{ step: 5, id: 'stats', short: '5. Statistics', title: 'Step 5: Calculate Statistics' },
		{ step: 6, id: 'skills', short: '6. Skills', title: 'Step 6: Select Skills' },
		{ step: 7, id: 'technicks', short: '7. Technicks', title: 'Step 7: Select Technicks' },
		{ step: 8, id: 'talents', short: '8. Talents', title: 'Step 8: Select a Talent' },
		{ step: 9, id: 'equipment', short: '9. Equipment', title: 'Step 9: Starting Equipment' },
		{ step: 10, id: 'finish', short: '10. Finish', title: 'Step 10: Finishing Touches' }
	] as const;

	const MULTI_TAKE_TECHNICKS = new Set([
		'arcane study',
		'bardic study',
		'channel',
		'extra second wind',
		'improved initiative',
		'linguist',
		'skill focus',
		'skill training',
		'weapon proficiency'
	]);

	let options = $state.raw<CharacterBuilderOptions>({
		races: [],
		classes: [],
		skills: [],
		technicks: [],
		magick: [],
		performances: [],
		equipage: []
	});
	let campaigns = $state.raw<CampaignRecord[]>([]);

	let editingCharacterId = $state<string | null>(null);
	let selectedCampaignId = $state<string>('');
	let currentStep = $state<number>(1);

	let build = $state<CharacterBuildData>(createDefaultBuildData());

	let loading = $state(true);
	let deferredLoading = $state(false);
	let saving = $state(false);
	let errorMessage = $state<string | null>(null);
	let statusMessage = $state<string | null>(null);

	// Step filter states
	let skillSearch = $state('');
	let skillOnlyClass = $state(true);
	let technickSearch = $state('');
	let technickOnlyMet = $state(false);
	let technickTab = $state<'character' | 'class_bonus'>('character');
	let equipSearch = $state('');
	let equipCategory = $state('all');
	let equipSectionTab = $state<'shop' | 'spells' | 'performances'>('shop');
	let spellSearch = $state('');
	let perfSearch = $state('');
	let customRollInputs = $state<[number, number, number]>([10, 8, 6]);

	// Compendium slide-over sheet state
	let compendiumSheetOpen = $state(false);
	let compendiumSheetType = $state<ElementType | null>(null);
	let compendiumSheetEntry = $state.raw<CompendiumEntry | null>(null);

	function openCompendiumEntry(type: ElementType, entry: CompendiumEntry) {
		compendiumSheetType = type;
		compendiumSheetEntry = entry;
		compendiumSheetOpen = true;
	}

	function inspectSkill(skillOrName: ComputedSkillEntry | string) {
		openCompendiumEntry('skills', resolveSkillCompendiumEntry(skillOrName, options));
	}

	function inspectTechnick(techOrName: TechnickOption | string) {
		openCompendiumEntry('technicks', resolveTechnickCompendiumEntry(techOrName, options));
	}

	function inspectEquipage(item: CharacterEquipmentItem | EquipageOption) {
		openCompendiumEntry('equipage', resolveEquipageCompendiumEntry(item, options));
	}

	function inspectMagick(spellOrName: MagickOption | string) {
		openCompendiumEntry('magick', resolveMagickCompendiumEntry(spellOrName, options));
	}

	function inspectPerformance(perfOrName: PerformanceOption | string) {
		openCompendiumEntry('performances', resolvePerformanceCompendiumEntry(perfOrName, options));
	}

	let selectedRace = $derived(
		options.races.find((r) => r.id === build.race_id) ??
			options.races.find((r) => r.name === build.race_name) ??
			null
	);
	let selectedClass = $derived(
		options.classes.find((c) => c.id === build.class_id) ??
			options.classes.find((c) => c.name === build.class_name) ??
			null
	);

	let raceRules = $derived(parseRaceRules(selectedRace));
	let classRules = $derived(parseClassRules(selectedClass));

	let sheet = $derived(
		calculateCharacterSheet(build, {
			race: selectedRace,
			cls: selectedClass,
			skillsCatalog: options.skills,
			technicksCatalog: options.technicks
		})
	);

	let equipCategories = $derived.by(() => {
		const cats: string[] = [];
		for (const item of options.equipage) {
			if (item.category && !cats.includes(item.category)) {
				cats.push(item.category);
			}
		}
		return cats.sort();
	});

	let filteredSkills = $derived.by(() => {
		const q = skillSearch.trim().toLowerCase();
		return sheet.skills.list.filter((sk) => {
			if (skillOnlyClass && !sk.class_skill && !sk.trained) return false;
			if (q) {
				const hay = `${sk.name} ${sk.attribute} ${sk.description}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});
	});

	let filteredCharacterTechnicks = $derived.by(() => {
		const q = technickSearch.trim().toLowerCase();
		return options.technicks.filter((t) => {
			const prereq = evaluatePrerequisites(t.prerequisites, {
				level: sheet.level,
				finalAttributes: sheet.attributes,
				trainedSkills: sheet.skills.trained_skills,
				activeTechnicks: sheet.technicks.all,
				selectedTalents: sheet.talents.selected
			});
			if (technickOnlyMet && !prereq.met) return false;
			if (q) {
				const hay =
					`${t.name} ${t.description ?? ''} ${(t.prerequisites ?? []).join(' ')}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});
	});

	let filteredClassBonusTechnicks = $derived.by(() => {
		const bonusSet = new Set(classRules.bonus_technicks.map((b) => b.toLowerCase()));
		const q = technickSearch.trim().toLowerCase();
		return options.technicks.filter((t) => {
			const baseName = t.name.toLowerCase();
			const isEligible =
				bonusSet.has(baseName) ||
				[...bonusSet].some(
					(b) => b.startsWith('weapon proficiency') && baseName === 'weapon proficiency'
				);
			if (!isEligible) return false;
			const prereq = evaluatePrerequisites(t.prerequisites, {
				level: sheet.level,
				finalAttributes: sheet.attributes,
				trainedSkills: sheet.skills.trained_skills,
				activeTechnicks: sheet.technicks.all,
				selectedTalents: sheet.talents.selected
			});
			if (technickOnlyMet && !prereq.met) return false;
			if (q) {
				const hay = `${t.name} ${t.description ?? ''}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});
	});

	let filteredEquipage = $derived.by(() => {
		const q = equipSearch.trim().toLowerCase();
		const restrictCommon = sheet.level === 1 && !build.allow_uncommon_gear;
		return options.equipage.filter((item) => {
			if (restrictCommon && item.availability && item.availability.toLowerCase() !== 'common') {
				return false;
			}
			if (equipCategory !== 'all' && item.category !== equipCategory) {
				return false;
			}
			if (q) {
				const hay = `${item.name} ${item.category} ${item.description ?? ''}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});
	});

	let filteredSpells = $derived.by(() => {
		const q = spellSearch.trim().toLowerCase();
		return options.magick.filter((m) => {
			if (!q) return true;
			return `${m.name} ${m.school ?? ''} ${m.description ?? ''}`.toLowerCase().includes(q);
		});
	});

	let filteredPerformances = $derived.by(() => {
		const q = perfSearch.trim().toLowerCase();
		return options.performances.filter((p) => {
			if (!q) return true;
			return `${p.name} ${p.description ?? ''}`.toLowerCase().includes(q);
		});
	});

	function selectMethod(method: CharacterBuildData['attribute_method']) {
		build.attribute_method = method;
		if (method === 'standard_array') {
			build.base_attributes = {
				str: 16,
				vit: 14,
				agi: 12,
				int: 10,
				mnd: 10,
				chr: 8
			};
		} else if (method === 'point_buy') {
			build.base_attributes = {
				str: 14,
				vit: 14,
				agi: 13,
				int: 12,
				mnd: 11,
				chr: 10
			};
		} else if (method === 'rolling') {
			handleRoll2d6Pairs();
		} else if (method === 'manual') {
			build.base_attributes = { ...build.base_attributes };
		}
	}

	function setManualAttributeScore(attr: AttributeKey, rawValue: number) {
		if (Number.isNaN(rawValue)) return;
		const clamped = Math.min(30, Math.max(1, Math.trunc(rawValue)));
		build.base_attributes = {
			...build.base_attributes,
			[attr]: clamped
		};
	}

	function adjustManualAttributeScore(attr: AttributeKey, delta: number) {
		const current = build.base_attributes[attr] ?? 10;
		setManualAttributeScore(attr, current + delta);
	}

	function resetManualAttributes() {
		build.base_attributes = {
			str: 10,
			vit: 10,
			agi: 10,
			int: 10,
			mnd: 10,
			chr: 10
		};
	}

	function handleRoll2d6Pairs(explicitRolls?: number[]) {
		const rolled = rollAttributePairs(explicitRolls);
		customRollInputs = [
			rolled.base_rolls[0] ?? 7,
			rolled.base_rolls[1] ?? 7,
			rolled.base_rolls[2] ?? 7
		];
		build.rolled_pairs = rolled.pairs;
		build.rolled_pool = rolled.scores;
		build.base_attributes = {
			str: rolled.scores[0] ?? 10,
			vit: rolled.scores[1] ?? 10,
			agi: rolled.scores[2] ?? 10,
			int: rolled.scores[3] ?? 10,
			mnd: rolled.scores[4] ?? 10,
			chr: rolled.scores[5] ?? 10
		};
	}

	function swapAttributeScores(attrA: AttributeKey, attrB: AttributeKey) {
		if (attrA === attrB) return;
		const valA = build.base_attributes[attrA];
		const valB = build.base_attributes[attrB];
		build.base_attributes = {
			...build.base_attributes,
			[attrA]: valB,
			[attrB]: valA
		};
	}

	function adjustPointBuyScore(attr: AttributeKey, delta: number) {
		const current = build.base_attributes[attr];
		const next = Math.min(POINT_BUY_MAX_SCORE, Math.max(POINT_BUY_MIN_SCORE, current + delta));
		if (next === current) return;
		const costDiff = (POINT_BUY_COSTS[next] ?? 0) - (POINT_BUY_COSTS[current] ?? 0);
		if (delta > 0 && sheet.attribute_generation.point_buy.remaining < costDiff) {
			return;
		}
		build.base_attributes = {
			...build.base_attributes,
			[attr]: next
		};
	}

	function toggleMilestoneAttribute(milestone: number, attr: AttributeKey) {
		const key = String(milestone);
		const current = build.level_attribute_increases[key] ?? [];
		let next: AttributeKey[];
		if (current.includes(attr)) {
			next = current.filter((a) => a !== attr);
		} else if (current.length < 2) {
			next = [...current, attr];
		} else {
			next = [current[1], attr];
		}
		build.level_attribute_increases = {
			...build.level_attribute_increases,
			[key]: next
		};
	}

	function toggleTrainedSkill(skillName: string) {
		const exists = build.trained_skills.includes(skillName);
		if (exists) {
			build.trained_skills = build.trained_skills.filter((s) => s !== skillName);
			build.focused_skills = build.focused_skills.filter((s) => s !== skillName);
		} else {
			build.trained_skills = [...build.trained_skills, skillName];
		}
	}

	function toggleFocusedSkill(skillName: string) {
		if (!build.trained_skills.includes(skillName)) return;
		const exists = build.focused_skills.includes(skillName);
		if (exists) {
			build.focused_skills = build.focused_skills.filter((s) => s !== skillName);
		} else if (build.focused_skills.length < sheet.skills.focus_slots_total) {
			build.focused_skills = [...build.focused_skills, skillName];
		}
	}

	function addTechnick(name: string, pool: 'character' | 'class_bonus') {
		const clean = name.replace(/\*+$/, '').trim();
		const isMulti = MULTI_TAKE_TECHNICKS.has(clean.toLowerCase());
		if (pool === 'character') {
			if (!isMulti && sheet.technicks.all.some((t) => t.toLowerCase() === clean.toLowerCase())) {
				return;
			}
			build.character_technicks = [...build.character_technicks, clean];
		} else {
			if (!isMulti && sheet.technicks.all.some((t) => t.toLowerCase() === clean.toLowerCase())) {
				return;
			}
			build.class_bonus_technicks = [...build.class_bonus_technicks, clean];
		}
	}

	function removeTechnickAt(index: number, pool: 'character' | 'class_bonus') {
		if (pool === 'character') {
			build.character_technicks = build.character_technicks.filter((_, idx) => idx !== index);
		} else {
			build.class_bonus_technicks = build.class_bonus_technicks.filter((_, idx) => idx !== index);
		}
	}

	function toggleTalent(talentName: string) {
		const exists = build.talents.includes(talentName);
		if (exists) {
			build.talents = build.talents.filter((t) => t !== talentName);
		} else {
			build.talents = [...build.talents, talentName];
		}
	}

	function addEquipmentItem(item: EquipageOption) {
		const existingIdx = build.equipment.findIndex(
			(e) => e.name === item.name && e.category === item.category
		);
		if (existingIdx >= 0) {
			const updated = [...build.equipment];
			updated[existingIdx] = {
				...updated[existingIdx],
				quantity: updated[existingIdx].quantity + 1
			};
			build.equipment = updated;
			return;
		}
		const catLow = item.category.toLowerCase();
		const isEquippable =
			catLow.includes('armour') ||
			catLow.includes('shield') ||
			['axes', 'bludgeons', 'knives', 'polearms', 'swords', 'bows', 'crossbows', 'staves'].includes(
				catLow
			);

		const newItem: CharacterEquipmentItem = {
			id: item.id,
			name: item.name,
			category: item.category,
			cost: item.cost,
			cost_value: parseCostValue(item.cost ?? item.cost_value),
			availability: item.availability,
			bulk: item.bulk,
			bulk_value: parseBulkValue(item.bulk),
			quantity: 1,
			equipped: isEquippable,
			description: item.description,
			damage: item.damage,
			damage_type: item.damage_type,
			attack_bonus: item.attack_bonus,
			size: item.size,
			reflex_bonus: item.reflex_bonus,
			max_agility_bonus: item.max_agility_bonus,
			armour_check_penalty: item.armour_check_penalty,
			damage_reduction: item.damage_reduction,
			slot: item.slot,
			effect: item.effect
		};
		build.equipment = [...build.equipment, newItem];
	}

	function updateEquipmentQuantity(index: number, delta: number) {
		const target = build.equipment[index];
		if (!target) return;
		const nextQty = target.quantity + delta;
		if (nextQty <= 0) {
			build.equipment = build.equipment.filter((_, idx) => idx !== index);
		} else {
			const updated = [...build.equipment];
			updated[index] = { ...target, quantity: nextQty };
			build.equipment = updated;
		}
	}

	function toggleEquipmentEquipped(index: number) {
		const target = build.equipment[index];
		if (!target) return;
		const updated = [...build.equipment];
		updated[index] = { ...target, equipped: !target.equipped };
		build.equipment = updated;
	}

	function toggleSpell(spellName: string) {
		if (build.spells.includes(spellName)) {
			build.spells = build.spells.filter((s) => s !== spellName);
		} else {
			build.spells = [...build.spells, spellName];
		}
	}

	function togglePerformance(perfName: string) {
		if (build.performances.includes(perfName)) {
			build.performances = build.performances.filter((p) => p !== perfName);
		} else {
			build.performances = [...build.performances, perfName];
		}
	}

	function toggleBonusLanguage(lang: string) {
		if (raceRules.known_languages.includes(lang)) return;
		if (build.bonus_languages.includes(lang)) {
			build.bonus_languages = build.bonus_languages.filter((l) => l !== lang);
		} else {
			build.bonus_languages = [...build.bonus_languages, lang];
		}
	}

	let optionsLoadVersion = 0;

	async function loadDeferredOptions(campId: string | null, version: number) {
		deferredLoading = true;
		try {
			const deferred = await fetchCharacterOptionsSection({
				campaign_id: campId || undefined,
				sections: 'deferred'
			});
			if (version !== optionsLoadVersion) return;
			options = {
				...options,
				technicks: deferred.technicks ?? [],
				magick: deferred.magick ?? [],
				performances: deferred.performances ?? [],
				equipage: deferred.equipage ?? []
			};
		} catch (err) {
			if (version !== optionsLoadVersion) return;
			errorMessage =
				err instanceof Error ? err.message : 'Failed to load extended builder catalogs.';
		} finally {
			if (version === optionsLoadVersion) {
				deferredLoading = false;
			}
		}
	}

	async function reloadOptionsForCampaign(campId: string) {
		const version = ++optionsLoadVersion;
		try {
			const core = await fetchCharacterOptionsSection({
				campaign_id: campId || undefined,
				sections: 'core'
			});
			if (version !== optionsLoadVersion) return;
			const races = core.races ?? [];
			const classes = core.classes ?? [];
			const skills = core.skills ?? [];
			options = {
				...options,
				races,
				classes,
				skills
			};
			if (build.race_id != null && !races.some((r) => r.id === build.race_id) && races.length > 0) {
				build.race_id = races[0].id;
				build.race_name = races[0].name;
			}
			if (
				build.class_id != null &&
				!classes.some((c) => c.id === build.class_id) &&
				classes.length > 0
			) {
				build.class_id = classes[0].id;
				build.class_name = classes[0].name;
				build.talents = [];
			}
			void loadDeferredOptions(campId || null, version);
		} catch (err) {
			errorMessage =
				err instanceof Error ? err.message : 'Failed to load campaign builder options.';
		}
	}

	async function loadBuilderData(
		charId: string | null,
		campId: string | null,
		preserveInProgress = false
	) {
		const version = ++optionsLoadVersion;
		loading = true;
		errorMessage = null;
		try {
			const corePromise = fetchCharacterOptionsSection({
				campaign_id: campId || undefined,
				sections: 'core'
			});
			const campaignsPromise = authState.isAuthenticated
				? fetchCampaigns(true)
				: Promise.resolve([]);
			const existingPromise =
				charId && authState.isAuthenticated ? fetchCharacterById(charId) : Promise.resolve(null);

			// Start prefetching heavy catalogs (technicks, magick, performances, equipage) in parallel
			const deferredPromise = loadDeferredOptions(campId, version);

			const [core, loadedCampaigns, existing] = await Promise.all([
				corePromise,
				campaignsPromise,
				existingPromise
			]);
			if (version !== optionsLoadVersion) return;

			const races = core.races ?? [];
			const classes = core.classes ?? [];
			const skills = core.skills ?? [];
			options = {
				...options,
				races,
				classes,
				skills
			};
			campaigns = loadedCampaigns;

			if (existing) {
				if (existing.can_edit === false && existing.user_id !== authState.user?.id) {
					void goto(resolve(`/characters/sheet?id=${encodeURIComponent(existing.id)}`));
					return;
				}
				editingCharacterId = existing.id;
				build = extractBuildDataFromRecord(existing, {
					races,
					classes
				});
				if (!campId && existing.campaigns && existing.campaigns.length > 0) {
					selectedCampaignId = existing.campaigns[0].campaign_id;
				}
			} else if (!preserveInProgress) {
				editingCharacterId = null;
				build = createDefaultBuildData({
					races,
					classes
				});
			}

			// Do not block initial UI render on deferred catalogs
			void deferredPromise;
		} catch (err) {
			errorMessage =
				err instanceof Error ? err.message : 'Failed to load character builder options.';
		} finally {
			if (version === optionsLoadVersion) {
				loading = false;
			}
		}
	}

	async function handleSaveCharacter() {
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return;
		}
		if (!build.name.trim()) {
			currentStep = 10;
			errorMessage = 'Please enter a name for your character in Step 10 (or in the header).';
			return;
		}

		saving = true;
		errorMessage = null;
		statusMessage = null;
		try {
			const payload = serializeBuildDataToPayload(build, sheet);
			let savedId: string;
			if (editingCharacterId) {
				const updated = await updateCharacterFullApi(editingCharacterId, payload);
				savedId = updated.id;
				if (selectedCampaignId) {
					await upsertCampaignCharacterApi(selectedCampaignId, savedId, true);
				}
			} else {
				const created = await createCharacterFullApi({
					...payload,
					campaign_id: selectedCampaignId || null,
					active: true
				});
				savedId = created.id;
			}
			void goto(resolve(`/characters/sheet?id=${encodeURIComponent(savedId)}`));
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to save character.';
		} finally {
			saving = false;
		}
	}

	let initializedForUrl = $state(false);
	let lastLoadedUserId: string | null = null;
	let prefetchedPublicOptions = false;

	$effect(() => {
		// Warm public core & deferred options immediately without waiting for auth bootstrap
		if (!prefetchedPublicOptions && typeof window !== 'undefined') {
			prefetchedPublicOptions = true;
			const params = new URLSearchParams(window.location.search);
			if (!params.get('campaign_id')) {
				void fetchCharacterOptionsSection({ sections: 'core' }).catch(() => {});
				void fetchCharacterOptionsSection({ sections: 'deferred' }).catch(() => {});
			}
		}

		if (!authState.initialized) return;
		const currentUserId = authState.user?.id ?? null;
		if (initializedForUrl && currentUserId === lastLoadedUserId) return;
		const preserveInProgress = initializedForUrl;
		initializedForUrl = true;
		lastLoadedUserId = currentUserId;
		const params = new URLSearchParams(window.location.search);
		const charId = params.get('id');
		const campId = params.get('campaign_id');
		if (!preserveInProgress) {
			const stepParam = Number.parseInt(params.get('step') ?? '1', 10);
			if (stepParam >= 1 && stepParam <= 10) {
				currentStep = stepParam;
			}
			if (campId) {
				selectedCampaignId = campId;
			}
		}
		void loadBuilderData(charId, selectedCampaignId || campId, preserveInProgress && !charId);
	});
</script>

<svelte:head>
	<title>
		{editingCharacterId ? `Edit ${build.name || 'Character'}` : 'Character Builder'} — Last Arc Toolkit
	</title>
</svelte:head>

<main class="mx-auto flex w-full max-w-7xl flex-col gap-4 px-4 py-4 sm:px-6">
	<!-- Top Builder Header -->
	<Card.Root class="p-3.5 sm:p-4">
		<div class="flex flex-col gap-3">
			<div class="flex flex-wrap items-center justify-between gap-3">
				<div class="flex flex-col gap-0.5">
					<div class="flex flex-wrap items-center gap-1.5">
						<Badge variant="default">
							<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
							{editingCharacterId ? 'Editing Character' : 'Character Creation'}
						</Badge>
						<Badge variant="outline" class="font-mono">
							Step {currentStep} of 10
						</Badge>
						{#if selectedRace}
							<Badge variant="secondary">{selectedRace.name}</Badge>
						{/if}
						{#if selectedClass}
							<Badge variant="secondary">{selectedClass.name}</Badge>
						{/if}
						<Badge variant="outline" class="font-mono">Lv {sheet.level}</Badge>
					</div>
					<h1 class="font-serif text-xl font-bold tracking-tight sm:text-2xl">
						{BUILDER_STEPS[currentStep - 1].title}
					</h1>
				</div>

				<div class="flex flex-wrap items-center gap-2">
					<Input
						type="text"
						placeholder="Character Name..."
						class="h-8 w-44 sm:w-52"
						bind:value={build.name}
						aria-label="Character Name"
					/>
					<Button variant="outline" size="sm" href={resolve('/characters')}>
						<span>All Characters</span>
					</Button>
					<Button size="sm" disabled={saving || loading} onclick={() => void handleSaveCharacter()}>
						{#if saving}
							<Spinner data-icon="inline-start" />
						{:else}
							<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
						{/if}
						<span>{editingCharacterId ? 'Save Changes' : 'Finish & Save'}</span>
					</Button>
				</div>
			</div>

			<!-- 10-Step Stepper Navigation Bar -->
			<nav aria-label="Character Builder Steps" class="overflow-x-auto pb-0.5">
				<ol class="flex min-w-max items-center gap-1">
					{#each BUILDER_STEPS as s (s.step)}
						{@const isActive = currentStep === s.step}
						{@const isCompleted = currentStep > s.step}
						<li>
							<button
								type="button"
								onclick={() => (currentStep = s.step)}
								class={cn(
									'flex items-center gap-1.5 rounded-xl px-2.5 py-1 text-xs font-semibold transition-colors',
									isActive
										? 'bg-primary text-primary-foreground shadow-xs'
										: isCompleted
											? 'bg-primary/15 text-primary hover:bg-primary/25'
											: 'bg-muted/60 text-muted-foreground hover:bg-muted hover:text-foreground'
								)}
							>
								<span>{s.short}</span>
							</button>
						</li>
					{/each}
				</ol>
			</nav>
		</div>
	</Card.Root>

	{#if errorMessage}
		<Alert.Root variant="destructive">
			<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>Builder Notice</Alert.Title>
			<Alert.Description>{errorMessage}</Alert.Description>
		</Alert.Root>
	{/if}

	{#if statusMessage}
		<Alert.Root>
			<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
			<Alert.Title>{statusMessage}</Alert.Title>
		</Alert.Root>
	{/if}

	{#if loading}
		<Card.Root class="flex items-center justify-center py-20">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else}
		<div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
			<!-- LEFT COLUMN: Active Step Workbench -->
			<section class="flex min-w-0 flex-col gap-4">
				<!-- STEP 1: GENERATE ATTRIBUTES -->
				{#if currentStep === 1}
					<Card.Root>
						<Card.Header>
							<Card.Title class="font-serif text-xl font-bold">
								Step 1: Generate Attributes &amp; Character Level
							</Card.Title>
							<Card.Description>
								There are 6 attributes that define your character’s core statistics: Strength (Str),
								Vitality (Vit), Agility (Agi), Intelligence (Int), Mind (Mnd), and Charisma (Chr).
								The average score is 10–11 (modifier 0). Choose one of the four generation methods
								below.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-6">
							<!-- Target Level & Optional Campaign Context -->
							<Field.FieldGroup class="grid grid-cols-1 gap-4 sm:grid-cols-2">
								<Field.Field>
									<Field.FieldLabel for="builder-char-level">
										Character Level (1–20)
									</Field.FieldLabel>
									<div class="flex items-center gap-2">
										<Button
											type="button"
											variant="outline"
											size="icon-sm"
											disabled={build.level <= 1}
											onclick={() => (build.level = Math.max(1, build.level - 1))}
											aria-label="Decrease level"
										>
											<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
										</Button>
										<Input
											id="builder-char-level"
											type="number"
											min="1"
											max="20"
											class="w-24 text-center font-mono font-bold"
											bind:value={build.level}
										/>
										<Button
											type="button"
											variant="outline"
											size="icon-sm"
											disabled={build.level >= 20}
											onclick={() => (build.level = Math.min(20, build.level + 1))}
											aria-label="Increase level"
										>
											<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
										</Button>
										<span class="text-xs text-muted-foreground">
											{build.level === 1
												? 'Standard 1st-level creation'
												: `Includes Lv ${build.level} HP/MP, talents & technicks`}
										</span>
									</div>
								</Field.Field>

								{#if campaigns.length > 0}
									<Field.Field>
										<Field.FieldLabel for="builder-campaign-select">
											Campaign Assignment (Optional)
										</Field.FieldLabel>
										<Select.Root
											type="single"
											value={selectedCampaignId}
											onValueChange={(v) => {
												const next = v ?? '';
												selectedCampaignId = next;
												void reloadOptionsForCampaign(next);
											}}
										>
											<Select.Trigger id="builder-campaign-select" class="w-full">
												<span class="truncate">
													{campaigns.find((c) => c.campaign_id === selectedCampaignId)?.name ??
														'Standalone (No Campaign)'}
												</span>
											</Select.Trigger>
											<Select.Content>
												<Select.Group>
													<Select.Item value="" label="Standalone (No Campaign)">
														Standalone (No Campaign)
													</Select.Item>
													{#each campaigns as camp (camp.campaign_id)}
														<Select.Item value={camp.campaign_id} label={camp.name}>
															{camp.name}
														</Select.Item>
													{/each}
												</Select.Group>
											</Select.Content>
										</Select.Root>
									</Field.Field>
								{/if}
							</Field.FieldGroup>

							<Separator />

							<!-- Generation Method Selector -->
							<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
								<button
									type="button"
									onclick={() => selectMethod('standard_array')}
									class={cn(
										'flex flex-col gap-1.5 rounded-2xl border p-4 text-left transition-colors',
										build.attribute_method === 'standard_array'
											? 'border-primary bg-primary/10'
											: 'border-border bg-card hover:bg-muted/40'
									)}
								>
									<div class="flex items-center justify-between gap-2">
										<span class="font-bold text-foreground">Standard Array</span>
										<Badge variant="secondary" class="font-mono">Fast &amp; Balanced</Badge>
									</div>
									<p class="text-xs text-muted-foreground">
										Assign the predetermined scores <strong class="font-mono text-foreground"
											>16, 14, 12, 10, 10, 8</strong
										> to any attributes of your choosing.
									</p>
								</button>

								<button
									type="button"
									onclick={() => selectMethod('point_buy')}
									class={cn(
										'flex flex-col gap-1.5 rounded-2xl border p-4 text-left transition-colors',
										build.attribute_method === 'point_buy'
											? 'border-primary bg-primary/10'
											: 'border-border bg-card hover:bg-muted/40'
									)}
								>
									<div class="flex items-center justify-between gap-2">
										<span class="font-bold text-foreground">Point Buy</span>
										<Badge variant="secondary" class="font-mono">35 Points</Badge>
									</div>
									<p class="text-xs text-muted-foreground">
										All scores start at <strong class="font-mono text-foreground">7</strong> with
										<strong class="font-mono text-foreground">35 points</strong> to spend (up to 18 before
										racial modifiers).
									</p>
								</button>

								<button
									type="button"
									onclick={() => selectMethod('rolling')}
									class={cn(
										'flex flex-col gap-1.5 rounded-2xl border p-4 text-left transition-colors',
										build.attribute_method === 'rolling'
											? 'border-primary bg-primary/10'
											: 'border-border bg-card hover:bg-muted/40'
									)}
								>
									<div class="flex items-center justify-between gap-2">
										<span class="font-bold text-foreground">Rolling (2d6 Pairs)</span>
										<Badge variant="secondary" class="font-mono">2d6 × 3</Badge>
									</div>
									<p class="text-xs text-muted-foreground">
										Roll <strong class="font-mono text-foreground">2d6</strong> three times. Each
										base number <code class="font-mono">b</code> produces
										<code class="font-mono">b + 6</code> and <code class="font-mono">19 - b</code>.
									</p>
								</button>

								<button
									type="button"
									onclick={() => selectMethod('manual')}
									class={cn(
										'flex flex-col gap-1.5 rounded-2xl border p-4 text-left transition-colors',
										build.attribute_method === 'manual'
											? 'border-primary bg-primary/10'
											: 'border-border bg-card hover:bg-muted/40'
									)}
								>
									<div class="flex items-center justify-between gap-2">
										<span class="font-bold text-foreground">Manual Entry</span>
										<Badge variant="secondary" class="font-mono">Custom</Badge>
									</div>
									<p class="text-xs text-muted-foreground">
										Directly enter any base attribute scores (1–30) for homebrew rules, table rolls,
										or importing an existing character.
									</p>
								</button>
							</div>

							<!-- Method Details & Interactive Generator -->
							{#if build.attribute_method === 'standard_array'}
								<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<span class="text-sm font-bold">Standard Array Pool</span>
										<span class="text-xs text-muted-foreground">
											You will assign these 6 scores to your attributes in Step 4.
										</span>
									</div>
									<div class="flex flex-wrap gap-2">
										{#each STANDARD_ARRAY as val, idx (`sa-${idx}`)}
											<div
												class="flex size-12 flex-col items-center justify-center rounded-xl border border-primary/40 bg-background font-mono"
											>
												<span class="text-base font-bold text-foreground">{val}</span>
												<span class="text-[10px] text-muted-foreground">
													{formatSignedModifier(calculateAttributeModifier(val))}
												</span>
											</div>
										{/each}
									</div>
								</div>
							{:else if build.attribute_method === 'point_buy'}
								{@const pb = sheet.attribute_generation.point_buy}
								<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<span class="text-sm font-bold">Point Buy Cost Chart (Start at 7)</span>
										<Badge
											variant={pb.remaining >= 0 ? 'default' : 'destructive'}
											class="font-mono"
										>
											{pb.spent} / {POINT_BUY_BUDGET} Points Spent ({pb.remaining} Remaining)
										</Badge>
									</div>
									<div class="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-12">
										{#each Object.entries(POINT_BUY_COSTS) as [scoreStr, costVal] (scoreStr)}
											<div
												class="flex flex-col items-center rounded-lg border border-border/60 bg-background px-2 py-1.5 font-mono text-xs"
											>
												<span class="font-bold text-foreground">Score {scoreStr}</span>
												<span class="text-[11px] text-muted-foreground">{costVal} pt</span>
											</div>
										{/each}
									</div>
								</div>
							{:else if build.attribute_method === 'rolling'}
								<div class="flex flex-col gap-4 rounded-2xl border border-border bg-muted/25 p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div class="flex flex-col">
											<span class="text-sm font-bold">
												Balanced 2d6 Pair Roller (b + 6 &amp; 19 - b)
											</span>
											<span class="text-xs text-muted-foreground">
												Roll 2d6 three times or enter your table’s 3 physical 2d6 rolls (2–12).
											</span>
										</div>
										<Button
											type="button"
											variant="default"
											size="sm"
											onclick={() => handleRoll2d6Pairs()}
										>
											<HugeiconsIcon
												icon={DiceFaces05Icon}
												strokeWidth={2}
												data-icon="inline-start"
											/>
											<span>Roll 2d6 × 3</span>
										</Button>
									</div>

									<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
										{#each build.rolled_pairs as pair, idx (`pair-${idx}`)}
											<div
												class="flex flex-col gap-2 rounded-xl border border-border bg-background p-3"
											>
												<div class="flex items-center justify-between">
													<span class="text-xs font-bold text-muted-foreground uppercase">
														Roll #{idx + 1} (2d6)
													</span>
													<Input
														type="number"
														min="2"
														max="12"
														value={customRollInputs[idx]}
														oninput={(e) => {
															const v = Number.parseInt(
																(e.currentTarget as HTMLInputElement).value,
																10
															);
															if (v >= 2 && v <= 12) {
																const next = [...customRollInputs] as [number, number, number];
																next[idx] = v;
																handleRoll2d6Pairs(next);
															}
														}}
														class="h-7 w-16 text-center font-mono text-xs font-bold"
														aria-label={`Base 2d6 roll ${idx + 1}`}
													/>
												</div>
												<div class="grid grid-cols-2 gap-2 pt-1 font-mono">
													<div class="flex flex-col items-center rounded-lg bg-muted/50 p-2">
														<span class="text-[10px] text-muted-foreground">
															{pair.base} + 6
														</span>
														<span class="text-base font-bold text-foreground">{pair.first}</span>
													</div>
													<div class="flex flex-col items-center rounded-lg bg-muted/50 p-2">
														<span class="text-[10px] text-muted-foreground">
															19 - {pair.base}
														</span>
														<span class="text-base font-bold text-foreground">{pair.second}</span>
													</div>
												</div>
											</div>
										{/each}
									</div>
								</div>
							{:else if build.attribute_method === 'manual'}
								<div class="flex flex-col gap-4 rounded-2xl border border-border bg-muted/25 p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div class="flex flex-col">
											<span class="text-sm font-bold">Manual Base Attribute Allocation</span>
											<span class="text-xs text-muted-foreground">
												Set each base attribute directly (1–30). Racial adjustments and level-up
												increases are applied on top and capped by your race.
											</span>
										</div>
										<Button
											type="button"
											variant="outline"
											size="sm"
											onclick={resetManualAttributes}
										>
											<span>Reset All to 10</span>
										</Button>
									</div>

									<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
										{#each ATTRIBUTES as attrKey (attrKey)}
											{@const baseVal = build.base_attributes[attrKey]}
											<div
												class="flex flex-col items-center gap-2 rounded-xl border border-border bg-background p-3"
											>
												<span class="font-mono text-xs font-bold text-primary">
													{ATTRIBUTE_ABBR[attrKey]}
												</span>
												<div class="flex items-center gap-1">
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={baseVal <= 1}
														onclick={() => adjustManualAttributeScore(attrKey, -1)}
														aria-label={`Decrease base ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
													</Button>
													<Input
														type="number"
														min="1"
														max="30"
														value={baseVal}
														oninput={(e) => {
															const v = Number.parseInt(
																(e.currentTarget as HTMLInputElement).value,
																10
															);
															if (!Number.isNaN(v)) {
																setManualAttributeScore(attrKey, v);
															}
														}}
														class="h-7 w-14 px-1 text-center font-mono text-xs font-bold"
														aria-label={`Base ${ATTRIBUTE_NAMES[attrKey]} score`}
													/>
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={baseVal >= 30}
														onclick={() => adjustManualAttributeScore(attrKey, 1)}
														aria-label={`Increase base ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
													</Button>
												</div>
												<span class="font-mono text-[11px] text-muted-foreground">
													Mod {formatSignedModifier(calculateAttributeModifier(baseVal))}
												</span>
											</div>
										{/each}
									</div>
								</div>
							{/if}

							<!-- Reference: Attribute Modifier Table -->
							<div class="rounded-xl border border-border/70 bg-card/50 p-3.5">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Attribute Modifiers Reference Table
								</span>
								<div class="mt-2 grid grid-cols-3 gap-1.5 font-mono text-xs sm:grid-cols-5">
									{#each [{ s: '1', m: '-5' }, { s: '2–3', m: '-4' }, { s: '4–5', m: '-3' }, { s: '6–7', m: '-2' }, { s: '8–9', m: '-1' }, { s: '10–11', m: '0' }, { s: '12–13', m: '+1' }, { s: '14–15', m: '+2' }, { s: '16–17', m: '+3' }, { s: '18–19', m: '+4' }, { s: '20–21', m: '+5' }, { s: '22–23', m: '+6' }] as row (row.s)}
										<div
											class="flex items-center justify-between rounded-md bg-muted/40 px-2.5 py-1"
										>
											<span class="text-muted-foreground">Score {row.s}</span>
											<span class="font-bold text-foreground">{row.m}</span>
										</div>
									{/each}
								</div>
							</div>
						</Card.Content>
					</Card.Root>

					<!-- STEPS 2 & 3: RACE & CLASS -->
				{:else if currentStep === 2 || currentStep === 3}
					<BuilderStepRaceClass
						step={currentStep}
						{build}
						races={options.races}
						classes={options.classes}
						{selectedRace}
						{selectedClass}
						{raceRules}
						onOpenCompendiumEntry={openCompendiumEntry}
						onInspectTechnick={inspectTechnick}
					/>

					<!-- STEP 4: ASSIGN ATTRIBUTES -->
				{:else if currentStep === 4}
					<Card.Root>
						<Card.Header>
							<div class="flex flex-wrap items-center justify-between gap-2">
								<Card.Title class="font-serif text-xl font-bold">
									Step 4: Assign Attributes
								</Card.Title>
								<div class="flex items-center gap-2">
									<Badge variant="secondary">
										Method: {build.attribute_method === 'standard_array'
											? 'Standard Array'
											: build.attribute_method === 'point_buy'
												? 'Point Buy (35 pts)'
												: build.attribute_method === 'manual'
													? 'Manual Entry'
													: 'Rolling (2d6 Pairs)'}
									</Badge>
									{#if build.attribute_method === 'point_buy'}
										{@const pb = sheet.attribute_generation.point_buy}
										<Badge
											variant={pb.remaining >= 0 ? 'default' : 'destructive'}
											class="font-mono"
										>
											{pb.remaining} pts left
										</Badge>
									{/if}
								</div>
							</div>
							<Card.Description>
								Allocate your generated base scores to the 6 attributes that best suit your
								{selectedRace?.name ?? ''}
								{selectedClass?.name ?? ''} build. Racial adjustments and level-up increases (at levels
								4, 8, 12, 16, and 20) are added automatically and capped at your racial maximum.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-6">
							<!-- 6 Attribute Allocation Cards -->
							<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
								{#each ATTRIBUTES as attrKey (attrKey)}
									{@const detail = sheet.attributes_detail[attrKey]}
									<div
										class="flex flex-col justify-between gap-3 rounded-2xl border border-border bg-card p-4"
									>
										<div class="flex items-start justify-between gap-2">
											<div class="flex flex-col">
												<div class="flex items-center gap-2">
													<span class="font-mono text-sm font-bold text-primary">
														{ATTRIBUTE_ABBR[attrKey]}
													</span>
													<span class="font-bold text-foreground">
														{ATTRIBUTE_NAMES[attrKey]}
													</span>
												</div>
												<span class="text-xs text-muted-foreground">
													{ATTRIBUTE_SUMMARY[attrKey]}
												</span>
											</div>

											<div class="flex flex-col items-end">
												<div class="flex items-center gap-1.5 font-mono">
													<span class="text-2xl font-bold text-foreground">
														{detail.final}
													</span>
													<Badge variant="default" class="font-mono text-xs">
														{formatSignedModifier(detail.modifier)}
													</Badge>
												</div>
												<span class="font-mono text-[10px] text-muted-foreground">
													Cap {detail.cap}
												</span>
											</div>
										</div>

										<Separator />

										<!-- Score Controls & Breakdown -->
										<div class="flex flex-wrap items-center justify-between gap-2">
											{#if build.attribute_method === 'point_buy'}
												<div class="flex items-center gap-2">
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={detail.base <= POINT_BUY_MIN_SCORE}
														onclick={() => adjustPointBuyScore(attrKey, -1)}
														aria-label={`Decrease ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
													</Button>
													<span class="w-14 text-center font-mono text-sm font-bold">
														Base {detail.base}
													</span>
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={detail.base >= POINT_BUY_MAX_SCORE}
														onclick={() => adjustPointBuyScore(attrKey, 1)}
														aria-label={`Increase ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
													</Button>
													<span class="font-mono text-xs text-muted-foreground">
														({POINT_BUY_COSTS[detail.base] ?? 0} pts)
													</span>
												</div>
											{:else if build.attribute_method === 'manual'}
												<div class="flex items-center gap-1.5">
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={detail.base <= 1}
														onclick={() => adjustManualAttributeScore(attrKey, -1)}
														aria-label={`Decrease ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
													</Button>
													<Input
														type="number"
														min="1"
														max="30"
														value={detail.base}
														oninput={(e) => {
															const v = Number.parseInt(
																(e.currentTarget as HTMLInputElement).value,
																10
															);
															if (!Number.isNaN(v)) {
																setManualAttributeScore(attrKey, v);
															}
														}}
														class="h-7 w-16 px-1.5 text-center font-mono text-xs font-bold"
														aria-label={`Manual base ${ATTRIBUTE_NAMES[attrKey]}`}
													/>
													<Button
														type="button"
														variant="outline"
														size="icon-xs"
														disabled={detail.base >= 30}
														onclick={() => adjustManualAttributeScore(attrKey, 1)}
														aria-label={`Increase ${ATTRIBUTE_NAMES[attrKey]}`}
													>
														<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
													</Button>
													<span class="font-mono text-[11px] text-muted-foreground">Base</span>
												</div>
											{:else}
												<div class="flex items-center gap-2">
													<span class="font-mono text-xs font-semibold">
														Base: {detail.base}
													</span>
													<Select.Root
														type="single"
														value=""
														onValueChange={(targetAttr) => {
															if (targetAttr) {
																swapAttributeScores(attrKey, targetAttr as AttributeKey);
															}
														}}
													>
														<Select.Trigger class="h-7 w-36 text-xs">
															<span>Swap with...</span>
														</Select.Trigger>
														<Select.Content>
															<Select.Group>
																{#each ATTRIBUTES.filter((a) => a !== attrKey) as otherAttr (otherAttr)}
																	<Select.Item
																		value={otherAttr}
																		label={`${ATTRIBUTE_ABBR[otherAttr]} (${build.base_attributes[otherAttr]})`}
																	>
																		Swap with {ATTRIBUTE_ABBR[otherAttr]} ({build.base_attributes[
																			otherAttr
																		]})
																	</Select.Item>
																{/each}
															</Select.Group>
														</Select.Content>
													</Select.Root>
												</div>
											{/if}

											<div class="flex items-center gap-1.5 font-mono text-xs">
												{#if detail.racial !== 0}
													<Badge variant="secondary">
														Race {formatSignedModifier(detail.racial)}
													</Badge>
												{/if}
												{#if detail.level_increase > 0}
													<Badge variant="outline">
														Lv +{detail.level_increase}
													</Badge>
												{/if}
											</div>
										</div>
									</div>
								{/each}
							</div>

							<!-- Level-Up Attribute Increases (Levels 4, 8, 12, 16, 20) -->
							{#if sheet.attribute_generation.milestones_reached.length > 0}
								<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
									<div class="flex flex-col gap-0.5">
										<span class="text-sm font-bold text-foreground">
											Increasing Attributes (Levels 4, 8, 12, 16, 20)
										</span>
										<span class="text-xs text-muted-foreground">
											At 4th, 8th, 12th, 16th, and 20th levels, permanently increase two different
											attributes by +1 each (you may not increase a single score by +2 at the same
											milestone).
										</span>
									</div>

									<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
										{#each sheet.attribute_generation.milestones_reached as milestone (milestone)}
											{@const picks =
												sheet.attribute_generation.milestone_selections[String(milestone)] ?? []}
											<div
												class="flex flex-col gap-2 rounded-xl border border-border bg-background p-3"
											>
												<div class="flex items-center justify-between">
													<span class="font-mono text-xs font-bold">
														Level {milestone} (+1 to two)
													</span>
													<Badge
														variant={picks.length === 2 ? 'default' : 'outline'}
														class="font-mono text-[10px]"
													>
														{picks.length}/2
													</Badge>
												</div>
												<div class="grid grid-cols-3 gap-1.5">
													{#each ATTRIBUTES as attrKey (attrKey)}
														{@const isPicked = picks.includes(attrKey)}
														<Button
															type="button"
															variant={isPicked ? 'default' : 'outline'}
															size="xs"
															class="font-mono"
															onclick={() => toggleMilestoneAttribute(milestone, attrKey)}
														>
															{ATTRIBUTE_ABBR[attrKey]}
															{isPicked ? '+1' : ''}
														</Button>
													{/each}
												</div>
											</div>
										{/each}
									</div>
								</div>
							{/if}
						</Card.Content>
					</Card.Root>

					<!-- STEPS 5 & 6: STATS & SKILLS -->
				{:else if currentStep === 5 || currentStep === 6}
					<BuilderStepStatsSkills
						step={currentStep}
						{build}
						{sheet}
						{classRules}
						{selectedRace}
						{filteredSkills}
						bind:skillSearch
						bind:skillOnlyClass
						onInspectSkill={inspectSkill}
						onToggleTrainedSkill={toggleTrainedSkill}
						onToggleFocusedSkill={toggleFocusedSkill}
					/>

					<!-- STEPS 7 & 8: TECHNICKS & TALENTS -->
				{:else if currentStep === 7 || currentStep === 8}
					<BuilderStepTechnicksTalents
						step={currentStep}
						{sheet}
						{selectedClass}
						{classRules}
						multiTakeTechnicks={MULTI_TAKE_TECHNICKS}
						{deferredLoading}
						totalTechnicksCount={options.technicks.length}
						{filteredCharacterTechnicks}
						{filteredClassBonusTechnicks}
						bind:technickTab
						bind:technickSearch
						bind:technickOnlyMet
						onInspectTechnick={inspectTechnick}
						onAddTechnick={addTechnick}
						onRemoveTechnickAt={removeTechnickAt}
						onToggleTalent={toggleTalent}
					/>

					<!-- STEPS 9 & 10: EQUIPMENT, REPERTOIRE & BIO -->
				{:else if currentStep === 9 || currentStep === 10}
					<BuilderStepEquipmentBio
						step={currentStep}
						{build}
						{sheet}
						{selectedClass}
						{classRules}
						{raceRules}
						{deferredLoading}
						totalEquipageCount={options.equipage.length}
						{equipCategories}
						{filteredEquipage}
						{filteredSpells}
						{filteredPerformances}
						bind:equipSectionTab
						bind:equipSearch
						bind:equipCategory
						bind:spellSearch
						bind:perfSearch
						onInspectEquipage={inspectEquipage}
						onInspectMagick={inspectMagick}
						onInspectPerformance={inspectPerformance}
						onAddEquipmentItem={addEquipmentItem}
						onUpdateEquipmentQuantity={updateEquipmentQuantity}
						onToggleEquipmentEquipped={toggleEquipmentEquipped}
						onToggleSpell={toggleSpell}
						onTogglePerformance={togglePerformance}
						onToggleBonusLanguage={toggleBonusLanguage}
					/>
				{/if}

				<!-- Step Navigation Footer -->
				<div class="flex items-center justify-between gap-3">
					<Button
						type="button"
						variant="outline"
						disabled={currentStep <= 1}
						onclick={() => (currentStep = Math.max(1, currentStep - 1))}
					>
						<span>Previous Step</span>
					</Button>

					<div class="flex items-center gap-2">
						{#if currentStep < 10}
							<Button
								type="button"
								variant="default"
								onclick={() => (currentStep = Math.min(10, currentStep + 1))}
							>
								<span>Next: {BUILDER_STEPS[currentStep].short}</span>
								<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
							</Button>
						{:else}
							<Button
								type="button"
								variant="default"
								disabled={saving}
								onclick={() => void handleSaveCharacter()}
							>
								{#if saving}
									<Spinner data-icon="inline-start" />
								{:else}
									<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
								{/if}
								<span>{editingCharacterId ? 'Save Character Sheet' : 'Create & Open Sheet'}</span>
							</Button>
						{/if}
					</div>
				</div>
			</section>

			<!-- RIGHT COLUMN: Persistent Live Character Sheet Preview Sidebar -->
			<BuilderSummarySidebar {build} {sheet} {selectedRace} {selectedClass} />
		</div>
	{/if}

	<CompendiumEntrySheet
		bind:open={compendiumSheetOpen}
		type={compendiumSheetType}
		entry={compendiumSheetEntry}
	/>
</main>
