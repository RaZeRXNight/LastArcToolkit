<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		fetchCampaigns,
		upsertCampaignCharacterApi,
		type CampaignRecord
	} from '#lib/campaigns/types.js';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		ATTRIBUTE_SUMMARY,
		ETHOS_SUGGESTIONS,
		KNOWN_WORLD_LANGUAGES,
		POINT_BUY_BUDGET,
		POINT_BUY_COSTS,
		POINT_BUY_MAX_SCORE,
		POINT_BUY_MIN_SCORE,
		STANDARD_ARRAY,
		calculateAttributeModifier,
		calculateCharacterSheet,
		classifyWeaponForWielder,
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
	import { previewEntryEffects } from '#lib/characters/effects.js';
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
		type DefenceKey,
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
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		ArrowRight01Icon,
		CheckmarkCircle02Icon,
		DiceFaces05Icon,
		MagicWand01Icon,
		MinusSignIcon,
		MusicNote01Icon,
		PlusSignIcon,
		Search01Icon,
		Shield01Icon,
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

					<!-- STEP 2: SELECT YOUR RACE -->
				{:else if currentStep === 2}
					<Card.Root>
						<Card.Header class="pb-2">
							<Card.Title class="font-serif text-lg font-bold">Step 2: Select Your Race</Card.Title>
							<Card.Description class="text-xs">
								Choose from the playable races of Val’daera. Each race has attribute adjustments,
								attribute caps, base movement speed, known languages, and unique racial traits.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3">
							<!-- Flexible Racial Choice Banner (Human / Half-Elven) -->
							{#if raceRules.flexible_adjustment !== 0 || raceRules.has_elven_heritage}
								<div
									class="flex flex-col gap-2 rounded-xl border border-primary/50 bg-primary/10 p-3"
								>
									<span class="text-xs font-bold text-foreground">
										{selectedRace?.name} Racial Choices
									</span>
									<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
										{#if raceRules.flexible_adjustment !== 0}
											<Field.Field>
												<Field.FieldLabel for="racial-flex-attr" class="text-xs">
													Racial Attribute Adjustment (+{raceRules.flexible_adjustment} to any one attribute)
												</Field.FieldLabel>
												<Select.Root
													type="single"
													value={build.racial_attribute_choice}
													onValueChange={(v) => {
														if (v) build.racial_attribute_choice = v as AttributeKey;
													}}
												>
													<Select.Trigger
														id="racial-flex-attr"
														class="h-8 w-full bg-background text-xs"
													>
														<span>
															+{raceRules.flexible_adjustment}
															{ATTRIBUTE_NAMES[build.racial_attribute_choice]} ({ATTRIBUTE_ABBR[
																build.racial_attribute_choice
															]})
														</span>
													</Select.Trigger>
													<Select.Content>
														<Select.Group>
															{#each ATTRIBUTES as attrKey (attrKey)}
																<Select.Item
																	value={attrKey}
																	label={`+${raceRules.flexible_adjustment} ${ATTRIBUTE_NAMES[attrKey]}`}
																>
																	+{raceRules.flexible_adjustment}
																	{ATTRIBUTE_NAMES[attrKey]} ({ATTRIBUTE_ABBR[attrKey]})
																</Select.Item>
															{/each}
														</Select.Group>
													</Select.Content>
												</Select.Root>
											</Field.Field>
										{/if}

										{#if raceRules.has_elven_heritage}
											<Field.Field>
												<Field.FieldLabel for="elven-heritage-def" class="text-xs">
													Elven Heritage (+2 to a single defence of your choice)
												</Field.FieldLabel>
												<Select.Root
													type="single"
													value={build.elven_heritage_defence}
													onValueChange={(v) => {
														if (v === 'fort' || v === 'ref' || v === 'will') {
															build.elven_heritage_defence = v as DefenceKey;
														}
													}}
												>
													<Select.Trigger
														id="elven-heritage-def"
														class="h-8 w-full bg-background text-xs"
													>
														<span>
															{build.elven_heritage_defence === 'fort'
																? '+2 Fortitude (Dark Elf Heritage)'
																: build.elven_heritage_defence === 'ref'
																	? '+2 Reflex (Wood Elf Heritage)'
																	: '+2 Will (High Elf Heritage)'}
														</span>
													</Select.Trigger>
													<Select.Content>
														<Select.Group>
															<Select.Item value="will" label="+2 Will (High Elf Heritage)">
																+2 Will (High Elf Heritage)
															</Select.Item>
															<Select.Item value="ref" label="+2 Reflex (Wood Elf Heritage)">
																+2 Reflex (Wood Elf Heritage)
															</Select.Item>
															<Select.Item value="fort" label="+2 Fortitude (Dark Elf Heritage)">
																+2 Fortitude (Dark Elf Heritage)
															</Select.Item>
														</Select.Group>
													</Select.Content>
												</Select.Root>
											</Field.Field>
										{/if}
									</div>
								</div>
							{/if}

							<!-- Playable Races Grid (Scrollable) -->
							<div
								class="grid max-h-[calc(100dvh-var(--nav-height)-19rem)] min-h-64 grid-cols-1 gap-2.5 overflow-y-auto pr-1 md:grid-cols-2"
							>
								{#each options.races as race (race.id)}
									{@const rRules = parseRaceRules(race)}
									{@const isSelected = selectedRace?.id === race.id}
									<div
										class={cn(
											'flex flex-col justify-between gap-2 rounded-xl border p-3 text-left transition-colors',
											isSelected
												? 'border-primary bg-primary/10 ring-1 ring-primary'
												: 'border-border bg-card hover:bg-muted/40'
										)}
									>
										<div class="flex flex-col gap-1.5">
											<div class="flex flex-wrap items-center justify-between gap-1.5">
												<button
													type="button"
													onclick={() =>
														openCompendiumEntry('races', {
															name: race.name,
															metadata: race.metadata,
															traits: race.traits,
															technicks: race.technicks
														})}
													class="text-left font-serif text-base font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{race.name}
												</button>
												<div class="flex flex-wrap items-center gap-1">
													<Badge variant="outline" class="font-mono text-[10px]">
														{rRules.size} · {rRules.base_speed} sq
													</Badge>
													{#if race.metadata?.attribute_adjustments}
														<Badge variant="secondary" class="font-mono text-[10px]">
															{race.metadata.attribute_adjustments}
														</Badge>
													{/if}
													{#if rRules.special_senses && rRules.special_senses !== 'None'}
														<Badge variant="outline" class="text-[10px]">
															{rRules.special_senses}
														</Badge>
													{/if}
													<Button
														type="button"
														variant={isSelected ? 'default' : 'outline'}
														size="xs"
														onclick={() => {
															build.race_id = race.id;
															build.race_name = race.name;
														}}
													>
														{isSelected ? 'Selected' : 'Select'}
													</Button>
												</div>
											</div>

											<div class="flex flex-col gap-1">
												{#each race.traits ?? [] as trait (trait.name)}
													<div class="text-[11px] leading-snug">
														<strong class="font-semibold text-foreground">{trait.name}:</strong>
														<span class="text-muted-foreground"> {trait.description}</span>
													</div>
												{/each}
											</div>
										</div>

										{#if race.metadata?.attribute_caps}
											<div
												class="border-t border-border/50 pt-1.5 font-mono text-[10px] text-muted-foreground"
											>
												Caps: {race.metadata.attribute_caps}
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</Card.Content>
					</Card.Root>

					<!-- STEP 3: CHOOSE YOUR CLASS -->
				{:else if currentStep === 3}
					<Card.Root>
						<Card.Header class="pb-2">
							<Card.Title class="font-serif text-lg font-bold">
								Step 3: Choose Your Base Class
							</Card.Title>
							<Card.Description class="text-xs">
								Your base class determines your Hit Points, Mana Points, Defence bonuses, Initiative
								die, Starting Gold, Class Skills, Starting Technicks, and Talent Trees.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3">
							<div
								class="grid max-h-[calc(100dvh-var(--nav-height)-18rem)] min-h-64 grid-cols-1 gap-2.5 overflow-y-auto pr-1 md:grid-cols-2"
							>
								{#each options.classes as cls (cls.id)}
									{@const cRules = parseClassRules(cls)}
									{@const isSelected = selectedClass?.id === cls.id}
									<div
										class={cn(
											'flex flex-col justify-between gap-2 rounded-xl border p-3 text-left transition-colors',
											isSelected
												? 'border-primary bg-primary/10 ring-1 ring-primary'
												: 'border-border bg-card hover:bg-muted/40'
										)}
									>
										<div class="flex flex-col gap-2">
											<div class="flex flex-wrap items-center justify-between gap-1.5">
												<button
													type="button"
													onclick={() =>
														openCompendiumEntry('classes', {
															name: cls.name,
															description: cls.description,
															progression: cls.progression,
															class_skills: cls.class_skills,
															hit_points: cls.hit_points,
															mana_points: cls.mana_points,
															defence_bonuses: cls.defence_bonuses,
															initiative: cls.initiative,
															starting_technicks: cls.starting_technicks,
															bonus_technicks: cls.bonus_technicks,
															talent_trees: cls.talent_trees,
															starting_gold: cls.starting_gold
														})}
													class="text-left font-serif text-base font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{cls.name}
												</button>
												<div class="flex items-center gap-1">
													<Badge variant="secondary" class="font-mono text-[10px]">
														Init d{cRules.init_die}
													</Badge>
													<Badge variant="outline" class="font-mono text-[10px]">
														{cRules.starting_gold} gp
													</Badge>
													<Button
														type="button"
														variant={isSelected ? 'default' : 'outline'}
														size="xs"
														onclick={() => {
															const classChanged = build.class_id !== cls.id;
															build.class_id = cls.id;
															build.class_name = cls.name;
															if (classChanged) {
																build.talents = [];
															}
														}}
													>
														{isSelected ? 'Selected' : 'Select'}
													</Button>
												</div>
											</div>

											{#if cls.description}
												<p class="line-clamp-2 text-[11px] leading-snug text-muted-foreground">
													{cls.description}
												</p>
											{/if}

											<div class="grid grid-cols-2 gap-1.5 rounded-lg bg-muted/40 p-2 text-[11px]">
												<div>
													<span class="font-semibold text-foreground">HP:</span>
													<span class="font-mono text-muted-foreground">
														{cRules.base_hp}+Vit (+{cRules.hp_per_level}/Lv)
													</span>
												</div>
												<div>
													<span class="font-semibold text-foreground">MP:</span>
													<span class="font-mono text-muted-foreground">
														{cRules.base_mp}+Mnd (+{cRules.mp_per_level}/Lv)
													</span>
												</div>
												<div>
													<span class="font-semibold text-foreground">Defences:</span>
													<span class="font-mono text-muted-foreground">
														{[
															cRules.defence_bonuses.ref
																? `+${cRules.defence_bonuses.ref} Ref`
																: '',
															cRules.defence_bonuses.fort
																? `+${cRules.defence_bonuses.fort} Fort`
																: '',
															cRules.defence_bonuses.will
																? `+${cRules.defence_bonuses.will} Will`
																: ''
														]
															.filter(Boolean)
															.join(', ')}
													</span>
												</div>
												<div>
													<span class="font-semibold text-foreground">Skills:</span>
													<span class="font-mono text-muted-foreground">
														{cRules.base_trained_skills} + Int
													</span>
												</div>
											</div>

											<div class="flex flex-wrap items-center gap-1 text-[10px]">
												<span class="font-semibold text-foreground">Technicks:</span>
												{#each cRules.starting_technicks as st (st)}
													<button
														type="button"
														onclick={() => inspectTechnick(st)}
														class="rounded-md border border-border bg-background/60 px-1.5 py-0.5 text-[10px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
													>
														{st}
													</button>
												{/each}
											</div>

											<div class="flex flex-wrap items-center gap-1 text-[10px]">
												<span class="font-semibold text-foreground">Trees:</span>
												{#each cls.talent_trees ?? [] as tree (tree.name)}
													<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
														{tree.name} ({tree.talents.length})
													</Badge>
												{/each}
											</div>
										</div>
									</div>
								{/each}
							</div>
						</Card.Content>
					</Card.Root>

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

					<!-- STEP 5: CALCULATE CHARACTER STATISTICS -->
				{:else if currentStep === 5}
					<Card.Root>
						<Card.Header>
							<Card.Title class="font-serif text-xl font-bold">
								Step 5: Calculate Character Statistics
							</Card.Title>
							<Card.Description>
								Character statistics include Hit Points, Mana Points, Defences (Reflex, Fortitude,
								Will), Break Threshold, Movement Speed, Initiative Die, and Hero Points. In Last
								Arc, always round down unless otherwise stated!
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-6">
							<!-- Primary Statistics Cards -->
							<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
								<!-- Hit Points -->
								<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
									<div class="flex items-center justify-between">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Hit Points (HP)
										</span>
										<span class="font-mono text-2xl font-bold text-foreground">
											{sheet.stats.max_hp}
										</span>
									</div>
									<p class="font-mono text-xs text-muted-foreground">
										Lv 1 ({classRules.base_hp} + {formatSignedModifier(
											sheet.attribute_modifiers.vit
										)} Vit = {sheet.stats.lv1_hp})
										{#if sheet.level > 1}
											+ {sheet.level - 1}×({classRules.hp_per_level} + {formatSignedModifier(
												sheet.attribute_modifiers.vit
											)} Vit)
										{/if}
										{#if sheet.stats.technick_hp_bonus > 0}
											+ {sheet.stats.technick_hp_bonus} (Effects)
										{/if}
									</p>
									<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
										Second Wind: Heal <strong class="font-mono text-foreground"
											>{sheet.stats.second_wind_heal} HP</strong
										>
										({sheet.stats.second_wind_uses}/day)
									</div>
								</div>

								<!-- Mana Points -->
								<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
									<div class="flex items-center justify-between">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Mana Points (MP)
										</span>
										<span class="font-mono text-2xl font-bold text-foreground">
											{sheet.stats.max_mp}
										</span>
									</div>
									<p class="font-mono text-xs text-muted-foreground">
										Lv 1 ({classRules.base_mp} + {formatSignedModifier(
											sheet.attribute_modifiers.mnd
										)} Mnd = {sheet.stats.lv1_mp})
										{#if sheet.level > 1}
											+ {sheet.level - 1}×({classRules.mp_per_level} + {formatSignedModifier(
												sheet.attribute_modifiers.mnd
											)} Mnd)
										{/if}
										{#if sheet.stats.technick_mp_bonus > 0}
											+ {sheet.stats.technick_mp_bonus} (Effects)
										{/if}
									</p>
									<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
										Governs spellcasting &amp; magickal abilities
									</div>
								</div>

								<!-- Break Threshold -->
								<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
									<div class="flex items-center justify-between">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Break Threshold
										</span>
										<span class="font-mono text-2xl font-bold text-foreground">
											{sheet.stats.break_threshold}
										</span>
									</div>
									<p class="font-mono text-xs text-muted-foreground">
										Fortitude Defence ({sheet.stats.defences.fort})
										{#if sheet.stats.break_threshold !== sheet.stats.defences.fort}
											+ {sheet.stats.break_threshold - sheet.stats.defences.fort} (Technicks/Misc)
										{/if}
									</p>
									<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
										Single-hit damage threshold before moving down the Break Gauge
									</div>
								</div>
							</div>

							<!-- Defences Breakdown -->
							<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
								{#each [{ key: 'ref' as const, label: 'Reflex Defence', attr: 'Agi', attrMod: sheet.stats.defences.breakdown.agi_mod, total: sheet.stats.defences.ref }, { key: 'fort' as const, label: 'Fortitude Defence', attr: 'Vit', attrMod: sheet.stats.defences.breakdown.vit_mod, total: sheet.stats.defences.fort }, { key: 'will' as const, label: 'Will Defence', attr: 'Mnd', attrMod: sheet.stats.defences.breakdown.mnd_mod, total: sheet.stats.defences.will }] as defCard (defCard.key)}
									{@const bd = sheet.stats.defences.breakdown}
									<div class="flex flex-col gap-2 rounded-2xl border border-border bg-muted/25 p-4">
										<div class="flex items-center justify-between">
											<span class="text-sm font-bold text-foreground">{defCard.label}</span>
											<Badge variant="default" class="font-mono text-base">
												{defCard.total}
											</Badge>
										</div>
										<div class="flex flex-col gap-1 font-mono text-xs text-muted-foreground">
											<div class="flex justify-between">
												<span>Base + Level</span>
												<span>10 + {bd.level}</span>
											</div>
											<div class="flex justify-between">
												<span>{defCard.attr} Modifier</span>
												<span>{formatSignedModifier(defCard.attrMod)}</span>
											</div>
											<div class="flex justify-between">
												<span>Class Bonus</span>
												<span>+{bd.class[defCard.key]}</span>
											</div>
											<div class="flex justify-between">
												<span>Racial Bonus</span>
												<span>+{bd.race[defCard.key]}</span>
											</div>
											{#if defCard.key === 'ref' && bd.armour_ref > 0}
												<div class="flex justify-between">
													<span>Armour Bonus</span>
													<span>+{bd.armour_ref}</span>
												</div>
											{/if}
											{#if bd.technick[defCard.key] > 0}
												<div class="flex justify-between">
													<span>Technicks</span>
													<span>+{bd.technick[defCard.key]}</span>
												</div>
											{/if}
										</div>
									</div>
								{/each}
							</div>

							<!-- Movement Speed, Initiative Die & Hero Points -->
							<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
								<div
									class="flex items-center justify-between rounded-xl border border-border p-3.5"
								>
									<div class="flex flex-col">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Movement Speed
										</span>
										<span class="text-xs text-muted-foreground">
											{sheet.stats.size} Size ({selectedRace?.name ?? 'Race'})
										</span>
									</div>
									<Badge variant="secondary" class="font-mono text-sm">
										{sheet.stats.speed} squares
									</Badge>
								</div>

								<div
									class="flex items-center justify-between rounded-xl border border-border p-3.5"
								>
									<div class="flex flex-col">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Initiative Die
										</span>
										<span class="text-xs text-muted-foreground">Lowest roll acts first</span>
									</div>
									<Badge variant="secondary" class="font-mono text-sm">
										1{sheet.stats.init_die}
									</Badge>
								</div>

								<div
									class="flex items-center justify-between rounded-xl border border-border p-3.5"
								>
									<div class="flex flex-col">
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Hero Points / Day
										</span>
										<span class="text-xs text-muted-foreground">
											1 at Lv 1, +1 at Lv 6, 11, 16
										</span>
									</div>
									<Badge variant="secondary" class="font-mono text-sm">
										{sheet.stats.hero_points_max}
									</Badge>
								</div>
							</div>

							<!-- Optional Misc Modifiers -->
							<div class="flex flex-col gap-3 rounded-2xl border border-border/70 bg-card/50 p-4">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Optional Misc. Modifiers (Custom Bonuses / Relics)
								</span>
								<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-6">
									<Field.Field>
										<Field.FieldLabel for="misc-hp">Misc HP</Field.FieldLabel>
										<Input
											id="misc-hp"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.hp}
										/>
									</Field.Field>
									<Field.Field>
										<Field.FieldLabel for="misc-mp">Misc MP</Field.FieldLabel>
										<Input
											id="misc-mp"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.mp}
										/>
									</Field.Field>
									<Field.Field>
										<Field.FieldLabel for="misc-ref">Misc Ref</Field.FieldLabel>
										<Input
											id="misc-ref"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.ref}
										/>
									</Field.Field>
									<Field.Field>
										<Field.FieldLabel for="misc-fort">Misc Fort</Field.FieldLabel>
										<Input
											id="misc-fort"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.fort}
										/>
									</Field.Field>
									<Field.Field>
										<Field.FieldLabel for="misc-will">Misc Will</Field.FieldLabel>
										<Input
											id="misc-will"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.will}
										/>
									</Field.Field>
									<Field.Field>
										<Field.FieldLabel for="misc-bt">Misc Break</Field.FieldLabel>
										<Input
											id="misc-bt"
											type="number"
											class="font-mono"
											bind:value={build.misc_modifiers.break_threshold}
										/>
									</Field.Field>
								</Field.FieldGroup>
							</div>
						</Card.Content>
					</Card.Root>

					<!-- STEP 6: SELECT SKILLS -->
				{:else if currentStep === 6}
					<Card.Root>
						<Card.Header class="pb-2">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<Card.Title class="font-serif text-lg font-bold">
									Step 6: Select Trained Skills
								</Card.Title>
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge
										variant={sheet.skills.slots_remaining === 0
											? 'default'
											: sheet.skills.slots_remaining > 0
												? 'secondary'
												: 'destructive'}
										class="font-mono"
									>
										Trained: {sheet.skills.slots_used} / {sheet.skills.slots_total}
									</Badge>
									{#if sheet.skills.focus_slots_total > 0}
										<Badge variant="outline" class="font-mono">
											Skill Focus (+5): {sheet.skills.focus_slots_used} / {sheet.skills
												.focus_slots_total}
										</Badge>
									{/if}
								</div>
							</div>
							<Card.Description class="text-xs">
								Characters can only be trained in skills on their class skill list (or granted by
								their race). Trained skills receive a +5 bonus. Skill Check Modifier =
								<code class="font-mono">floor(Level / 2) + Attribute Mod + 5 (if trained)</code>.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<InputGroup.Root class="max-w-md flex-1">
									<InputGroup.Addon align="inline-start">
										<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
									</InputGroup.Addon>
									<InputGroup.Input
										type="search"
										placeholder="Search skills by name or attribute..."
										bind:value={skillSearch}
										aria-label="Search skills"
									/>
								</InputGroup.Root>

								<Toggle
									variant="outline"
									size="sm"
									pressed={skillOnlyClass}
									onPressedChange={(v) => (skillOnlyClass = v)}
								>
									<span>{skillOnlyClass ? 'Showing Class Skills' : 'Showing All Skills'}</span>
								</Toggle>
							</div>

							<div
								class="grid max-h-[calc(100dvh-var(--nav-height)-21rem)] min-h-64 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2"
							>
								{#each filteredSkills as sk (sk.name)}
									<div
										class={cn(
											'flex flex-col justify-between gap-1.5 rounded-xl border p-2.5 transition-colors',
											sk.trained
												? 'border-primary bg-primary/10'
												: 'border-border bg-card hover:bg-muted/30'
										)}
									>
										<div class="flex items-start justify-between gap-2">
											<div class="flex min-w-0 flex-col gap-0.5">
												<div class="flex flex-wrap items-center gap-1">
													<button
														type="button"
														onclick={() => inspectSkill(sk)}
														class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{sk.name}
													</button>
													<Badge variant="outline" class="h-4 px-1.5 font-mono text-[10px]">
														{sk.attribute}
													</Badge>
													{#if sk.class_skill}
														<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">Class</Badge>
													{/if}
													{#if sk.trained_only}
														<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
															Trained Only
														</Badge>
													{/if}
												</div>
												<span class="line-clamp-1 text-[11px] text-muted-foreground">
													{sk.description}
												</span>
											</div>

											<div class="flex shrink-0 items-center gap-1.5">
												<span class="font-mono text-base font-bold text-foreground">
													{formatSignedModifier(sk.modifier)}
												</span>
											</div>
										</div>

										<div class="flex flex-wrap items-center justify-between gap-1.5">
											<span class="font-mono text-[10px] text-muted-foreground">
												1/2 Lv (+{sk.breakdown.half_level}) · Attr ({formatSignedModifier(
													sk.breakdown.attribute_mod
												)})
												{#if sk.trained}
													· +5
												{/if}
												{#if sk.focused}
													· Focus +5
												{/if}
												{#if sk.breakdown.racial_bonus}
													· Race +{sk.breakdown.racial_bonus}
												{/if}
												{#if sk.breakdown.talent_bonus}
													· Talent +{sk.breakdown.talent_bonus}
												{/if}
											</span>

											<div class="flex items-center gap-1">
												{#if sk.trained && sheet.skills.focus_slots_total > 0}
													<Button
														type="button"
														variant={sk.focused ? 'default' : 'outline'}
														size="xs"
														onclick={() => toggleFocusedSkill(sk.name)}
													>
														{sk.focused ? 'Focused (+5)' : 'Focus'}
													</Button>
												{/if}
												<Button
													type="button"
													variant={sk.trained ? 'default' : 'outline'}
													size="xs"
													disabled={!sk.class_skill && !sk.trained}
													onclick={() => toggleTrainedSkill(sk.name)}
												>
													{sk.trained ? 'Trained (+5)' : 'Train'}
												</Button>
											</div>
										</div>
									</div>
								{/each}
							</div>
						</Card.Content>
					</Card.Root>

					<!-- STEP 7: SELECT TECHNICKS -->
				{:else if currentStep === 7}
					<Card.Root>
						<Card.Header class="pb-2">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<Card.Title class="font-serif text-lg font-bold">
									Step 7: Select Technicks
								</Card.Title>
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge
										variant={sheet.technicks.character_selected.length <=
										sheet.technicks.character_slots_total
											? 'default'
											: 'destructive'}
										class="font-mono"
									>
										Character: {sheet.technicks.character_selected.length} / {sheet.technicks
											.character_slots_total}
									</Badge>
									{#if sheet.technicks.class_bonus_slots_total > 0}
										<Badge
											variant={sheet.technicks.class_bonus_selected.length <=
											sheet.technicks.class_bonus_slots_total
												? 'secondary'
												: 'destructive'}
											class="font-mono"
										>
											Class Bonus: {sheet.technicks.class_bonus_selected.length} / {sheet.technicks
												.class_bonus_slots_total}
										</Badge>
									{/if}
								</div>
							</div>
							<Card.Description class="text-xs">
								Lv 1 begins with 1 character technick (humans gain +1 from Versatile), +1 character
								technick every odd level, and +1 class bonus technick every even level.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3">
							<!-- Compact Starting & Selected Technicks Strip -->
							<div
								class="flex flex-col gap-2 rounded-xl border border-border bg-muted/25 p-2.5 text-xs"
							>
								<div class="flex flex-wrap items-center gap-1">
									<span class="font-bold text-muted-foreground"
										>Starting ({selectedClass?.name ?? 'Class'}):</span
									>
									{#each sheet.technicks.starting as st (st)}
										<button
											type="button"
											onclick={() => inspectTechnick(st)}
											class="rounded-md border border-border bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground transition-opacity hover:opacity-85"
										>
											{st}
										</button>
									{/each}
								</div>

								<div class="flex flex-wrap items-center gap-1">
									<span class="font-bold text-foreground">
										Character ({sheet.technicks.character_selected.length}/{sheet.technicks
											.character_slots_total}):
									</span>
									{#if sheet.technicks.character_selected.length === 0}
										<span class="text-muted-foreground">None selected</span>
									{:else}
										{#each sheet.technicks.character_selected as ct, idx (`ct-${idx}-${ct}`)}
											<Badge variant="default" class="h-5 gap-1 px-1.5 text-[10px]">
												<button
													type="button"
													onclick={() => inspectTechnick(ct)}
													class="hover:underline"
												>
													{ct}
												</button>
												<button
													type="button"
													onclick={() => removeTechnickAt(idx, 'character')}
													class="ml-0.5 hover:opacity-80"
													aria-label={`Remove ${ct}`}
												>
													×
												</button>
											</Badge>
										{/each}
									{/if}

									{#if sheet.technicks.class_bonus_slots_total > 0}
										<span class="ml-2 font-bold text-foreground">
											Class Bonus ({sheet.technicks.class_bonus_selected.length}/{sheet.technicks
												.class_bonus_slots_total}):
										</span>
										{#if sheet.technicks.class_bonus_selected.length === 0}
											<span class="text-muted-foreground">None</span>
										{:else}
											{#each sheet.technicks.class_bonus_selected as bt, idx (`bt-${idx}-${bt}`)}
												<Badge variant="secondary" class="h-5 gap-1 px-1.5 text-[10px]">
													<button
														type="button"
														onclick={() => inspectTechnick(bt)}
														class="hover:underline"
													>
														{bt}
													</button>
													<button
														type="button"
														onclick={() => removeTechnickAt(idx, 'class_bonus')}
														class="ml-0.5 hover:opacity-80"
														aria-label={`Remove ${bt}`}
													>
														×
													</button>
												</Badge>
											{/each}
										{/if}
									{/if}
								</div>
							</div>

							<!-- Technick Pool Tabs & Search -->
							<div class="flex flex-wrap items-center justify-between gap-2">
								{#if sheet.technicks.class_bonus_slots_total > 0}
									<Tabs.Root
										value={technickTab}
										onValueChange={(v) => {
											if (v === 'character' || v === 'class_bonus') technickTab = v;
										}}
									>
										<Tabs.List>
											<Tabs.Trigger value="character">Character Technicks (Any)</Tabs.Trigger>
											<Tabs.Trigger value="class_bonus">
												{selectedClass?.name ?? 'Class'} Bonus Technicks
											</Tabs.Trigger>
										</Tabs.List>
									</Tabs.Root>
								{/if}

								<div class="flex flex-1 flex-wrap items-center justify-end gap-2">
									<InputGroup.Root class="max-w-xs flex-1">
										<InputGroup.Addon align="inline-start">
											<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
										</InputGroup.Addon>
										<InputGroup.Input
											type="search"
											placeholder="Search technicks..."
											bind:value={technickSearch}
											aria-label="Search technicks"
										/>
									</InputGroup.Root>

									<Toggle
										variant="outline"
										size="sm"
										pressed={technickOnlyMet}
										onPressedChange={(v) => (technickOnlyMet = v)}
									>
										<span>Prerequisites Met Only</span>
									</Toggle>
								</div>
							</div>

							<!-- Technick Cards Grid (Scrollable) -->
							{#if deferredLoading && options.technicks.length === 0}
								<div
									class="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground"
								>
									<Spinner class="size-5 text-primary" />
									<span>Loading technicks catalog...</span>
								</div>
							{:else}
								{@const activeTechList =
									technickTab === 'class_bonus' && sheet.technicks.class_bonus_slots_total > 0
										? filteredClassBonusTechnicks
										: filteredCharacterTechnicks}
								<div
									class="grid max-h-[calc(100dvh-var(--nav-height)-24rem)] min-h-60 grid-cols-1 gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2"
								>
									{#each activeTechList as tech (tech.id)}
										{@const prereq = evaluatePrerequisites(tech.prerequisites, {
											level: sheet.level,
											finalAttributes: sheet.attributes,
											trainedSkills: sheet.skills.trained_skills,
											activeTechnicks: sheet.technicks.all,
											selectedTalents: sheet.talents.selected
										})}
										{@const isAlreadyTaken = sheet.technicks.all.some(
											(t) => t.toLowerCase() === tech.name.toLowerCase()
										)}
										{@const canTakeMulti = MULTI_TAKE_TECHNICKS.has(tech.name.toLowerCase())}
										{@const previewEffects = previewEntryEffects({
											sourceType: 'technick',
											name: tech.name,
											description: tech.description,
											special: tech.special,
											level: sheet.level,
											intMod: sheet.attribute_modifiers.int,
											knownSkillNames: sheet.skills.list.map((s) => s.name)
										})}
										<div
											class={cn(
												'flex flex-col justify-between gap-2 rounded-xl border p-2.5',
												isAlreadyTaken ? 'border-primary bg-primary/10' : 'border-border bg-card'
											)}
										>
											<div class="flex flex-col gap-1">
												<div class="flex flex-wrap items-center justify-between gap-1.5">
													<button
														type="button"
														onclick={() => inspectTechnick(tech)}
														class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{tech.name}
													</button>
													<div class="flex items-center gap-1">
														{#if isAlreadyTaken}
															<Badge variant="default" class="h-4 px-1.5 text-[10px]">Active</Badge>
														{/if}
														<Button
															type="button"
															variant={isAlreadyTaken && !canTakeMulti ? 'secondary' : 'outline'}
															size="xs"
															disabled={!prereq.met || (isAlreadyTaken && !canTakeMulti)}
															onclick={() =>
																addTechnick(
																	tech.name,
																	technickTab === 'class_bonus' &&
																		sheet.technicks.class_bonus_slots_total > 0
																		? 'class_bonus'
																		: 'character'
																)}
														>
															<HugeiconsIcon
																icon={PlusSignIcon}
																strokeWidth={2}
																data-icon="inline-start"
															/>
															<span>
																{isAlreadyTaken
																	? canTakeMulti
																		? 'Take Again'
																		: 'Selected'
																	: 'Select'}
															</span>
														</Button>
													</div>
												</div>

												{#if previewEffects.length > 0}
													<div class="flex flex-wrap gap-1">
														{#each previewEffects as eff (eff.id)}
															<Badge
																variant={eff.active ? 'default' : 'outline'}
																class="h-4 px-1.5 font-mono text-[10px]"
																title={eff.condition ?? 'Applies automatically to character sheet'}
															>
																{eff.active ? eff.label : `Situational: ${eff.label}`}
															</Badge>
														{/each}
													</div>
												{/if}

												{#if (tech.prerequisites ?? []).length > 0}
													<div class="flex flex-wrap gap-1">
														{#each prereq.items as reqItem (reqItem.text)}
															<Badge
																variant={reqItem.met ? 'secondary' : 'outline'}
																class={cn(
																	'h-4 px-1.5 text-[10px]',
																	!reqItem.met && 'border-destructive/50 text-destructive'
																)}
															>
																{reqItem.met ? '✓' : '✗'}
																{reqItem.text}
															</Badge>
														{/each}
													</div>
												{/if}

												<p class="text-[11px] leading-snug text-muted-foreground">
													{tech.description}
												</p>
												{#if tech.special}
													<p class="text-[10px] text-muted-foreground italic">
														Special: {tech.special}
													</p>
												{/if}
											</div>
										</div>
									{/each}
								</div>
							{/if}
						</Card.Content>
					</Card.Root>

					<!-- STEP 8: SELECT A TALENT -->
				{:else if currentStep === 8}
					<Card.Root>
						<Card.Header class="pb-2">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<Card.Title class="font-serif text-lg font-bold">
									Step 8: Select Class Talents ({selectedClass?.name ?? 'Base Class'})
								</Card.Title>
								<Badge
									variant={sheet.talents.selected.length <= sheet.talents.slots_total
										? 'default'
										: 'destructive'}
									class="font-mono"
								>
									Talents: {sheet.talents.selected.length} / {sheet.talents.slots_total}
								</Badge>
							</div>
							<Card.Description class="text-xs">
								At 1st level (and every odd class level thereafter), select a talent from one of
								your class’s talent trees for which you meet the prerequisites.
							</Card.Description>
						</Card.Header>

						<Card.Content>
							<div
								class="flex max-h-[calc(100dvh-var(--nav-height)-19rem)] min-h-64 flex-col gap-3 overflow-y-auto pr-1"
							>
								{#each classRules.talent_trees as tree (tree.name)}
									<div class="flex flex-col gap-2 rounded-xl border border-border bg-muted/20 p-3">
										<div class="flex flex-col">
											<h3 class="font-serif text-sm font-bold text-foreground">
												{tree.name} Talent Tree
											</h3>
											{#if tree.description}
												<p class="text-[11px] text-muted-foreground">{tree.description}</p>
											{/if}
										</div>

										<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
											{#each tree.talents as talent (talent.name)}
												{@const isSelected = sheet.talents.selected.includes(talent.name)}
												{@const prereq = evaluatePrerequisites(talent.prerequisites, {
													level: sheet.level,
													finalAttributes: sheet.attributes,
													trainedSkills: sheet.skills.trained_skills,
													activeTechnicks: sheet.technicks.all,
													selectedTalents: sheet.talents.selected
												})}
												{@const previewEffects = previewEntryEffects({
													sourceType: 'talent',
													name: talent.name,
													description: talent.description,
													level: sheet.level,
													intMod: sheet.attribute_modifiers.int,
													knownSkillNames: sheet.skills.list.map((s) => s.name)
												})}
												<div
													class={cn(
														'flex flex-col justify-between gap-1.5 rounded-xl border p-2.5',
														isSelected
															? 'border-primary bg-primary/10'
															: 'border-border bg-background'
													)}
												>
													<div class="flex flex-col gap-1">
														<div class="flex items-center justify-between gap-1.5">
															<span class="text-xs font-bold text-foreground">{talent.name}</span>
															<Button
																type="button"
																variant={isSelected ? 'default' : 'outline'}
																size="xs"
																disabled={!isSelected && !prereq.met}
																onclick={() => toggleTalent(talent.name)}
															>
																{isSelected ? 'Remove' : 'Select'}
															</Button>
														</div>

														{#if previewEffects.length > 0}
															<div class="flex flex-wrap gap-1">
																{#each previewEffects as eff (eff.id)}
																	<Badge
																		variant={eff.active ? 'default' : 'outline'}
																		class="h-4 px-1.5 font-mono text-[10px]"
																		title={eff.condition ??
																			'Applies automatically to character sheet'}
																	>
																		{eff.active ? eff.label : `Situational: ${eff.label}`}
																	</Badge>
																{/each}
															</div>
														{/if}

														{#if (talent.prerequisites ?? []).length > 0}
															<div class="flex flex-wrap gap-1">
																{#each prereq.items as reqItem (reqItem.text)}
																	<Badge
																		variant={reqItem.met ? 'secondary' : 'outline'}
																		class={cn(
																			'h-4 px-1.5 text-[10px]',
																			!reqItem.met && 'border-destructive/50 text-destructive'
																		)}
																	>
																		{reqItem.met ? '✓' : '✗'}
																		{reqItem.text}
																	</Badge>
																{/each}
															</div>
														{/if}

														<p class="text-[11px] leading-snug text-muted-foreground">
															{talent.description}
														</p>
													</div>
												</div>
											{/each}
										</div>
									</div>
								{/each}
							</div>
						</Card.Content>
					</Card.Root>

					<!-- STEP 9: PURCHASE STARTING EQUIPMENT -->
				{:else if currentStep === 9}
					<Card.Root>
						<Card.Header class="pb-2">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<Card.Title class="font-serif text-lg font-bold">
									Step 9: Purchase Starting Equipment &amp; Repertoire
								</Card.Title>
								<div class="flex flex-wrap items-center gap-1.5 font-mono">
									<Badge variant={sheet.equipment.gold_remaining >= 0 ? 'default' : 'destructive'}>
										{sheet.equipment.gold_remaining} / {sheet.equipment.starting_gold} gp remaining
									</Badge>
									<Badge variant="outline">
										Bulk {sheet.equipment.bulk_total} / {sheet.equipment.bulk_limit}
									</Badge>
								</div>
							</div>
							<Card.Description class="text-xs">
								Starting gold: {classRules.starting_gold} gp ({selectedClass?.name ?? 'Class'}).
								Level 1 characters are restricted to Common gear unless unlocked.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3">
							<!-- Current Inventory & Equipped Loadout (Compact & Scrollable) -->
							<div class="flex flex-col gap-2 rounded-xl border border-border bg-muted/25 p-2.5">
								<div class="flex flex-wrap items-center justify-between gap-2">
									<span class="text-xs font-bold text-foreground">
										Purchased Gear &amp; Loadout ({sheet.equipment.items.length} items)
									</span>
									<Toggle
										variant="outline"
										size="sm"
										pressed={build.allow_uncommon_gear}
										onPressedChange={(v) => (build.allow_uncommon_gear = v)}
									>
										<span class="text-xs">
											{build.allow_uncommon_gear ? 'All Availabilities' : 'Lv 1 Common Only'}
										</span>
									</Toggle>
								</div>

								{#if sheet.equipment.items.length === 0}
									<p class="text-[11px] text-muted-foreground">
										No equipment purchased yet. Browse weapons, armour, shields, and gear below.
									</p>
								{:else}
									<div
										class="grid max-h-28 grid-cols-1 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2"
									>
										{#each sheet.equipment.items as item, idx (`inv-${item.category}-${item.name}`)}
											<div
												class="flex items-center justify-between gap-1.5 rounded-lg border border-border bg-background px-2.5 py-1.5"
											>
												<div class="flex min-w-0 flex-col">
													<div class="flex flex-wrap items-center gap-1">
														<button
															type="button"
															onclick={() => inspectEquipage(item)}
															class="truncate text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
														>
															{item.name}
														</button>
														<Badge variant="outline" class="h-4 px-1 text-[9px]">
															{item.category}
														</Badge>
													</div>
													<span class="font-mono text-[10px] text-muted-foreground">
														{item.cost_value * item.quantity} gp
														{#if item.damage}
															· {item.damage}
														{/if}
														{#if item.reflex_bonus}
															· +{item.reflex_bonus} Ref
														{/if}
														{#if item.damage_reduction}
															· DR {item.damage_reduction}
														{/if}
													</span>
												</div>

												<div class="flex shrink-0 items-center gap-1">
													<Button
														type="button"
														variant={item.equipped ? 'default' : 'outline'}
														size="xs"
														onclick={() => toggleEquipmentEquipped(idx)}
													>
														{item.equipped ? 'Equipped' : 'Equip'}
													</Button>
													<Button
														type="button"
														variant="ghost"
														size="icon-xs"
														onclick={() => updateEquipmentQuantity(idx, -1)}
														aria-label="Decrease quantity"
													>
														<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
													</Button>
													<span class="w-4 text-center font-mono text-xs font-bold">
														{item.quantity}
													</span>
													<Button
														type="button"
														variant="ghost"
														size="icon-xs"
														onclick={() => updateEquipmentQuantity(idx, 1)}
														aria-label="Increase quantity"
													>
														<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
													</Button>
												</div>
											</div>
										{/each}
									</div>
								{/if}
							</div>

							<!-- Section Tabs: Equipage Shop / Spells / Performances -->
							<Tabs.Root
								value={equipSectionTab}
								onValueChange={(v) => {
									if (v === 'shop' || v === 'spells' || v === 'performances') {
										equipSectionTab = v;
									}
								}}
							>
								<Tabs.List>
									<Tabs.Trigger value="shop">
										<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-3.5" />
										<span>Equipage Catalog ({filteredEquipage.length})</span>
									</Tabs.Trigger>
									{#if sheet.spellbook.arcane_study_count > 0 || build.spells.length > 0}
										<Tabs.Trigger value="spells">
											<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-3.5" />
											<span>
												Known Spells ({build.spells.length}/{sheet.spellbook.max_spells_known})
											</span>
										</Tabs.Trigger>
									{/if}
									{#if sheet.spellbook.bardic_study_count > 0 || build.performances.length > 0}
										<Tabs.Trigger value="performances">
											<HugeiconsIcon icon={MusicNote01Icon} strokeWidth={2} class="size-3.5" />
											<span>
												Performances ({build.performances.length}/{sheet.spellbook
													.max_performances_known})
											</span>
										</Tabs.Trigger>
									{/if}
								</Tabs.List>

								<Tabs.Content value="shop" class="flex flex-col gap-2.5 pt-2">
									<div class="grid grid-cols-1 gap-2 sm:grid-cols-12">
										<div class="sm:col-span-7">
											<InputGroup.Root class="w-full">
												<InputGroup.Addon align="inline-start">
													<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
												</InputGroup.Addon>
												<InputGroup.Input
													type="search"
													placeholder="Search weapons, armour, shields, potions, packs..."
													bind:value={equipSearch}
													aria-label="Search equipage"
												/>
											</InputGroup.Root>
										</div>

										<div class="sm:col-span-5">
											<Select.Root
												type="single"
												value={equipCategory}
												onValueChange={(v) => (equipCategory = v || 'all')}
											>
												<Select.Trigger class="w-full" aria-label="Filter equipment category">
													<span class="truncate">
														{equipCategory === 'all' ? 'All Categories' : equipCategory}
													</span>
												</Select.Trigger>
												<Select.Content>
													<Select.Group>
														<Select.Item value="all" label="All Categories">
															All Categories
														</Select.Item>
														{#each equipCategories as cat (cat)}
															<Select.Item value={cat} label={cat}>{cat}</Select.Item>
														{/each}
													</Select.Group>
												</Select.Content>
											</Select.Root>
										</div>
									</div>

									{#if deferredLoading && options.equipage.length === 0}
										<div
											class="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground"
										>
											<Spinner class="size-5 text-primary" />
											<span>Loading equipage catalog...</span>
										</div>
									{:else}
										<div
											class="grid max-h-[calc(100dvh-var(--nav-height)-25rem)] min-h-56 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2"
										>
											{#each filteredEquipage.slice(0, 80) as item (`${item.category}:${item.name}`)}
												{@const wpnClass = classifyWeaponForWielder(item, sheet.stats.size)}
												<div
													class="flex flex-col justify-between gap-1.5 rounded-xl border border-border bg-card p-2.5"
												>
													<div class="flex flex-col gap-1">
														<div class="flex items-center justify-between gap-1.5">
															<button
																type="button"
																onclick={() => inspectEquipage(item)}
																class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
															>
																{item.name}
															</button>
															<Button
																type="button"
																variant="outline"
																size="xs"
																onclick={() => addEquipmentItem(item)}
															>
																<HugeiconsIcon
																	icon={PlusSignIcon}
																	strokeWidth={2}
																	data-icon="inline-start"
																/>
																<span class="font-mono">Buy ({item.cost_value} gp)</span>
															</Button>
														</div>
														<div class="flex flex-wrap gap-1 text-[10px]">
															<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
																{item.category}
															</Badge>
															{#if item.size}
																<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
																	{item.size}
																</Badge>
															{/if}
															{#if wpnClass.is_light}
																<Badge
																	variant="secondary"
																	class="h-4 px-1.5 text-[10px]"
																	title="Light weapon (1/10 Bulk, throwable, compatible with Weapon Finesse)"
																>
																	Light · 1/10 Bulk
																</Badge>
															{/if}
															{#if item.availability}
																<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
																	{item.availability}
																</Badge>
															{/if}
															{#if item.damage}
																<Badge variant="secondary" class="h-4 px-1.5 font-mono text-[10px]">
																	{item.damage}
																	{item.damage_type ?? ''}
																</Badge>
															{/if}
															{#if item.reflex_bonus}
																<Badge variant="secondary" class="h-4 px-1.5 font-mono text-[10px]">
																	+{item.reflex_bonus} Ref / DR {item.damage_reduction ?? 0}
																</Badge>
															{/if}
														</div>
														{#if item.description}
															<p class="line-clamp-1 text-[11px] text-muted-foreground">
																{item.description}
															</p>
														{/if}
													</div>
												</div>
											{/each}
										</div>
									{/if}
								</Tabs.Content>

								<Tabs.Content value="spells" class="flex flex-col gap-2.5 pt-2">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div class="flex flex-wrap items-center gap-2">
											<p class="text-xs text-muted-foreground">
												Arcane Study allows up to <strong class="font-mono text-foreground"
													>{sheet.spellbook.max_spells_known}</strong
												>
												spells (1 + Int mod per Arcane Study).
											</p>
											{#if build.spells.length > sheet.spellbook.max_spells_known}
												<Badge variant="destructive" class="font-mono text-[10px]">
													Over limit ({build.spells.length}/{sheet.spellbook.max_spells_known})
												</Badge>
											{/if}
										</div>
										<InputGroup.Root class="max-w-xs flex-1">
											<InputGroup.Addon align="inline-start">
												<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
											</InputGroup.Addon>
											<InputGroup.Input
												type="search"
												placeholder="Search spells..."
												bind:value={spellSearch}
											/>
										</InputGroup.Root>
									</div>
									<div
										class="grid max-h-[calc(100dvh-var(--nav-height)-25rem)] min-h-56 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2"
									>
										{#each filteredSpells as spell (spell.id)}
											{@const isLearned = build.spells.includes(spell.name)}
											<div
												class={cn(
													'flex items-center justify-between gap-2 rounded-xl border p-2.5',
													isLearned ? 'border-primary bg-primary/10' : 'border-border bg-card'
												)}
											>
												<div class="flex min-w-0 flex-col">
													<div class="flex items-center gap-1.5">
														<button
															type="button"
															onclick={() => inspectMagick(spell)}
															class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
														>
															{spell.name}
														</button>
														{#if spell.school}
															<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
																{spell.school}
															</Badge>
														{/if}
														{#if spell.mp_cost != null}
															<Badge variant="secondary" class="h-4 px-1.5 font-mono text-[10px]">
																{spell.mp_cost} MP
															</Badge>
														{/if}
													</div>
													<span class="line-clamp-1 text-[11px] text-muted-foreground">
														{spell.description ?? ''}
													</span>
												</div>
												<Button
													type="button"
													variant={isLearned ? 'default' : 'outline'}
													size="xs"
													onclick={() => toggleSpell(spell.name)}
												>
													{isLearned ? 'Learned' : 'Learn'}
												</Button>
											</div>
										{/each}
									</div>
								</Tabs.Content>

								<Tabs.Content value="performances" class="flex flex-col gap-2.5 pt-2">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div class="flex flex-wrap items-center gap-2">
											<p class="text-xs text-muted-foreground">
												Bardic Study allows up to <strong class="font-mono text-foreground"
													>{sheet.spellbook.max_performances_known}</strong
												>
												performances (1 + Int mod per Bardic Study).
											</p>
											{#if build.performances.length > sheet.spellbook.max_performances_known}
												<Badge variant="destructive" class="font-mono text-[10px]">
													Over limit ({build.performances.length}/{sheet.spellbook
														.max_performances_known})
												</Badge>
											{/if}
										</div>
										<InputGroup.Root class="max-w-xs flex-1">
											<InputGroup.Addon align="inline-start">
												<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
											</InputGroup.Addon>
											<InputGroup.Input
												type="search"
												placeholder="Search performances..."
												bind:value={perfSearch}
											/>
										</InputGroup.Root>
									</div>
									<div
										class="grid max-h-[calc(100dvh-var(--nav-height)-25rem)] min-h-56 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2"
									>
										{#each filteredPerformances as perf (perf.id)}
											{@const isLearned = build.performances.includes(perf.name)}
											<div
												class={cn(
													'flex items-center justify-between gap-2 rounded-xl border p-2.5',
													isLearned ? 'border-primary bg-primary/10' : 'border-border bg-card'
												)}
											>
												<div class="flex min-w-0 flex-col">
													<button
														type="button"
														onclick={() => inspectPerformance(perf)}
														class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{perf.name}
													</button>
													<span class="line-clamp-1 text-[11px] text-muted-foreground">
														{perf.description ?? ''}
													</span>
												</div>
												<Button
													type="button"
													variant={isLearned ? 'default' : 'outline'}
													size="xs"
													onclick={() => togglePerformance(perf.name)}
												>
													{isLearned ? 'Learned' : 'Learn'}
												</Button>
											</div>
										{/each}
									</div>
								</Tabs.Content>
							</Tabs.Root>
						</Card.Content>
					</Card.Root>

					<!-- STEP 10: FINISHING TOUCHES -->
				{:else if currentStep === 10}
					<Card.Root>
						<Card.Header>
							<Card.Title class="font-serif text-xl font-bold">
								Step 10: Finishing Touches
							</Card.Title>
							<Card.Description>
								Give your character an ethos appropriate to their morals and values, name your
								character, select bonus languages, and detail their appearance and background.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-6">
							{#if sheet.warnings.length > 0}
								<Alert.Root>
									<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
									<Alert.Title>Character Sheet Review</Alert.Title>
									<Alert.Description>
										<ul class="list-disc pl-4 text-xs">
											{#each sheet.warnings as warn (warn)}
												<li>{warn}</li>
											{/each}
										</ul>
									</Alert.Description>
								</Alert.Root>
							{/if}

							<Field.FieldGroup class="grid grid-cols-1 gap-4 sm:grid-cols-2">
								<Field.Field>
									<Field.FieldLabel for="finish-char-name">Character Name *</Field.FieldLabel>
									<Input
										id="finish-char-name"
										type="text"
										placeholder="e.g. Ramza Beoulve"
										required
										bind:value={build.name}
									/>
								</Field.Field>

								<Field.Field>
									<Field.FieldLabel for="finish-char-ethos">
										Ethos (Morals &amp; Values)
									</Field.FieldLabel>
									<Input
										id="finish-char-ethos"
										type="text"
										placeholder="e.g. Honour & Duty"
										bind:value={build.bio.ethos}
									/>
									<div class="flex flex-wrap gap-1 pt-1">
										{#each ETHOS_SUGGESTIONS as suggestion (suggestion)}
											<button
												type="button"
												onclick={() => (build.bio.ethos = suggestion)}
												class="rounded-md bg-muted px-2 py-0.5 text-[10px] text-muted-foreground hover:bg-primary/15 hover:text-primary"
											>
												{suggestion}
											</button>
										{/each}
									</div>
								</Field.Field>
							</Field.FieldGroup>

							<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-4">
								<Field.Field>
									<Field.FieldLabel for="bio-gender">Gender</Field.FieldLabel>
									<Input id="bio-gender" type="text" bind:value={build.bio.gender} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-age">Age</Field.FieldLabel>
									<Input id="bio-age" type="text" bind:value={build.bio.age} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-height">Height</Field.FieldLabel>
									<Input id="bio-height" type="text" bind:value={build.bio.height} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-weight">Weight</Field.FieldLabel>
									<Input id="bio-weight" type="text" bind:value={build.bio.weight} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-eyes">Eye Colour</Field.FieldLabel>
									<Input id="bio-eyes" type="text" bind:value={build.bio.eye_colour} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-skin">Skin Colour</Field.FieldLabel>
									<Input id="bio-skin" type="text" bind:value={build.bio.skin_colour} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-hair">Hair Colour</Field.FieldLabel>
									<Input id="bio-hair" type="text" bind:value={build.bio.hair_colour} />
								</Field.Field>
								<Field.Field>
									<Field.FieldLabel for="bio-deity">Deity / Patron</Field.FieldLabel>
									<Input id="bio-deity" type="text" bind:value={build.bio.deity} />
								</Field.Field>
							</Field.FieldGroup>

							<!-- Known & Bonus Languages -->
							<div class="flex flex-col gap-2 rounded-2xl border border-border bg-muted/25 p-4">
								<div class="flex flex-wrap items-center justify-between gap-2">
									<span class="text-xs font-bold uppercase">Known Languages</span>
									<Badge variant="secondary" class="font-mono text-xs">
										Bonus Languages (Int + Linguist): {build.bonus_languages.length} / {sheet.bio
											.bonus_language_slots ?? 0}
									</Badge>
								</div>
								<div class="flex flex-wrap gap-1.5">
									{#each KNOWN_WORLD_LANGUAGES as lang (lang)}
										{@const isRacial = raceRules.known_languages.includes(lang)}
										{@const isPicked = build.bonus_languages.includes(lang)}
										<Button
											type="button"
											variant={isRacial || isPicked ? 'default' : 'outline'}
											size="xs"
											disabled={isRacial}
											onclick={() => toggleBonusLanguage(lang)}
										>
											{lang}
											{isRacial ? '(Racial)' : ''}
										</Button>
									{/each}
								</div>
							</div>

							<Field.FieldGroup class="grid grid-cols-1 gap-4">
								<Field.Field>
									<Field.FieldLabel for="bio-background">
										Background, Personality &amp; Notes
									</Field.FieldLabel>
									<Textarea
										id="bio-background"
										rows={4}
										placeholder="Detail your character's history, allegiances, and goals..."
										bind:value={build.bio.background}
									/>
								</Field.Field>
							</Field.FieldGroup>
						</Card.Content>
					</Card.Root>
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
			<aside
				aria-label="Live Character Summary"
				class="sticky top-[calc(var(--nav-height)+1rem)] flex flex-col gap-4"
			>
				<Card.Root class="border border-border/80">
					<Card.Header class="border-b border-border/60 pb-3">
						<div class="flex items-center justify-between gap-2">
							<Card.Title class="font-serif text-base font-bold">
								{build.name.trim() || 'Unnamed Hero'}
							</Card.Title>
							<Badge variant="default" class="font-mono">Lv {sheet.level}</Badge>
						</div>
						<Card.Description class="flex flex-wrap items-center gap-1.5 text-xs">
							<span>{selectedRace?.name ?? 'No Race'}</span>
							<span>·</span>
							<span>{selectedClass?.name ?? 'No Class'}</span>
							<span>·</span>
							<span class="font-mono">Init 1{sheet.stats.init_die}</span>
						</Card.Description>
					</Card.Header>

					<Card.Content class="flex flex-col gap-3 pt-3">
						<!-- Vitals & Defences Grid -->
						<div class="grid grid-cols-3 gap-2 rounded-xl bg-muted/40 p-2.5 text-center">
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">HP</span>
								<span class="font-mono text-base font-bold text-foreground">
									{sheet.stats.max_hp}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">MP</span>
								<span class="font-mono text-base font-bold text-foreground">
									{sheet.stats.max_mp}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">Break</span>
								<span class="font-mono text-base font-bold text-foreground">
									{sheet.stats.break_threshold}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">
									Reflex
								</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.ref}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">
									Fortitude
								</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.fort}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">Will</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.will}
								</span>
							</div>
						</div>

						<!-- Attributes 3x2 Grid -->
						<div class="grid grid-cols-3 gap-1.5">
							{#each ATTRIBUTES as attrKey (attrKey)}
								{@const d = sheet.attributes_detail[attrKey]}
								<div
									class="flex flex-col items-center rounded-lg border border-border/60 bg-background/60 p-1.5"
								>
									<span class="font-mono text-[10px] font-bold text-muted-foreground">
										{ATTRIBUTE_ABBR[attrKey]}
									</span>
									<span class="font-mono text-xs font-bold text-foreground">
										{d.final}
										<span class="text-primary">({formatSignedModifier(d.modifier)})</span>
									</span>
								</div>
							{/each}
						</div>

						<Separator />

						<!-- Budgets Checklist -->
						<div class="flex flex-col gap-1.5 text-xs">
							<div class="flex items-center justify-between">
								<span class="text-muted-foreground">Trained Skills</span>
								<span class="font-mono font-semibold text-foreground">
									{sheet.skills.slots_used} / {sheet.skills.slots_total}
								</span>
							</div>
							<div class="flex items-center justify-between">
								<span class="text-muted-foreground">Character Technicks</span>
								<span class="font-mono font-semibold text-foreground">
									{sheet.technicks.character_selected.length} / {sheet.technicks
										.character_slots_total}
								</span>
							</div>
							{#if sheet.technicks.class_bonus_slots_total > 0}
								<div class="flex items-center justify-between">
									<span class="text-muted-foreground">Class Bonus Technicks</span>
									<span class="font-mono font-semibold text-foreground">
										{sheet.technicks.class_bonus_selected.length} / {sheet.technicks
											.class_bonus_slots_total}
									</span>
								</div>
							{/if}
							<div class="flex items-center justify-between">
								<span class="text-muted-foreground">Class Talents</span>
								<span class="font-mono font-semibold text-foreground">
									{sheet.talents.selected.length} / {sheet.talents.slots_total}
								</span>
							</div>
							<div class="flex items-center justify-between">
								<span class="text-muted-foreground">Gold Remaining</span>
								<span class="font-mono font-semibold text-foreground">
									{sheet.equipment.gold_remaining} gp
								</span>
							</div>
							<div class="flex items-center justify-between">
								<span class="text-muted-foreground">Speed / Hero Points</span>
								<span class="font-mono font-semibold text-foreground">
									{sheet.stats.speed} sq · {sheet.stats.hero_points_max} HP/day
								</span>
							</div>
						</div>
					</Card.Content>
				</Card.Root>
			</aside>
		</div>
	{/if}

	<CompendiumEntrySheet
		bind:open={compendiumSheetOpen}
		type={compendiumSheetType}
		entry={compendiumSheetEntry}
	/>
</main>
