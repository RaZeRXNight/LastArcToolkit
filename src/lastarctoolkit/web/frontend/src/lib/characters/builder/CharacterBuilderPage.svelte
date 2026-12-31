<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import { fetchCampaigns, type CampaignRecord } from '#lib/campaigns/types.js';
	import BuilderMobileControls from '#lib/characters/builder/BuilderMobileControls.svelte';
	import BuilderTabletHeader from '#lib/characters/builder/BuilderTabletHeader.svelte';
	import BuilderStepEquipmentBio from '#lib/characters/builder/BuilderStepEquipmentBio.svelte';
	import BuilderStepGenerateAssign from '#lib/characters/builder/BuilderStepGenerateAssign.svelte';
	import BuilderStepRaceClass from '#lib/characters/builder/BuilderStepRaceClass.svelte';
	import {
		applyAddMulticlass,
		applyAdjustClassLevel,
		applyRemoveClass,
		applySelectClassTalentTree,
		applySelectStartingClass,
		applySetMulticlassStartingTechnick,
		applyToggleClassTalent,
		applyTotalLevel,
		type ClassAllocationState
	} from '#lib/characters/builder/classAllocation.js';
	import BuilderStepRail, { BUILDER_STEPS } from '#lib/characters/builder/BuilderStepRail.svelte';
	import BuilderStepStatsSkills from '#lib/characters/builder/BuilderStepStatsSkills.svelte';
	import BuilderStepTechnicksTalents from '#lib/characters/builder/BuilderStepTechnicksTalents.svelte';
	import BuilderSummarySidebar from '#lib/characters/builder/BuilderSummarySidebar.svelte';
	import {
		POINT_BUY_COSTS,
		POINT_BUY_MAX_SCORE,
		POINT_BUY_MIN_SCORE,
		WEAPON_CATEGORIES,
		calculateCharacterSheet,
		calculateXpProgress,
		createDefaultBuildData,
		evaluatePrerequisites,
		extractBuildDataFromRecord,
		hydrateEquipmentFromCatalog,
		matchesClassEntry,
		parseBulkValue,
		parseClassRules,
		parseCostValue,
		parseRaceRules,
		rollAttributePairs,
		xpThresholdForLevel
	} from '#lib/characters/calculator.js';
	import CompendiumEntrySheet, {
		resolveAeonCompendiumEntry,
		resolveEquipageCompendiumEntry,
		resolveMagickCompendiumEntry,
		resolvePerformanceCompendiumEntry,
		resolveSkillCompendiumEntry,
		resolveTechnickCompendiumEntry
	} from '#lib/characters/CompendiumEntrySheet.svelte';
	import EquipSlotReplaceDialog from '#lib/characters/EquipSlotReplaceDialog.svelte';
	import LearnSpellDialog, {
		buildLearnSpellRequest,
		type LearnSpellRequest,
		type LearnSpellSourceItem
	} from '#lib/characters/LearnSpellDialog.svelte';
	import {
		applyEquipWithReplacement,
		detectEquipSlotConflict,
		isArmourCategory,
		isShieldCategory,
		type EquipSlotConflict
	} from '#lib/characters/equipSlots.js';
	import {
		fetchCharacterById,
		fetchCharacterOptionsSection,
		type AeonOption,
		type AttributeKey,
		type CharacterBuildData,
		type CharacterBuilderOptions,
		type CharacterEquipmentItem,
		type CharacterFullRecord,
		type ComputedSkillEntry,
		type EquipageOption,
		type MagickOption,
		type PerformanceOption,
		type TechnickOption
	} from '#lib/characters/types.js';
	import {
		formatSourceScopeLabel,
		getEnabledSourceNames,
		resolveSheetSourceIds
	} from '#lib/characters/sourceScope.js';
	import {
		fetchCompendiumBooks,
		type CompendiumBook,
		type CompendiumEntry,
		type ElementType
	} from '#lib/compendium/types.js';
	import {
		collapseAllSourcesSelection,
		loadSavedSourcesPreference,
		resolveEffectiveSourceIds,
		saveSourcesPreference,
		type SavedSourcesPreference
	} from '#lib/compendium/url-state.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import ConfirmActionDialog from '#lib/shared/ConfirmActionDialog.svelte';
	import {
		applyLearnRepertoireEntry,
		hasLearnedEntry,
		resolveScrollOrScoreTarget,
		type LearnableRepertoireKind
	} from '#lib/shared/scrollLinks.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import type { CharacterSyncStatus } from '#lib/storage/types.js';
	import VaultBackupSheet from '#lib/storage/VaultBackupSheet.svelte';
	import { cn } from '#lib/utils.js';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		CloudIcon,
		CloudOffIcon,
		CloudUploadIcon,
		RefreshIcon,
		Settings02Icon,
		SparklesIcon,
		Tick02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onDestroy } from 'svelte';
	import { toast } from 'svelte-sonner';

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
		equipage: [],
		aeons: []
	});
	let books = $state.raw<CompendiumBook[]>([]);
	let campaigns = $state.raw<CampaignRecord[]>([]);

	// Source books state (shared with Compendium Sources preference)
	const initialSavedSources = loadSavedSourcesPreference();
	let savedSourcesPreference = $state<SavedSourcesPreference>(initialSavedSources);
	let selectedSourceIds = $state<string[] | null>(
		initialSavedSources.remember ? initialSavedSources.sourceIds : null
	);

	// Local-first identity + optional cloud link
	let activeLocalId = $state<string | null>(null);
	let activeCloudId = $state<string | null>(null);
	let loadedRecord = $state.raw<CharacterFullRecord | null>(null);
	let selectedCampaignId = $state<string>('');
	let currentStep = $state<number>(1);
	let mainWorkspaceEl = $state<HTMLElement | null>(null);

	function selectStep(step: number) {
		currentStep = Math.min(10, Math.max(1, step));
		if (mainWorkspaceEl) {
			mainWorkspaceEl.scrollTop = 0;
		}
	}

	let build = $state<CharacterBuildData>(createDefaultBuildData());

	let loading = $state(true);
	let deferredLoading = $state(false);
	let catalogsOffline = $state(false);
	let saving = $state(false);
	let autosaveLabel = $state<string>('Not saved yet');

	// Step filter states
	let skillSearch = $state('');
	let skillOnlyClass = $state(true);
	let technickSearch = $state('');
	let technickOnlyMet = $state(false);
	let technickTab = $state<'character' | 'class_bonus'>('character');
	let equipSearch = $state('');
	let equipCategory = $state('all');
	let equipSectionTab = $state<'shop' | 'spells' | 'performances' | 'aeons'>('shop');
	let spellSearch = $state('');
	let perfSearch = $state('');
	let aeonSearch = $state('');
	let allowGmAeonPacts = $state(false);
	let customRollInputs = $state<[number, number, number]>([10, 8, 6]);

	// Drawers
	let compendiumSheetOpen = $state(false);
	let compendiumSheetType = $state<ElementType | null>(null);
	let compendiumSheetEntry = $state.raw<CompendiumEntry | null>(null);
	let vaultBackupOpen = $state(false);
	let equipReplaceDialogOpen = $state(false);
	let equipReplaceSession = $state(0);
	let pendingEquipConflict = $state.raw<EquipSlotConflict | null>(null);
	let learnDialogOpen = $state(false);
	let learnDialogSession = $state(0);
	let pendingLearnRequest = $state.raw<LearnSpellRequest | null>(null);

	function formatBookDisplayName(raw: string): string {
		return raw
			.replace(/\.pdf$/i, '')
			.replace(/[_]+/g, ' ')
			.replace(/\s+/g, ' ')
			.trim();
	}

	let bookNameById = $derived(
		Object.fromEntries(books.map((b) => [b.uuid, formatBookDisplayName(b.name)])) as Record<
			string,
			string
		>
	);

	let activeSourceIdsList = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));

	let selectedCampaignSourceIds = $derived.by(() => {
		if (!selectedCampaignId) return null;
		const camp = campaigns.find((c) => c.campaign_id === selectedCampaignId);
		if (!camp || camp.sources.length === 0) return null;
		return camp.sources.filter((s) => s.enabled).map((s) => s.book_id);
	});

	let effectiveSourceIds = $derived(
		resolveSheetSourceIds(selectedSourceIds, selectedCampaignSourceIds)
	);
	let enabledSourceNames = $derived(getEnabledSourceNames(effectiveSourceIds, books));
	let sourceScopeLabel = $derived(formatSourceScopeLabel(effectiveSourceIds, books));

	let activeEnvelope = $derived(
		activeLocalId
			? (characterVault.visibleEnvelopes.find((e) => e.localId === activeLocalId) ?? null)
			: null
	);

	let syncStatus = $derived<CharacterSyncStatus | 'unsaved'>(
		!authState.isAuthenticated
			? activeEnvelope
				? 'local_only'
				: 'unsaved'
			: (activeEnvelope?.syncStatus ?? 'unsaved')
	);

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

	let hydratedEquipment = $derived(hydrateEquipmentFromCatalog(build.equipment, options.equipage));

	let sheet = $derived(
		calculateCharacterSheet(
			{ ...build, equipment: hydratedEquipment },
			{
				race: selectedRace,
				cls: selectedClass,
				classesCatalog: options.classes,
				skillsCatalog: options.skills,
				technicksCatalog: options.technicks
			}
		)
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
		const bonusSet = new Set(sheet.technicks.bonus_pool.map((b) => b.toLowerCase()));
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
		const restrictCommon = !build.allow_uncommon_gear;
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

	let filteredAeons = $derived.by(() => {
		const q = aeonSearch.trim().toLowerCase();
		return (options.aeons ?? []).filter((a) => {
			if (!q) return true;
			return `${a.name} ${a.title ?? ''} ${a.affinity ?? ''} ${a.idol_name ?? ''} ${a.description ?? ''}`
				.toLowerCase()
				.includes(q);
		});
	});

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

	function inspectAeon(aeonOrName: AeonOption | string) {
		openCompendiumEntry('aeons', resolveAeonCompendiumEntry(aeonOrName, options));
	}

	function selectMethod(method: CharacterBuildData['attribute_method']) {
		build.attribute_method = method;
		if (method === 'standard_array') {
			build.base_attributes = { str: 16, vit: 14, agi: 12, int: 10, mnd: 10, chr: 8 };
		} else if (method === 'point_buy') {
			build.base_attributes = { str: 14, vit: 14, agi: 13, int: 12, mnd: 11, chr: 10 };
		} else if (method === 'rolling') {
			handleRoll2d6Pairs();
		} else if (method === 'manual') {
			build.base_attributes = { ...build.base_attributes };
		}
	}

	function setManualAttributeScore(attr: AttributeKey, rawValue: number) {
		if (Number.isNaN(rawValue)) return;
		const clamped = Math.min(30, Math.max(1, Math.trunc(rawValue)));
		build.base_attributes = { ...build.base_attributes, [attr]: clamped };
	}

	function adjustManualAttributeScore(attr: AttributeKey, delta: number) {
		const current = build.base_attributes[attr] ?? 10;
		setManualAttributeScore(attr, current + delta);
	}

	type PendingBuilderConfirm =
		| { kind: 'remove_equipment'; index: number; item: CharacterEquipmentItem }
		| { kind: 'remove_class'; index: number; className: string; level: number }
		| { kind: 'reset_manual_attributes' };

	let confirmDialogOpen = $state(false);
	let pendingConfirm = $state.raw<PendingBuilderConfirm | null>(null);

	let confirmDialogConfig = $derived.by(() => {
		if (!pendingConfirm) {
			return {
				title: '',
				description: '',
				details: [] as string[],
				confirmLabel: 'Confirm',
				iconKind: 'delete' as 'delete' | 'reset'
			};
		}
		if (pendingConfirm.kind === 'remove_equipment') {
			const { item } = pendingConfirm;
			const details = [`Category: ${item.category}`];
			if (item.cost_value > 0) {
				details.push(`Refunds ${item.cost_value * item.quantity} gp to your starting gold budget.`);
			}
			if (item.equipped) {
				details.push('Currently equipped — removing it will also clear its equipped slot.');
			}
			return {
				title: `Remove "${item.name}"?`,
				description: `Remove ${item.name} from your purchased equipment?`,
				details,
				confirmLabel: 'Remove Item',
				iconKind: 'delete' as const
			};
		}
		if (pendingConfirm.kind === 'remove_class') {
			const { className, level } = pendingConfirm;
			return {
				title: `Remove ${className} (Lv ${level})?`,
				description: `Remove ${className} from this character's class progression?`,
				details: [
					`Remaining class levels will be adjusted and any class-specific talents or bonus technicks tied to ${className} will be cleared.`
				],
				confirmLabel: 'Remove Class',
				iconKind: 'delete' as const
			};
		}
		return {
			title: 'Reset manual attributes to 10?',
			description:
				'This will reset all six custom base attribute scores (STR, VIT, AGI, INT, MND, CHR) back to 10.',
			details: [],
			confirmLabel: 'Reset to 10',
			iconKind: 'reset' as const
		};
	});

	function requestResetManualAttributes() {
		const isAlreadyDefault = Object.values(build.base_attributes).every((val) => val === 10);
		if (isAlreadyDefault) return;
		pendingConfirm = { kind: 'reset_manual_attributes' };
		confirmDialogOpen = true;
	}

	function resetManualAttributes() {
		build.base_attributes = { str: 10, vit: 10, agi: 10, int: 10, mnd: 10, chr: 10 };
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
		build.base_attributes = { ...build.base_attributes, [attrA]: valB, [attrB]: valA };
	}

	function adjustPointBuyScore(attr: AttributeKey, delta: number) {
		const current = build.base_attributes[attr];
		const next = Math.min(POINT_BUY_MAX_SCORE, Math.max(POINT_BUY_MIN_SCORE, current + delta));
		if (next === current) return;
		const costDiff = (POINT_BUY_COSTS[next] ?? 0) - (POINT_BUY_COSTS[current] ?? 0);
		if (delta > 0 && sheet.attribute_generation.point_buy.remaining < costDiff) return;
		build.base_attributes = { ...build.base_attributes, [attr]: next };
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
		build.level_attribute_increases = { ...build.level_attribute_increases, [key]: next };
	}

	function toggleTrainedSkill(skillName: string) {
		if (build.trained_skills.includes(skillName)) {
			build.trained_skills = build.trained_skills.filter((s) => s !== skillName);
			build.focused_skills = build.focused_skills.filter((s) => s !== skillName);
		} else {
			build.trained_skills = [...build.trained_skills, skillName];
		}
	}

	function toggleFocusedSkill(skillName: string) {
		if (!build.trained_skills.includes(skillName)) return;
		if (build.focused_skills.includes(skillName)) {
			build.focused_skills = build.focused_skills.filter((s) => s !== skillName);
		} else if (build.focused_skills.length < sheet.skills.focus_slots_total) {
			build.focused_skills = [...build.focused_skills, skillName];
		}
	}

	function addTechnick(name: string, pool: 'character' | 'class_bonus') {
		const clean = name.replace(/\*+$/, '').trim();
		const isMulti = MULTI_TAKE_TECHNICKS.has(clean.toLowerCase());
		if (!isMulti && sheet.technicks.all.some((t) => t.toLowerCase() === clean.toLowerCase())) {
			return;
		}
		if (pool === 'character') {
			build.character_technicks = [...build.character_technicks, clean];
		} else {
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

	function selectTalentTree(
		classKey: { classId?: number | null; className?: string | null },
		treeName: string | null
	) {
		const next = applySelectClassTalentTree(build, options.classes, classKey, treeName);
		if (!next) return;
		build.classes = next.classes;
		build.talents = next.talents;
		if (next.clearedTalents.length > 0) {
			toast.info(
				treeName
					? `Switched ${classKey.className ?? 'class'} talent tree to ${treeName} (cleared ${next.clearedTalents.join(', ')}).`
					: `Cleared ${classKey.className ?? 'class'} talent tree lock (${next.clearedTalents.join(', ')} removed).`
			);
		}
	}

	function toggleTalent(
		classKey: { classId?: number | null; className?: string | null },
		treeName: string,
		talentName: string
	) {
		const next = applyToggleClassTalent(build, options.classes, classKey, treeName, talentName);
		if (!next) {
			toast.warning(
				`Each class is restricted to 1 talent tree. Switch ${classKey.className ?? 'this class'} to ${treeName} first.`
			);
			return;
		}
		build.classes = next.classes;
		build.talents = next.talents;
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
		const catLow = item.category.trim().toLowerCase();
		const isEquippable =
			isArmourCategory(catLow) || isShieldCategory(catLow) || WEAPON_CATEGORIES.has(catLow);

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
			equipped: false,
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
			effect: item.effect,
			fields_of_study: item.fields_of_study,
			magicks: item.magicks,
			performances: item.performances
		};
		const candidateEquipment = [...hydratedEquipment, newItem];
		const shouldAutoEquip =
			isEquippable &&
			detectEquipSlotConflict(
				candidateEquipment,
				candidateEquipment.length - 1,
				sheet.stats.size,
				sheet.attributes.str
			) === null;
		build.equipment = [...build.equipment, { ...newItem, equipped: shouldAutoEquip }];
	}

	function updateEquipmentQuantity(index: number, delta: number) {
		const target = build.equipment[index];
		if (!target) return;
		const nextQty = target.quantity + delta;
		if (nextQty <= 0) {
			pendingConfirm = { kind: 'remove_equipment', index, item: target };
			confirmDialogOpen = true;
		} else {
			const updated = [...build.equipment];
			updated[index] = { ...target, quantity: nextQty };
			build.equipment = updated;
		}
	}

	function confirmRemoveEquipment(index: number) {
		const target = build.equipment[index];
		if (!target) return;
		build.equipment = build.equipment.filter((_, idx) => idx !== index);
		toast.success(`Removed ${target.name} from equipment.`);
	}

	function toggleEquipmentEquipped(index: number) {
		const target = build.equipment[index];
		if (!target) return;
		if (!target.equipped) {
			const conflict = detectEquipSlotConflict(
				hydratedEquipment,
				index,
				sheet.stats.size,
				sheet.attributes.str
			);
			if (conflict) {
				pendingEquipConflict = conflict;
				equipReplaceSession += 1;
				equipReplaceDialogOpen = true;
				return;
			}
		}
		const updated = [...build.equipment];
		updated[index] = { ...target, equipped: !target.equipped };
		build.equipment = updated;
	}

	function handleConfirmEquipReplace(replaceIndices: number[]) {
		if (!pendingEquipConflict) return;
		const conflict = pendingEquipConflict;
		const replacedNames = replaceIndices
			.map((idx) => build.equipment[idx]?.name)
			.filter((name): name is string => Boolean(name));
		build.equipment = applyEquipWithReplacement(
			build.equipment,
			conflict.targetIndex,
			replaceIndices
		);
		equipReplaceDialogOpen = false;
		pendingEquipConflict = null;
		toast.success(
			replacedNames.length > 0
				? `Equipped ${conflict.targetItem.name} (unequipped ${replacedNames.join(' & ')}).`
				: `Equipped ${conflict.targetItem.name}.`
		);
	}

	function openLearnDialog(
		kind: LearnableRepertoireKind,
		targetName: string,
		fallbackSchool?: string,
		sourceItem: LearnSpellSourceItem | null = null
	) {
		const knownList = kind === 'magick' ? build.spells : build.performances;
		if (hasLearnedEntry(knownList, targetName)) {
			toast.info(
				`${targetName} is already in your ${kind === 'magick' ? 'Magick Spellbook' : 'Bardic Performances'}.`
			);
			return;
		}
		pendingLearnRequest = buildLearnSpellRequest({
			kind,
			name: targetName,
			fallbackSchool,
			sheet,
			magickCatalog: options.magick,
			performancesCatalog: options.performances,
			sourceItem
		});
		learnDialogSession += 1;
		learnDialogOpen = true;
	}

	function findOwnedEquipmentIndex(item: { id?: number; name: string; category: string }): number {
		const lowName = item.name.trim().toLowerCase();
		const lowCat = (item.category ?? '').trim().toLowerCase();
		if (item.id != null) {
			const byId = build.equipment.findIndex((e) => e.id === item.id);
			if (byId >= 0) return byId;
		}
		return build.equipment.findIndex(
			(e) =>
				e.name.trim().toLowerCase() === lowName &&
				(e.category ?? '').trim().toLowerCase() === lowCat
		);
	}

	function requestUseScrollOrScore(
		item: CharacterEquipmentItem | EquipageOption,
		inventoryIndex: number | null
	) {
		const target = resolveScrollOrScoreTarget(item);
		if (!target) return;
		const resolvedIdx = inventoryIndex !== null ? inventoryIndex : findOwnedEquipmentIndex(item);
		const consumeIdx = resolvedIdx >= 0 ? resolvedIdx : null;
		const remainingAfterUse =
			consumeIdx !== null ? Math.max(0, build.equipment[consumeIdx].quantity - 1) : undefined;
		openLearnDialog(target.kind, target.name, target.school, {
			name: item.name,
			category: item.category,
			consumeEquipmentIndex: consumeIdx,
			remainingAfterUse
		});
	}

	function handleConfirmLearn(overrideName: string | null) {
		const req = pendingLearnRequest;
		if (!req) return;
		const result = applyLearnRepertoireEntry({
			entries: req.kind === 'magick' ? build.spells : build.performances,
			newName: req.name,
			overrideName,
			equipment: build.equipment,
			consumeEquipmentIndex: req.sourceItem?.consumeEquipmentIndex ?? null
		});
		if (req.kind === 'magick') {
			build.spells = result.entries;
		} else {
			build.performances = result.entries;
		}
		if (result.consumedItemName !== null) {
			build.equipment = result.equipment;
		}
		learnDialogOpen = false;
		pendingLearnRequest = null;

		const actionMsg = result.replacedName
			? `Learned ${req.name} (overrode ${result.replacedName}).`
			: `Learned ${req.name}.`;
		const consumeMsg =
			result.consumedItemName !== null
				? result.remainingAfterUse && result.remainingAfterUse > 0
					? ` Used 1 × ${result.consumedItemName} (${result.remainingAfterUse} left).`
					: ` Consumed ${result.consumedItemName}.`
				: '';
		toast.success(`${actionMsg}${consumeMsg}`);
	}

	function toggleSpell(spellName: string) {
		if (hasLearnedEntry(build.spells, spellName)) {
			const low = spellName.trim().toLowerCase();
			build.spells = build.spells.filter((s) => s.trim().toLowerCase() !== low);
			return;
		}
		openLearnDialog('magick', spellName);
	}

	function togglePerformance(perfName: string) {
		if (hasLearnedEntry(build.performances, perfName)) {
			const low = perfName.trim().toLowerCase();
			build.performances = build.performances.filter((p) => p.trim().toLowerCase() !== low);
			return;
		}
		openLearnDialog('performances', perfName);
	}

	function toggleAeon(aeonName: string) {
		const current = build.aeons ?? [];
		const low = aeonName.trim().toLowerCase();
		if (current.some((a) => a.trim().toLowerCase() === low)) {
			build.aeons = current.filter((a) => a.trim().toLowerCase() !== low);
		} else {
			build.aeons = [...current, aeonName.trim()];
		}
	}

	function toggleBonusLanguage(lang: string) {
		if (raceRules.known_languages.includes(lang)) return;
		build.bonus_languages = build.bonus_languages.includes(lang)
			? build.bonus_languages.filter((l) => l !== lang)
			: [...build.bonus_languages, lang];
	}

	function applyClassAllocation(next: ClassAllocationState, prune = false) {
		build.classes = next.classes;
		build.class_id = next.class_id;
		build.class_name = next.class_name;
		build.level = next.level;
		if (prune) {
			pruneInvalidClassSelections(next.classes);
		}
	}

	function setTotalLevel(rawLevel: number) {
		const next = applyTotalLevel(build, rawLevel);
		if (next) applyClassAllocation(next);
	}

	function pruneInvalidClassSelections(nextClasses: CharacterBuildData['classes']) {
		const activeOpts = nextClasses
			.map((c) => options.classes.find((o) => matchesClassEntry(c, o)) ?? null)
			.filter((o): o is NonNullable<typeof o> => o !== null);
		const validTalents = new Set(
			activeOpts.flatMap((o) =>
				(o.talent_trees ?? []).flatMap((tree) => tree.talents.map((t) => t.name.toLowerCase()))
			)
		);
		build.talents = build.talents.filter((t) => validTalents.has(t.toLowerCase()));
		build.classes = nextClasses.map((entry) => {
			if (!entry.talent_tree) return entry;
			const matched = options.classes.find((o) => matchesClassEntry(entry, o)) ?? null;
			const validTrees = new Set(
				(matched?.talent_trees ?? []).map((tr) => tr.name.trim().toLowerCase())
			);
			if (validTrees.size > 0 && !validTrees.has(entry.talent_tree.trim().toLowerCase())) {
				return { ...entry, talent_tree: null };
			}
			return entry;
		});

		const bonusList = activeOpts.flatMap((opt, i) => {
			const rules = parseClassRules(opt);
			const items = rules.bonus_technicks.map((b) => b.toLowerCase());
			if (i > 0) items.push(...rules.starting_technicks.map((st) => st.toLowerCase()));
			return items;
		});
		const bonusSet = new Set(bonusList);
		const hasWeaponProf = bonusList.some((b) => b.startsWith('weapon proficiency'));
		build.class_bonus_technicks = build.class_bonus_technicks.filter((t) => {
			const base = t.replace(/\*+$/, '').trim().toLowerCase();
			return bonusSet.has(base) || (hasWeaponProf && base === 'weapon proficiency');
		});
	}

	function selectStartingClass(cls: (typeof options.classes)[number]) {
		const next = applySelectStartingClass(build, cls);
		applyClassAllocation(next, true);
	}

	function addMulticlass(cls: (typeof options.classes)[number]) {
		const next = applyAddMulticlass(build, cls);
		if (next) applyClassAllocation(next);
	}

	function adjustClassLevel(index: number, delta: number) {
		const entry = sheet.classes[index];
		const maxClassLevel = entry?.max_level ?? 20;
		const next = applyAdjustClassLevel(build, index, delta, maxClassLevel);
		if (next) applyClassAllocation(next);
	}

	function requestRemoveClass(index: number) {
		if (build.classes.length <= 1) return;
		const entry = build.classes[index];
		if (!entry) return;
		pendingConfirm = {
			kind: 'remove_class',
			index,
			className: entry.class_name?.trim() || 'Class',
			level: entry.level
		};
		confirmDialogOpen = true;
	}

	function removeClass(index: number) {
		const next = applyRemoveClass(build, index);
		if (next) applyClassAllocation(next, true);
	}

	function handleConfirmBuilderAction() {
		const action = pendingConfirm;
		confirmDialogOpen = false;
		pendingConfirm = null;
		if (!action) return;
		if (action.kind === 'remove_equipment') {
			confirmRemoveEquipment(action.index);
		} else if (action.kind === 'remove_class') {
			removeClass(action.index);
		} else if (action.kind === 'reset_manual_attributes') {
			resetManualAttributes();
		}
	}

	function setMulticlassStartingTechnick(index: number, technickName: string) {
		const nextClasses = applySetMulticlassStartingTechnick(build, index, technickName);
		if (nextClasses) {
			build.classes = nextClasses;
		}
	}

	function setBuilderXp(rawValue: number) {
		if (Number.isNaN(rawValue)) return;
		build.play_state = {
			...(build.play_state ?? {}),
			xp_current: Math.max(0, Math.trunc(rawValue))
		};
	}

	function syncXpToLevel() {
		setBuilderXp(xpThresholdForLevel(build.level));
	}

	function applyLevelUp() {
		if (!sheet.progression.can_level_up) return;
		const targetLevel = sheet.progression.eligible_level;
		setTotalLevel(targetLevel);
		selectStep(3);
		toast.success(
			`Advanced to Level ${targetLevel}! Adjust class levels or multiclass below, then review HP/MP, attributes, technicks, and talents.`
		);
	}

	// ---- Options & Sources Loading ----
	let optionsLoadVersion = 0;

	async function loadDeferredOptions(
		campId: string | null,
		srcIds: readonly string[] | null,
		version: number
	) {
		deferredLoading = true;
		try {
			const deferred = await fetchCharacterOptionsSection({
				campaign_id: campId || undefined,
				source_ids: srcIds,
				sections: 'deferred'
			});
			if (version !== optionsLoadVersion) return;
			options = {
				...options,
				technicks: deferred.technicks ?? [],
				magick: deferred.magick ?? [],
				performances: deferred.performances ?? [],
				equipage: deferred.equipage ?? [],
				aeons: deferred.aeons ?? []
			};
		} catch (err) {
			if (version !== optionsLoadVersion) return;
			if (isOfflineError(err) || serverStatus.offline) {
				catalogsOffline = true;
			} else {
				toast.error(
					err instanceof Error ? err.message : 'Failed to load extended builder catalogs.'
				);
			}
		} finally {
			if (version === optionsLoadVersion) {
				deferredLoading = false;
			}
		}
	}

	async function reloadOptions(campId: string | null, srcIds: string[] | null) {
		const version = ++optionsLoadVersion;
		try {
			const core = await fetchCharacterOptionsSection({
				campaign_id: campId || undefined,
				source_ids: srcIds,
				sections: 'core',
				bypassCache: catalogsOffline
			});
			if (version !== optionsLoadVersion) return;
			catalogsOffline = false;
			options = {
				...options,
				races: core.races ?? [],
				classes: core.classes ?? [],
				skills: core.skills ?? []
			};
			void loadDeferredOptions(campId, srcIds, version);
		} catch (err) {
			if (version !== optionsLoadVersion) return;
			if (isOfflineError(err) || serverStatus.offline) {
				catalogsOffline = true;
			} else {
				toast.error(err instanceof Error ? err.message : 'Failed to load builder catalogs.');
			}
		}
	}

	function handleSourcesChange(nextSourceIds: string[] | null) {
		const collapsed =
			nextSourceIds === null ? null : collapseAllSourcesSelection(nextSourceIds, books);
		selectedSourceIds = collapsed;
		build.enabled_source_ids = collapsed;
		if (savedSourcesPreference.remember) {
			savedSourcesPreference = { remember: true, sourceIds: collapsed };
			saveSourcesPreference(savedSourcesPreference);
		}
		void reloadOptions(selectedCampaignId || null, collapsed);
	}

	function handleToggleRememberSources(remember: boolean) {
		savedSourcesPreference = remember
			? { remember: true, sourceIds: selectedSourceIds }
			: { remember: false, sourceIds: null };
		saveSourcesPreference(savedSourcesPreference);
	}

	function handleSelectCampaign(campId: string) {
		selectedCampaignId = campId;
		void reloadOptions(campId || null, selectedSourceIds);
	}

	// ---- Local-First Autosave + Optional Cloud Backup ----
	let autosaveTimer: ReturnType<typeof setTimeout> | null = null;
	let lastSavedSignature = '';
	let autosaveReady = false;
	let autosaveEffectPrimed = false;

	function computeAutosaveSignature(): string {
		return JSON.stringify({
			build: $state.snapshot(build),
			level: sheet.level,
			hp: sheet.stats.max_hp,
			mp: sheet.stats.max_mp,
			init: sheet.stats.init_die
		});
	}

	function syncUrlLocalId(localId: string) {
		if (typeof window === 'undefined') return;
		const url = new URL(window.location.href);
		if (url.searchParams.get('local_id') !== localId) {
			url.searchParams.set('local_id', localId);
			window.history.replaceState(
				window.history.state,
				'',
				`${url.pathname}?${url.searchParams.toString()}`
			);
		}
	}

	let localPersistInFlight: Promise<string | null> | null = null;
	let localPersistQueued = false;

	async function persistLocalNow(silent = true): Promise<string | null> {
		if (localPersistInFlight) {
			localPersistQueued = true;
			return localPersistInFlight;
		}

		const run = (async (): Promise<string | null> => {
			try {
				do {
					localPersistQueued = false;
					const sig = computeAutosaveSignature();
					const env = await characterVault.saveBuildLocally({
						localId: activeLocalId,
						cloudId: activeCloudId,
						build,
						sheet,
						existingRecord: loadedRecord
					});
					activeLocalId = env.localId;
					activeCloudId = env.cloudId;
					loadedRecord = env.record;
					lastSavedSignature = sig;
					syncUrlLocalId(env.localId);
					autosaveLabel = 'Saved locally · Just now';
				} while (localPersistQueued);
				return activeLocalId;
			} catch (err) {
				if (!silent) {
					toast.error(err instanceof Error ? err.message : 'Failed to save character locally.');
				}
				return null;
			} finally {
				localPersistInFlight = null;
			}
		})();

		localPersistInFlight = run;
		return run;
	}

	function flushPendingAutosave(): void {
		if (autosaveTimer) {
			clearTimeout(autosaveTimer);
			autosaveTimer = null;
		}
		if (!autosaveReady || loading) return;
		const sig = computeAutosaveSignature();
		if (sig === lastSavedSignature) return;
		lastSavedSignature = sig;
		void persistLocalNow(true);
	}

	$effect(() => {
		if (!autosaveReady || loading) return;
		// Track deep build mutations and derived combat totals without running JSON.stringify per keystroke
		void $state.snapshot(build);
		void sheet.level;
		void sheet.stats.max_hp;
		void sheet.stats.max_mp;
		void sheet.stats.init_die;

		if (!autosaveEffectPrimed) {
			autosaveEffectPrimed = true;
			return;
		}

		if (autosaveTimer) clearTimeout(autosaveTimer);
		autosaveLabel = 'Saving locally...';
		autosaveTimer = setTimeout(() => {
			autosaveTimer = null;
			const sig = computeAutosaveSignature();
			if (sig === lastSavedSignature) {
				autosaveLabel =
					authState.isAuthenticated && activeEnvelope?.syncStatus === 'synced'
						? 'Cloud backed up'
						: 'Saved locally';
				return;
			}
			lastSavedSignature = sig;
			void persistLocalNow(true);
		}, 450);
	});

	$effect(() => {
		if (typeof window === 'undefined') return;
		const handlePageHide = () => flushPendingAutosave();
		const handleVisibilityChange = () => {
			if (document.visibilityState === 'hidden') {
				flushPendingAutosave();
			}
		};
		window.addEventListener('pagehide', handlePageHide);
		document.addEventListener('visibilitychange', handleVisibilityChange);
		return () => {
			window.removeEventListener('pagehide', handlePageHide);
			document.removeEventListener('visibilitychange', handleVisibilityChange);
		};
	});

	onDestroy(() => {
		flushPendingAutosave();
	});

	async function handleBackupToCloud() {
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return;
		}
		if (!build.name.trim()) {
			selectStep(10);
			toast.error('Please enter a character name before backing up to your cloud account.');
			return;
		}
		saving = true;
		try {
			const savedLocalId = await persistLocalNow(false);
			if (!savedLocalId) return;
			const backedUp = await characterVault.backupCharacterToCloud(savedLocalId, {
				campaignId: selectedCampaignId || null
			});
			activeCloudId = backedUp.cloudId;
			loadedRecord = backedUp.record;
			autosaveLabel = 'Cloud backed up · Just now';
			toast.success(`Backed up "${backedUp.record.name}" to your cloud account.`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to back up character to cloud.');
		} finally {
			saving = false;
		}
	}

	async function handleFinishAndOpenSheet() {
		if (!build.name.trim()) {
			selectStep(10);
			toast.error('Please enter a name for your character in Step 10 (or in the header).');
			return;
		}

		saving = true;
		try {
			const savedLocalId = await persistLocalNow(false);
			if (!savedLocalId) return;

			if (
				authState.isAuthenticated &&
				!serverStatus.offline &&
				(characterVault.meta.autoCloudBackup || Boolean(selectedCampaignId))
			) {
				try {
					const synced = await characterVault.backupCharacterToCloud(savedLocalId, {
						campaignId: selectedCampaignId || null
					});
					activeCloudId = synced.cloudId;
					loadedRecord = synced.record;
					void goto(
						resolve(
							synced.cloudId
								? `/characters/sheet?id=${encodeURIComponent(synced.cloudId)}&local_id=${encodeURIComponent(savedLocalId)}`
								: `/characters/sheet?local_id=${encodeURIComponent(savedLocalId)}`
						)
					);
					return;
				} catch {
					// Stay offline-resilient: still open the locally saved sheet even if cloud backup fails
				}
			}

			void goto(resolve(`/characters/sheet?local_id=${encodeURIComponent(savedLocalId)}`));
		} finally {
			saving = false;
		}
	}

	// ---- Initialization ----
	async function loadBuilderData(params: {
		localId: string | null;
		cloudId: string | null;
		campId: string | null;
		preserveInProgress: boolean;
		autoLevelUp: boolean;
	}) {
		const version = ++optionsLoadVersion;
		loading = true;
		autosaveReady = false;
		autosaveEffectPrimed = false;

		try {
			await characterVault.init();

			// 1. Resolve existing character record first (local vault preferred, fallback to cloud API)
			let resolvedLocalEnv =
				(params.localId ? characterVault.getByLocalId(params.localId) : null) ??
				(params.cloudId ? characterVault.getByAnyId(params.cloudId) : null);
			if (resolvedLocalEnv && !characterVault.isVisibleEnvelope(resolvedLocalEnv)) {
				resolvedLocalEnv = null;
			}

			if (
				resolvedLocalEnv &&
				resolvedLocalEnv.cloudId &&
				resolvedLocalEnv.syncStatus === 'synced' &&
				authState.isAuthenticated &&
				!serverStatus.offline
			) {
				try {
					const remote = await fetchCharacterById(resolvedLocalEnv.cloudId);
					if (version !== optionsLoadVersion) return;
					const remoteUpdatedAt = remote.updated_at ?? null;
					const cachedUpdatedAt = resolvedLocalEnv.cloudUpdatedAt ?? null;
					const remoteTime = Date.parse(remoteUpdatedAt ?? '') || 0;
					const cachedTime = Date.parse(cachedUpdatedAt ?? '') || 0;
					if (remoteUpdatedAt !== cachedUpdatedAt && remoteTime >= cachedTime) {
						resolvedLocalEnv = await characterVault.cacheCloudCharacterLocally(remote);
						if (version !== optionsLoadVersion) return;
					}
				} catch {
					// Stay offline-resilient: keep the locally cached copy if cloud fetch fails
				}
			}

			let existingRecord: CharacterFullRecord | null = resolvedLocalEnv?.record ?? null;

			if (!existingRecord && params.cloudId && authState.isAuthenticated) {
				const remote = await fetchCharacterById(params.cloudId);
				if (remote.can_edit === false && remote.user_id !== authState.user?.id) {
					void goto(resolve(`/characters/sheet?id=${encodeURIComponent(remote.id)}`));
					return;
				}
				resolvedLocalEnv = await characterVault.cacheCloudCharacterLocally(remote);
				existingRecord = resolvedLocalEnv.record;
			}

			// 2. Determine source books filter before querying catalogs
			const loadedBooks = await fetchCompendiumBooks().catch(() => [] as CompendiumBook[]);
			if (version !== optionsLoadVersion) return;
			books = loadedBooks;

			const recordData = (existingRecord?.data ?? {}) as Record<string, unknown>;
			let initialSources: string[] | null = existingRecord
				? null
				: savedSourcesPreference.remember
					? savedSourcesPreference.sourceIds
					: null;
			if (Array.isArray(recordData.enabled_source_ids)) {
				initialSources = (recordData.enabled_source_ids as unknown[]).filter(
					(s): s is string => typeof s === 'string'
				);
			} else if (recordData.enabled_source_ids === null) {
				initialSources = null;
			}
			selectedSourceIds = initialSources;

			// 3. Fetch core catalogs + campaigns in parallel; degrade gracefully if server is offline
			let coreFailedOffline = false;
			const corePromise = fetchCharacterOptionsSection({
				campaign_id: params.campId || undefined,
				source_ids: initialSources,
				sections: 'core'
			}).catch((err) => {
				if (isOfflineError(err) || serverStatus.offline) {
					coreFailedOffline = true;
					return { races: [], classes: [], skills: [] };
				}
				throw err;
			});
			const campaignsPromise = authState.isAuthenticated
				? fetchCampaigns(true).catch(() => [] as CampaignRecord[])
				: Promise.resolve([] as CampaignRecord[]);

			const [core, loadedCampaigns] = await Promise.all([corePromise, campaignsPromise]);
			if (version !== optionsLoadVersion) return;

			catalogsOffline = coreFailedOffline;
			const deferredPromise = coreFailedOffline
				? Promise.resolve()
				: loadDeferredOptions(params.campId, initialSources, version);

			const races = core.races ?? [];
			const classes = core.classes ?? [];
			const skills = core.skills ?? [];
			options = { ...options, races, classes, skills };
			campaigns = loadedCampaigns;

			if (existingRecord && resolvedLocalEnv) {
				activeLocalId = resolvedLocalEnv.localId;
				activeCloudId = resolvedLocalEnv.cloudId;
				loadedRecord = existingRecord;
				const extracted = extractBuildDataFromRecord(existingRecord, { races, classes });
				extracted.enabled_source_ids = initialSources;
				if (params.autoLevelUp) {
					const prog = calculateXpProgress(extracted.level, extracted.play_state?.xp_current);
					if (prog.can_level_up) {
						const delta = prog.eligible_level - extracted.level;
						extracted.level = prog.eligible_level;
						if (extracted.classes.length > 0 && delta > 0) {
							extracted.classes = extracted.classes.map((c, idx) =>
								idx === extracted.classes.length - 1 ? { ...c, level: c.level + delta } : c
							);
						}
						toast.success(
							`Advanced to Level ${prog.eligible_level}! Adjust class levels or multiclass in Step 3, then review your updated stats.`
						);
					}
				}
				build = extracted;
				autosaveLabel =
					authState.isAuthenticated && resolvedLocalEnv.syncStatus === 'synced'
						? 'Cloud backed up'
						: 'Saved locally';
				if (!params.campId && existingRecord.campaigns && existingRecord.campaigns.length > 0) {
					selectedCampaignId = existingRecord.campaigns[0].campaign_id;
				}
			} else if (!params.preserveInProgress) {
				activeLocalId = null;
				activeCloudId = null;
				loadedRecord = null;
				const fresh = createDefaultBuildData({ races, classes });
				fresh.enabled_source_ids = initialSources;
				build = fresh;
				autosaveLabel = 'Local draft';
			}

			void deferredPromise;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to load character builder options.');
		} finally {
			if (version === optionsLoadVersion) {
				loading = false;
				lastSavedSignature = computeAutosaveSignature();
				autosaveReady = true;
			}
		}
	}

	let initializedForUrl = $state(false);
	let lastLoadedUserId: string | null = null;

	$effect(() => {
		if (!authState.ready) return;
		const currentUserId = authState.user?.id ?? null;
		if (initializedForUrl && currentUserId === lastLoadedUserId) return;
		const preserveInProgress = initializedForUrl;
		initializedForUrl = true;
		lastLoadedUserId = currentUserId;

		const params = new URLSearchParams(window.location.search);
		const localId = params.get('local_id');
		const cloudId = params.get('id');
		const campId = params.get('campaign_id');
		const autoLevelUp = params.get('level_up') === '1';

		if (!preserveInProgress) {
			const rawStep = params.get('step');
			const stepParam = Number.parseInt(rawStep ?? '1', 10);
			if (rawStep && stepParam >= 1 && stepParam <= 10) {
				currentStep = stepParam;
			} else if (autoLevelUp) {
				currentStep = 3;
			}
			if (campId) {
				selectedCampaignId = campId;
			}
		}

		void loadBuilderData({
			localId,
			cloudId,
			campId: selectedCampaignId || campId,
			preserveInProgress: preserveInProgress && !localId && !cloudId,
			autoLevelUp
		});
	});
</script>

<svelte:head>
	<title>
		{build.name.trim() ? `${build.name.trim()} — Character Builder` : 'Character Builder'} — Last Arc
		Toolkit
	</title>
</svelte:head>

<main class="page-container page-container--wide builder-main">
	<!-- Mobile Sticky Top Bar & Pinned Bottom Summary/Action Bar (< 768px) -->
	<BuilderMobileControls
		{currentStep}
		{build}
		{sheet}
		{selectedRace}
		{selectedClass}
		activeSourcesCount={activeSourceIdsList.length}
		totalSourcesCount={books.length}
		{syncStatus}
		{saving}
		onSelectStep={selectStep}
		onOpenSourcesBackup={() => {
			vaultBackupOpen = true;
		}}
		onFinishAndOpenSheet={() => void handleFinishAndOpenSheet()}
	/>

	<!-- Tablet Command Bar & Slide-Over Summary Sheet (768px–1023px) -->
	<BuilderTabletHeader
		{build}
		{sheet}
		{selectedRace}
		{selectedClass}
		activeSourcesCount={activeSourceIdsList.length}
		totalSourcesCount={books.length}
		{syncStatus}
		{saving}
		{loading}
		onApplyLevelUp={applyLevelUp}
		onOpenSourcesBackup={() => {
			vaultBackupOpen = true;
		}}
		onFinishAndOpenSheet={() => void handleFinishAndOpenSheet()}
	/>

	{#if catalogsOffline}
		<Alert.Root class="shrink-0">
			<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} />
			<Alert.Title>Offline Local Mode — Rulebook catalogs unavailable</Alert.Title>
			<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
				<span>
					Your locally stored character data is loaded from the browser vault and saves locally.
					Rulebook race, class, spell, and equipage lists will load once the server is back online.
				</span>
				<Button
					variant="outline"
					size="xs"
					onclick={() => void reloadOptions(selectedCampaignId || null, selectedSourceIds)}
				>
					<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Retry Catalogs</span>
				</Button>
			</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Desktop Builder Command Bar (>= 1024px) -->
	<div class="builder-desktop-header">
		<div class="flex min-w-0 items-center gap-2.5">
			<Button variant="ghost" size="sm" href={resolve('/characters')} class="gap-1.5 px-2.5">
				<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Vault</span>
			</Button>

			<Input
				type="text"
				placeholder="Character Name..."
				class="h-9 w-52 bg-background font-serif text-base font-bold"
				bind:value={build.name}
				aria-label="Character Name"
			/>

			<Badge variant="default" class="shrink-0 font-mono">Lv {sheet.level}</Badge>

			{#if sheet.progression.can_level_up}
				<button type="button" onclick={applyLevelUp} class="level-up-pill px-2.5 py-1">
					<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
					<span>Level Up → Lv {sheet.progression.eligible_level}</span>
				</button>
			{/if}
		</div>

		<div class="flex shrink-0 items-center gap-2">
			<button
				type="button"
				onclick={() => {
					vaultBackupOpen = true;
				}}
				class="inline-flex items-center gap-1.5 rounded-full border border-border/70 bg-background/70 px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
				title="Open Character Settings (source books, export, and cloud backup)"
			>
				<span
					class={cn(
						'size-2 rounded-full',
						syncStatus === 'cloud_conflict'
							? 'bg-destructive'
							: syncStatus === 'local_modified'
								? 'bg-amber-400'
								: 'bg-teal-400'
					)}
				></span>
				<span class="truncate">{autosaveLabel}</span>
			</button>

			<Button
				type="button"
				variant="outline"
				size="sm"
				onclick={() => {
					vaultBackupOpen = true;
				}}
			>
				<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Character Settings</span>
			</Button>

			{#if authState.isAuthenticated}
				<Button
					type="button"
					variant="outline"
					size="sm"
					disabled={saving || loading}
					onclick={() => void handleBackupToCloud()}
				>
					<HugeiconsIcon icon={CloudUploadIcon} strokeWidth={2} data-icon="inline-start" />
					<span>{activeCloudId ? 'Sync Cloud' : 'Cloud Backup'}</span>
				</Button>
			{/if}

			<Button
				type="button"
				variant="default"
				size="sm"
				disabled={saving || loading}
				onclick={() => void handleFinishAndOpenSheet()}
			>
				{#if saving}
					<Spinner data-icon="inline-start" />
				{:else}
					<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
				{/if}
				<span>Open Sheet</span>
			</Button>
		</div>
	</div>

	<!-- Mobile Inline Hero Name Input (< 768px) -->
	<div class="builder-mobile-name-row">
		<Input
			type="text"
			placeholder="Hero Name..."
			class="h-11 flex-1 bg-card font-serif text-base font-bold"
			bind:value={build.name}
			aria-label="Character Name"
		/>
		{#if authState.isAuthenticated}
			<Button
				type="button"
				variant="outline"
				size="icon"
				class="size-11 shrink-0"
				disabled={saving || loading}
				onclick={() => void handleBackupToCloud()}
				aria-label="Back up hero to cloud"
				title="Back up hero to cloud"
			>
				<HugeiconsIcon icon={CloudIcon} strokeWidth={2} class="size-4" />
			</Button>
		{/if}
	</div>

	{#if loading}
		<Card.Root class="flex flex-1 items-center justify-center rounded-2xl py-20">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else}
		<!-- 1-Col Mobile / 2-Col Tablet / 3-Col Desktop Workbench -->
		<div class="builder-workbench">
			<!-- LEFT COLUMN (Tablet & Desktop): 10-Step Creation Rail -->
			<BuilderStepRail
				{currentStep}
				{build}
				{sheet}
				{selectedRace}
				{selectedClass}
				canGoPrevious={currentStep > 1}
				nextStepLabel={currentStep < 10 ? BUILDER_STEPS[currentStep].label : null}
				{saving}
				onSelectStep={selectStep}
				onPrevious={() => selectStep(currentStep - 1)}
				onNextOrFinish={() => {
					if (currentStep < 10) selectStep(currentStep + 1);
					else void handleFinishAndOpenSheet();
				}}
			/>

			<!-- CENTER COLUMN: Active Step Workspace -->
			<section bind:this={mainWorkspaceEl} aria-label="Active Builder Step" class="builder-stage">
				{#if currentStep === 1 || currentStep === 4}
					<BuilderStepGenerateAssign
						step={currentStep}
						{build}
						{sheet}
						{selectedRace}
						{selectedClass}
						{campaigns}
						{selectedCampaignId}
						{customRollInputs}
						onSelectCampaign={handleSelectCampaign}
						onJumpToStep={selectStep}
						onSetTotalLevel={setTotalLevel}
						onSetBuilderXp={setBuilderXp}
						onSyncXpToLevel={syncXpToLevel}
						onApplyLevelUp={applyLevelUp}
						onSelectMethod={selectMethod}
						onRoll2d6Pairs={handleRoll2d6Pairs}
						onSetManualAttributeScore={setManualAttributeScore}
						onAdjustManualAttributeScore={adjustManualAttributeScore}
						onResetManualAttributes={requestResetManualAttributes}
						onSwapAttributeScores={swapAttributeScores}
						onAdjustPointBuyScore={adjustPointBuyScore}
						onToggleMilestoneAttribute={toggleMilestoneAttribute}
					/>
				{:else if currentStep === 2 || currentStep === 3}
					<BuilderStepRaceClass
						step={currentStep}
						{build}
						{sheet}
						races={options.races}
						classes={options.classes}
						technicksCatalog={options.technicks}
						{selectedRace}
						{selectedClass}
						{raceRules}
						{bookNameById}
						onOpenCompendiumEntry={openCompendiumEntry}
						onInspectTechnick={inspectTechnick}
						onSelectStartingClass={selectStartingClass}
						onAddMulticlass={addMulticlass}
						onAdjustClassLevel={adjustClassLevel}
						onRemoveClass={requestRemoveClass}
						onSetMulticlassStartingTechnick={setMulticlassStartingTechnick}
					/>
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
				{:else if currentStep === 7 || currentStep === 8}
					<BuilderStepTechnicksTalents
						step={currentStep}
						{sheet}
						{selectedClass}
						classesCatalog={options.classes}
						{classRules}
						multiTakeTechnicks={MULTI_TAKE_TECHNICKS}
						{deferredLoading}
						totalTechnicksCount={options.technicks.length}
						{filteredCharacterTechnicks}
						{filteredClassBonusTechnicks}
						{bookNameById}
						bind:technickTab
						bind:technickSearch
						bind:technickOnlyMet
						onInspectTechnick={inspectTechnick}
						onAddTechnick={addTechnick}
						onRemoveTechnickAt={removeTechnickAt}
						onSelectTalentTree={selectTalentTree}
						onToggleTalent={toggleTalent}
						onJumpToStep={selectStep}
					/>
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
						{filteredAeons}
						totalAeonsCount={(options.aeons ?? []).length}
						{bookNameById}
						bind:equipSectionTab
						bind:equipSearch
						bind:equipCategory
						bind:spellSearch
						bind:perfSearch
						bind:aeonSearch
						bind:allowGmAeonPacts
						onInspectEquipage={inspectEquipage}
						onInspectMagick={inspectMagick}
						onInspectPerformance={inspectPerformance}
						onInspectAeon={inspectAeon}
						onAddEquipmentItem={addEquipmentItem}
						onUseScrollOrScore={requestUseScrollOrScore}
						onUpdateEquipmentQuantity={updateEquipmentQuantity}
						onToggleEquipmentEquipped={toggleEquipmentEquipped}
						onToggleSpell={toggleSpell}
						onTogglePerformance={togglePerformance}
						onToggleAeon={toggleAeon}
						onToggleBonusLanguage={toggleBonusLanguage}
					/>
				{/if}
			</section>

			<!-- RIGHT COLUMN (Desktop): Persistent Live Character Summary -->
			<BuilderSummarySidebar
				{build}
				{sheet}
				{selectedRace}
				{selectedClass}
				canGoPrevious={currentStep > 1}
				nextStepLabel={currentStep < 10 ? BUILDER_STEPS[currentStep].title : null}
				{saving}
				onPrevious={() => selectStep(currentStep - 1)}
				onNextOrFinish={() => {
					if (currentStep < 10) selectStep(currentStep + 1);
					else void handleFinishAndOpenSheet();
				}}
			/>
		</div>
	{/if}

	<CompendiumEntrySheet
		bind:open={compendiumSheetOpen}
		type={compendiumSheetType}
		entry={compendiumSheetEntry}
	/>

	<EquipSlotReplaceDialog
		bind:open={equipReplaceDialogOpen}
		session={equipReplaceSession}
		conflict={pendingEquipConflict}
		wielderSize={sheet.stats.size}
		wielderStr={sheet.attributes.str}
		onConfirmReplace={handleConfirmEquipReplace}
	/>

	<LearnSpellDialog
		bind:open={learnDialogOpen}
		session={learnDialogSession}
		request={pendingLearnRequest}
		onConfirm={handleConfirmLearn}
		onCancel={() => {
			pendingLearnRequest = null;
		}}
	/>

	<ConfirmActionDialog
		bind:open={confirmDialogOpen}
		title={confirmDialogConfig.title}
		description={confirmDialogConfig.description}
		details={confirmDialogConfig.details}
		confirmLabel={confirmDialogConfig.confirmLabel}
		iconKind={confirmDialogConfig.iconKind}
		onConfirm={handleConfirmBuilderAction}
		onCancel={() => {
			pendingConfirm = null;
		}}
	/>

	<VaultBackupSheet
		bind:open={vaultBackupOpen}
		title="Character Settings"
		{activeLocalId}
		activeCharacterName={build.name}
		campaignId={selectedCampaignId || null}
		showSources={true}
		{books}
		{selectedSourceIds}
		{sourceScopeLabel}
		{enabledSourceNames}
		{savedSourcesPreference}
		syncLabel={autosaveLabel}
		isOffline={catalogsOffline || serverStatus.offline}
		isCloudSynced={syncStatus === 'synced'}
		campaignSourcesNote={selectedCampaignId
			? 'Campaign is assigned — source selection is intersected with campaign-enabled rulebooks.'
			: null}
		onSourcesChange={handleSourcesChange}
		onToggleRememberSources={handleToggleRememberSources}
	/>
</main>
