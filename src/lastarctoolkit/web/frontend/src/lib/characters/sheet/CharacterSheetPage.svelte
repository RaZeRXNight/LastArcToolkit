<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import { fetchCampaignById } from '#lib/campaigns/types.js';
	import {
		applySelectClassTalentTree,
		applyToggleClassTalent
	} from '#lib/characters/builder/classAllocation.js';
	import {
		ATTRIBUTES,
		applyEquipmentAcquisition,
		calculateCharacterSheet,
		calculateXpProgress,
		canDualWieldEquippedWeapons,
		extractBuildDataFromRecord,
		getBreakGaugePenalties,
		getDualWieldSummary,
		getShieldBlockSummary,
		getWeaponAttackSummary,
		hydrateEquipmentFromCatalog,
		parseBulkValue,
		parseCostValue,
		serializeBuildDataToPayload
	} from '#lib/characters/calculator.js';
	import CompendiumEntrySheet, {
		resolveAeonCompendiumEntry,
		resolveClassCompendiumEntry,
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
		type EquipSlotConflict
	} from '#lib/characters/equipSlots.js';
	import {
		countAvailableSkillActions,
		extractAvailableSkillActions,
		type ExtraActionsAttributeFilter
	} from '#lib/characters/extraActions.js';
	import {
		buildUnifiedSheetFeatures,
		resetFeatureUsesForRest,
		resolveAeonStatsForLevel,
		resolveUnlockedClassFeatures
	} from '#lib/characters/features.js';
	import {
		extractCharacterSourceIds,
		formatSourceScopeLabel,
		getEnabledSourceNames,
		isSourceScopeRestricted,
		resolveSheetSourceIds
	} from '#lib/characters/sourceScope.js';
	import BuyEquipmentSheet from '#lib/characters/sheet/BuyEquipmentSheet.svelte';
	import SheetAeonsTab from '#lib/characters/sheet/SheetAeonsTab.svelte';
	import SheetBioTab from '#lib/characters/sheet/SheetBioTab.svelte';
	import SheetCombatTab from '#lib/characters/sheet/SheetCombatTab.svelte';
	import SheetEquipageTab from '#lib/characters/sheet/SheetEquipageTab.svelte';
	import SheetExtraActionsTab from '#lib/characters/sheet/SheetExtraActionsTab.svelte';
	import SheetMagickTab from '#lib/characters/sheet/SheetMagickTab.svelte';
	import SheetMobileBottomNav from '#lib/characters/sheet/SheetMobileBottomNav.svelte';
	import SheetMobileHeader from '#lib/characters/sheet/SheetMobileHeader.svelte';
	import SheetSidebar, { type SheetSection } from '#lib/characters/sheet/SheetSidebar.svelte';
	import SheetTalentsTechnicksTab from '#lib/characters/sheet/SheetTalentsTechnicksTab.svelte';
	import SheetVitalsDrawers from '#lib/characters/sheet/SheetVitalsDrawers.svelte';
	import {
		fetchCharacterById,
		fetchCharacterOptionsSection,
		updateCharacterFullApi,
		type ActiveAeonState,
		type AeonOption,
		type CharacterBuildData,
		type CharacterBuilderOptions,
		type CharacterEquipmentItem,
		type CharacterFeatureUseState,
		type CharacterFullRecord,
		type ComputedSkillEntry,
		type MagickOption,
		type PerformanceOption
	} from '#lib/characters/types.js';
	import {
		createSingleCharacterExport,
		slugifyFilename,
		triggerJsonDownload
	} from '#lib/storage/backup.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { VAULT_SCHEMA_VERSION } from '#lib/storage/types.js';
	import VaultBackupSheet from '#lib/storage/VaultBackupSheet.svelte';
	import {
		fetchCompendiumBooks,
		type CompendiumBook,
		type CompendiumEntry,
		type ElementType,
		type EquipageEntry
	} from '#lib/compendium/types.js';
	import { collapseAllSourcesSelection } from '#lib/compendium/url-state.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import ConfirmActionDialog from '#lib/shared/ConfirmActionDialog.svelte';
	import type { EquipageTabFilter } from '#lib/shared/equipageFilters.js';
	import {
		applyLearnRepertoireEntry,
		hasLearnedEntry,
		resolveScrollOrScoreTarget,
		type LearnableRepertoireKind
	} from '#lib/shared/scrollLinks.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import { CloudOffIcon, Login01Icon, UserIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { toast } from 'svelte-sonner';

	let character = $state.raw<CharacterFullRecord | null>(null);
	let activeLocalId = $state<string | null>(null);
	let activeCloudId = $state<string | null>(null);
	let requiresAuthForCloudOnly = $state(false);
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
	let campaignSourceIds = $state.raw<string[] | null>(null);
	let deferredLoaded = $state(false);
	let loadVersion = 0;
	let optionsReloadVersion = 0;

	let build = $state<CharacterBuildData | null>(null);
	let canEdit = $state(false);

	let loading = $state(true);
	let catalogsOffline = $state(false);
	let saving = $state(false);
	let loadError = $state<string | null>(null);

	let skillsTrainedOnlyFilter = $state(false);
	let activeSection = $state<SheetSection>('combat');

	type PendingSheetConfirm =
		| { kind: 'remove_equipment'; index: number; item: CharacterEquipmentItem }
		| { kind: 'deduct_last_equipment'; item: CharacterEquipmentItem };

	let confirmDialogOpen = $state(false);
	let pendingConfirm = $state.raw<PendingSheetConfirm | null>(null);

	let confirmDialogConfig = $derived.by(() => {
		if (!pendingConfirm) {
			return {
				title: '',
				description: '',
				details: [] as string[],
				confirmLabel: 'Confirm'
			};
		}
		if (pendingConfirm.kind === 'remove_equipment') {
			const { item } = pendingConfirm;
			const details = [
				`Category: ${item.category}${item.quantity > 1 ? ` · Quantity: ${item.quantity}` : ''}`
			];
			if (item.equipped) {
				details.push(
					'Currently equipped — removing it will also unequip it and recalculate your combat stats.'
				);
			}
			details.push('Your current gold total will remain unchanged.');
			return {
				title: `Remove "${item.name}"?`,
				description: `Permanently remove ${item.quantity > 1 ? `${item.quantity} × ` : ''}${item.name} from this character's Equipage?`,
				details,
				confirmLabel: 'Remove Item'
			};
		}
		const { item } = pendingConfirm;
		return {
			title: `Use last "${item.name}"?`,
			description: `Using your last ${item.name} will remove it completely from your Equipage.`,
			details: [
				`Category: ${item.category}`,
				item.equipped
					? 'Currently equipped — its active effects will no longer apply once removed.'
					: 'You can purchase or add another copy later from the Equipage tab.'
			],
			confirmLabel: 'Use & Remove'
		};
	});
	let extraActionsAttributeFilter = $state<ExtraActionsAttributeFilter>('all');
	let equipageFilter = $state<EquipageTabFilter>('all');
	let buySheetInitialCategory = $state<string | null>(null);
	let weaponSkillOverrides = $state<Record<string, string>>({});
	let shieldSkillOverrides = $state<Record<string, string>>({});
	let shieldBlocksThisTurn = $state(0);
	let readOnlyDualWield = $state(false);

	function openExtraActions(attribute: ExtraActionsAttributeFilter = 'all') {
		extraActionsAttributeFilter = attribute;
		activeSection = 'actions';
	}

	function openEquipageTab(filter: EquipageTabFilter = 'all') {
		equipageFilter = filter;
		activeSection = 'equipment';
	}

	function openBuyEquipmentSheet(initialCategory: string | null = null) {
		buySheetInitialCategory = initialCategory;
		buyEquipmentSheetOpen = true;
	}

	let hpSheetOpen = $state(false);
	let mpSheetOpen = $state(false);
	let breakSheetOpen = $state(false);
	let xpSheetOpen = $state(false);
	let settingsSheetOpen = $state(false);
	let buyEquipmentSheetOpen = $state(false);
	let equipReplaceDialogOpen = $state(false);
	let equipReplaceSession = $state(0);
	let pendingEquipConflict = $state.raw<EquipSlotConflict | null>(null);
	let learnDialogOpen = $state(false);
	let learnDialogSession = $state(0);
	let pendingLearnRequest = $state.raw<LearnSpellRequest | null>(null);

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

	function inspectTechnick(
		techOrName: { name: string; description?: string; special?: string } | string
	) {
		openCompendiumEntry('technicks', resolveTechnickCompendiumEntry(techOrName, options));
	}

	function inspectEquipage(item: CharacterEquipmentItem) {
		openCompendiumEntry('equipage', resolveEquipageCompendiumEntry(item, options));
	}

	function inspectMagick(
		spellOrName: MagickOption | { name: string; description?: string } | string
	) {
		openCompendiumEntry('magick', resolveMagickCompendiumEntry(spellOrName, options));
	}

	function inspectPerformance(
		perfOrName: PerformanceOption | { name: string; description?: string } | string
	) {
		openCompendiumEntry('performances', resolvePerformanceCompendiumEntry(perfOrName, options));
	}

	function inspectAeon(aeonOrName: AeonOption | { name: string; description?: string } | string) {
		openCompendiumEntry('aeons', resolveAeonCompendiumEntry(aeonOrName, options));
	}

	let selectedRace = $derived(
		build
			? (options.races.find((r) => r.id === build!.race_id) ??
					options.races.find((r) => r.name === build!.race_name) ??
					null)
			: null
	);
	let selectedClass = $derived(
		build
			? (options.classes.find((c) => c.id === build!.class_id) ??
					options.classes.find((c) => c.name === build!.class_name) ??
					null)
			: null
	);

	let hydratedEquipment = $derived.by(() => {
		if (!build) return [];
		return hydrateEquipmentFromCatalog(build.equipment, options.equipage);
	});

	let sheet = $derived(
		build
			? calculateCharacterSheet(
					{ ...build, equipment: hydratedEquipment },
					{
						race: selectedRace,
						cls: selectedClass,
						classesCatalog: options.classes,
						skillsCatalog: options.skills,
						technicksCatalog: options.technicks
					}
				)
			: null
	);

	let effectsBySource = $derived.by(() => {
		const map: Record<string, NonNullable<typeof sheet>['effects']> = {};
		for (const eff of sheet?.effects ?? []) {
			const key = `${eff.source_type}:${eff.source_name.toLowerCase()}`;
			(map[key] ??= []).push(eff);
		}
		return map;
	});

	let toggleableEffects = $derived((sheet?.effects ?? []).filter((e) => e.toggleable));

	let maxAttributeScore = $derived.by(() => {
		if (!sheet) return 0;
		return Math.max(...ATTRIBUTES.map((k) => sheet!.attributes[k]));
	});

	let breakPenalties = $derived(getBreakGaugePenalties(sheet?.play_state.break_gauge ?? 0));

	let dualWieldSummary = $derived(getDualWieldSummary(sheet?.technicks.all));

	let canDualWield = $derived(sheet ? canDualWieldEquippedWeapons(sheet) : false);

	let dualWieldActive = $derived(
		canDualWield && (canEdit ? Boolean(sheet?.play_state.dual_wielding) : readOnlyDualWield)
	);

	let effectiveSpeed = $derived.by(() => {
		if (!sheet) return 6;
		if (breakPenalties.is_broken) return 0;
		if (breakPenalties.half_speed) return Math.floor(sheet.stats.speed / 2);
		return sheet.stats.speed;
	});

	let effectiveDefences = $derived.by(() => {
		if (!sheet) return { ref: 10, fort: 10, will: 10 };
		const pen = breakPenalties.defence_penalty;
		return {
			ref: sheet.stats.defences.ref + pen,
			fort: sheet.stats.defences.fort + pen,
			will: sheet.stats.defences.will + pen
		};
	});

	let visibleSkills = $derived.by(() => {
		if (!sheet) return [];
		return skillsTrainedOnlyFilter ? sheet.skills.list.filter((s) => s.trained) : sheet.skills.list;
	});

	let availableSkillActionGroups = $derived.by(() => {
		if (!sheet) return [];
		return extractAvailableSkillActions(sheet.skills.list, options.skills);
	});

	let availableSkillActionCount = $derived(countAvailableSkillActions(availableSkillActionGroups));

	let resolvedTalents = $derived.by(() => {
		if (!sheet) return [];
		const activeClassOpts =
			sheet.classes.length > 0
				? sheet.classes
						.map(
							(c) =>
								options.classes.find((o) => o.id === c.class_id) ??
								options.classes.find((o) => o.name === c.class_name) ??
								null
						)
						.filter((o): o is NonNullable<typeof o> => o !== null)
				: selectedClass
					? [selectedClass]
					: [];
		const allTalents = activeClassOpts.flatMap((clsOpt) =>
			(clsOpt.talent_trees ?? []).flatMap((tree) =>
				tree.talents.map((t) => ({
					...t,
					treeName: sheet!.is_multiclass ? `${clsOpt.name} · ${tree.name}` : tree.name
				}))
			)
		);
		return sheet.talents.selected.map((name) => {
			const matched = allTalents.find((t) => t.name.toLowerCase() === name.toLowerCase());
			return (
				matched ?? {
					name,
					treeName: selectedClass?.name ?? 'Class',
					description: '',
					prerequisites: []
				}
			);
		});
	});

	let resolvedTechnicks = $derived.by(() => {
		if (!sheet) return [];
		const seen: string[] = [];
		const result = [];
		for (const tName of sheet.technicks.all) {
			const clean = tName.replace(/\*+$/, '').trim();
			const key = clean.toLowerCase();
			if (seen.includes(key)) continue;
			seen.push(key);
			const matched =
				options.technicks.find((t) => t.name.toLowerCase() === key) ??
				options.technicks.find((t) => key.startsWith(t.name.toLowerCase()));
			const count = sheet.technicks.all.filter(
				(x) => x.replace(/\*+$/, '').trim().toLowerCase() === key
			).length;
			result.push({
				name: clean,
				count,
				isStarting: sheet.technicks.starting.some(
					(s) => s.replace(/\*+$/, '').trim().toLowerCase() === key
				),
				description: matched?.description ?? '',
				special: matched?.special ?? ''
			});
		}
		return result;
	});

	let resolvedSpells = $derived.by(() => {
		if (!sheet) return [];
		return sheet.spellbook.spells.map((sName) => {
			const matched = options.magick.find((m) => m.name.toLowerCase() === sName.toLowerCase());
			return matched ?? { id: 0, source_id: '', name: sName, description: '' };
		});
	});

	let resolvedPerformances = $derived.by(() => {
		if (!sheet) return [];
		return sheet.spellbook.performances.map((pName) => {
			const matched = options.performances.find(
				(p) => p.name.toLowerCase() === pName.toLowerCase()
			);
			return matched ?? { id: 0, source_id: '', name: pName, description: '' };
		});
	});

	let unlockedClassFeatures = $derived(
		sheet ? resolveUnlockedClassFeatures(sheet, options.classes, selectedClass) : []
	);

	let pinnedCombatFeatures = $derived.by(() => {
		if (!sheet) return [];
		const pinnedIds = sheet.play_state.pinned_features ?? [];
		if (pinnedIds.length === 0) return [];
		const allFeatures = buildUnifiedSheetFeatures({
			classFeatures: unlockedClassFeatures,
			talents: resolvedTalents,
			technicks: resolvedTechnicks,
			race: selectedRace
		});
		const byId = new Map(allFeatures.map((f) => [f.id, f]));
		return pinnedIds
			.map((id) => byId.get(id))
			.filter((f): f is NonNullable<typeof f> => Boolean(f));
	});

	let showAeonsTab = $derived(Boolean(sheet?.spellbook.can_summon_aeons));

	let activeEnvelope = $derived(
		activeLocalId
			? (characterVault.visibleEnvelopes.find((e) => e.localId === activeLocalId) ?? null)
			: null
	);

	let isCloudSynced = $derived(
		Boolean(
			authState.isAuthenticated &&
			((activeEnvelope && activeEnvelope.cloudId && activeEnvelope.syncStatus === 'synced') ||
				(!activeLocalId && activeCloudId))
		)
	);

	let syncLabel = $derived.by(() => {
		if (catalogsOffline || serverStatus.offline) {
			return 'Offline · Saved Locally';
		}
		if (activeEnvelope) {
			if (authState.isAuthenticated) {
				if (activeEnvelope.cloudId && activeEnvelope.syncStatus === 'synced') {
					return 'Saved Locally · Cloud Backed Up';
				}
				if (activeEnvelope.cloudId) {
					return 'Saved Locally · Cloud Pending';
				}
			} else if (activeEnvelope.cloudId) {
				return activeEnvelope.syncStatus === 'local_modified'
					? 'Offline Copy · Unsynced Edits'
					: 'Offline Copy (Cloud Character)';
			}
			return 'Saved Locally in Vault';
		}
		if (authState.isAuthenticated && activeCloudId) {
			return 'Cloud Character';
		}
		return 'Local Sheet';
	});

	let bookNameById = $derived(
		Object.fromEntries(books.map((b) => [b.uuid, b.name])) as Record<string, string>
	);

	let activeCampaignId = $derived(
		character?.campaigns?.find((c) => c.active)?.campaign_id ??
			character?.campaigns?.[0]?.campaign_id ??
			null
	);

	let characterSourceIds = $derived.by(() => {
		if (build && build.enabled_source_ids !== undefined) {
			return build.enabled_source_ids;
		}
		return extractCharacterSourceIds(character?.data);
	});

	let effectiveSourceIds = $derived(resolveSheetSourceIds(characterSourceIds, campaignSourceIds));

	let sourceRestricted = $derived(isSourceScopeRestricted(effectiveSourceIds, books));

	let enabledSourceNames = $derived(getEnabledSourceNames(effectiveSourceIds, books));

	let sourceScopeLabel = $derived(formatSourceScopeLabel(effectiveSourceIds, books));

	let noSourcesEnabled = $derived(effectiveSourceIds !== null && effectiveSourceIds.length === 0);

	let compendiumSheetSourceName = $derived(
		compendiumSheetEntry?.source_id ? (bookNameById[compendiumSheetEntry.source_id] ?? null) : null
	);

	let builderQueryString = $derived.by(() => {
		if (!character) return '';
		if (activeLocalId) {
			return character.id && character.id !== activeLocalId
				? `id=${encodeURIComponent(character.id)}&local_id=${encodeURIComponent(activeLocalId)}`
				: `local_id=${encodeURIComponent(activeLocalId)}`;
		}
		return `id=${encodeURIComponent(character.id)}`;
	});

	let desktopTabs = $derived.by(() => {
		if (!sheet) return [];
		const tabs: { id: Exclude<SheetSection, 'skills'>; label: string }[] = [
			{ id: 'combat', label: 'Combat & Skills' },
			{ id: 'actions', label: `Extra Actions (${availableSkillActionCount})` },
			{ id: 'equipment', label: `Equipage (${sheet.equipment.items.length})` },
			{
				id: 'talents_technicks',
				label: `Features & Talents (${unlockedClassFeatures.length + resolvedTalents.length + resolvedTechnicks.length + (selectedRace?.traits ?? []).length})`
			},
			{
				id: 'magick',
				label: `Magick & Performances (${resolvedSpells.length + resolvedPerformances.length})`
			}
		];
		if (showAeonsTab) {
			tabs.push({
				id: 'aeons',
				label: `Aeons (${(sheet.spellbook.aeons ?? []).length})`
			});
		}
		tabs.push({ id: 'bio', label: 'Bio & Notes' });
		return tabs;
	});

	let activeDesktopTab = $derived<Exclude<SheetSection, 'skills'>>(
		activeSection === 'skills' ? 'combat' : activeSection
	);

	function handleDesktopTabKeydown(e: KeyboardEvent, idx: number) {
		if (desktopTabs.length === 0) return;
		let nextIdx: number | null = null;
		if (e.key === 'ArrowRight') nextIdx = (idx + 1) % desktopTabs.length;
		else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + desktopTabs.length) % desktopTabs.length;
		else if (e.key === 'Home') nextIdx = 0;
		else if (e.key === 'End') nextIdx = desktopTabs.length - 1;
		if (nextIdx === null) return;
		e.preventDefault();
		const targetTab = desktopTabs[nextIdx];
		activeSection = targetTab.id;
		const el = document.getElementById(`sheet-tab-${targetTab.id}`);
		el?.focus();
	}

	async function handleExportJson() {
		if (!character) return;
		try {
			if (activeLocalId) {
				const { filename } = await characterVault.exportSingleCharacterFile(activeLocalId);
				toast.success(`Exported ${filename}.`);
				return;
			}
			const now = new Date().toISOString();
			const payload = createSingleCharacterExport({
				localId: character.id,
				cloudId: activeCloudId,
				schemaVersion: VAULT_SCHEMA_VERSION,
				syncStatus: 'synced',
				localUpdatedAt: character.updated_at ?? now,
				cloudUpdatedAt: character.updated_at ?? now,
				record: character
			});
			const filename = `${slugifyFilename(character.name)}.lastarc-character.json`;
			triggerJsonDownload(filename, payload);
			toast.success(`Exported ${filename}.`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Unable to export character JSON.');
		}
	}

	function resolveWeaponAttack(weapon: CharacterEquipmentItem) {
		if (!sheet) {
			return {
				skill_name: '1-Handed',
				attack_mod: 0,
				damage_mod: 0,
				is_light: false,
				is_heavy: false,
				must_use_light_skill: false,
				can_be_thrown: false,
				can_use_one_handed_with_str: false,
				requires_str_15_for_1h: false,
				hands_required: 1 as const,
				finesse_applied: false,
				allowed_skills: ['1-Handed'],
				skill_options: [{ skill_name: '1-Handed', attack_mod: 0, trained: false }],
				dual_wield_applied: false,
				dual_wield_penalty: 0,
				dual_wield_tier: 0 as const,
				dual_wield_technick: null
			};
		}
		const key = `${weapon.category}:${weapon.name}`;
		return getWeaponAttackSummary(weapon, sheet, weaponSkillOverrides[key], {
			dualWielding: dualWieldActive
		});
	}

	function resolveShieldBlock(shield: CharacterEquipmentItem) {
		if (!sheet) {
			return {
				size_class: 'standard' as const,
				size_label: 'Standard Shield',
				bulk: 1,
				bulk_label: '1 Bulk',
				hands_required: 1 as const,
				proficient: false,
				proficiency_penalty: -5,
				cumulative_block_penalty: -10,
				shield_attack_bonus: 0,
				skill_name: '1-Handed',
				block_mod: -5,
				allowed_skills: ['1-Handed'],
				skill_options: [{ skill_name: '1-Handed', block_mod: -5, trained: false }],
				must_use_light_skill: false,
				can_use_one_handed_with_str: false,
				requires_str_15_for_1h: false,
				consecutive_block_mods: [-5, -15, -25] as [number, number, number]
			};
		}
		const key = `${shield.category}:${shield.name}`;
		return getShieldBlockSummary(shield, sheet, shieldSkillOverrides[key]);
	}

	let activeShieldBlock = $derived(
		sheet?.equipment.equipped_shield ? resolveShieldBlock(sheet.equipment.equipped_shield) : null
	);

	let persistInFlight = false;
	let persistQueued = false;

	async function persistSheetState() {
		if (!character || !build || !sheet || !canEdit) return;
		if (persistInFlight) {
			persistQueued = true;
			return;
		}
		persistInFlight = true;
		saving = true;
		try {
			do {
				persistQueued = false;
				if (!character || !build || !sheet) break;

				if (activeLocalId) {
					const env = await characterVault.saveBuildLocally({
						localId: activeLocalId,
						cloudId: activeCloudId,
						build,
						sheet,
						existingRecord: character
					});
					character = env.record;
					if (
						activeCloudId &&
						authState.isAuthenticated &&
						!serverStatus.offline &&
						characterVault.meta.autoCloudBackup
					) {
						try {
							const synced = await characterVault.backupCharacterToCloud(env.localId);
							character = synced.record;
						} catch {
							// Keep offline-saved state intact if cloud backup is unreachable
						}
					}
				} else if (activeCloudId && authState.isAuthenticated) {
					const payload = build.is_quick_create
						? {
								data: {
									...(character.data ?? {}),
									equipment: sheet.equipment.items,
									spells: build.spells,
									performances: build.performances,
									bio: sheet.bio,
									...(build.enabled_source_ids !== undefined
										? { enabled_source_ids: build.enabled_source_ids }
										: {}),
									play_state: sheet.play_state
								}
							}
						: serializeBuildDataToPayload(build, sheet);
					const updated = await updateCharacterFullApi(activeCloudId, payload);
					character = updated;
				}
			} while (persistQueued);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to save character sheet.');
		} finally {
			persistInFlight = false;
			saving = false;
		}
	}

	function adjustHp(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextHp = Math.min(sheet.stats.max_hp, Math.max(0, sheet.play_state.hp_current + delta));
		build.play_state = { ...sheet.play_state, hp_current: nextHp };
		void persistSheetState();
	}

	function setExactHp(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		const nextHp = Math.min(sheet.stats.max_hp, Math.max(0, Math.trunc(value)));
		build.play_state = { ...sheet.play_state, hp_current: nextHp };
		void persistSheetState();
	}

	function setSecondWindUsed(used: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(used)) return;
		const clamped = Math.min(sheet.stats.second_wind_uses, Math.max(0, Math.trunc(used)));
		build.play_state = { ...sheet.play_state, second_wind_used: clamped };
		void persistSheetState();
	}

	function triggerSecondWind() {
		if (!build || !sheet || !canEdit) return;
		if (sheet.play_state.second_wind_used >= sheet.stats.second_wind_uses) return;
		const nextHp = Math.min(
			sheet.stats.max_hp,
			sheet.play_state.hp_current + sheet.stats.second_wind_heal
		);
		build.play_state = {
			...sheet.play_state,
			hp_current: nextHp,
			second_wind_used: sheet.play_state.second_wind_used + 1
		};
		toast.success(`Used Second Wind (+${sheet.stats.second_wind_heal} HP).`);
		void persistSheetState();
	}

	function adjustMp(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextMp = Math.min(sheet.stats.max_mp, Math.max(0, sheet.play_state.mp_current + delta));
		build.play_state = { ...sheet.play_state, mp_current: nextMp };
		void persistSheetState();
	}

	function setExactMp(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		const nextMp = Math.min(sheet.stats.max_mp, Math.max(0, Math.trunc(value)));
		build.play_state = { ...sheet.play_state, mp_current: nextMp };
		void persistSheetState();
	}

	function adjustGold(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextGold = Math.max(0, sheet.play_state.gold_current + delta);
		build.play_state = { ...sheet.play_state, gold_current: nextGold };
		void persistSheetState();
	}

	function setGold(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		build.play_state = { ...sheet.play_state, gold_current: Math.max(0, Math.trunc(value)) };
		void persistSheetState();
	}

	function adjustXp(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const wasReady = sheet.progression.can_level_up;
		const prevEligible = sheet.progression.eligible_level;
		const nextXp = Math.max(0, sheet.play_state.xp_current + delta);
		const nextProg = calculateXpProgress(sheet.level, nextXp);
		build.play_state = { ...sheet.play_state, xp_current: nextXp };
		if (nextProg.can_level_up && (!wasReady || nextProg.eligible_level > prevEligible)) {
			toast.info(
				`Level Up ready! ${character?.name ?? 'Character'} has enough XP to reach Level ${nextProg.eligible_level}.`
			);
		}
		void persistSheetState();
	}

	function setExactXp(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		const wasReady = sheet.progression.can_level_up;
		const prevEligible = sheet.progression.eligible_level;
		const nextXp = Math.max(0, Math.trunc(value));
		const nextProg = calculateXpProgress(sheet.level, nextXp);
		build.play_state = { ...sheet.play_state, xp_current: nextXp };
		if (nextProg.can_level_up && (!wasReady || nextProg.eligible_level > prevEligible)) {
			toast.info(
				`Level Up ready! ${character?.name ?? 'Character'} has enough XP to reach Level ${nextProg.eligible_level}.`
			);
		}
		void persistSheetState();
	}

	function setBreakGauge(step: number) {
		if (!build || !sheet || !canEdit) return;
		build.play_state = { ...sheet.play_state, break_gauge: Math.min(0, Math.max(-5, step)) };
		void persistSheetState();
	}

	function setHeroPoints(count: number) {
		if (!build || !sheet || !canEdit) return;
		build.play_state = {
			...sheet.play_state,
			hero_points_current: Math.min(sheet.stats.hero_points_max, Math.max(0, count))
		};
		void persistSheetState();
	}

	function cycleHeroPoints() {
		if (!sheet || !canEdit) return;
		const curr = sheet.play_state.hero_points_current;
		const max = sheet.stats.hero_points_max;
		setHeroPoints(curr > 0 ? curr - 1 : max);
	}

	function triggerFullRest() {
		if (!build || !sheet || !canEdit) return;
		build.play_state = {
			...sheet.play_state,
			hp_current: sheet.stats.max_hp,
			mp_current: sheet.stats.max_mp,
			break_gauge: 0,
			hero_points_current: sheet.stats.hero_points_max,
			second_wind_used: 0,
			active_effect_ids: [],
			feature_uses: resetFeatureUsesForRest(sheet.play_state.feature_uses, 'day'),
			active_aeon: null
		};
		shieldBlocksThisTurn = 0;
		toast.success(
			'Completed a Full Rest: HP, MP, Break Gauge, Hero Points, and ability uses restored.'
		);
		void persistSheetState();
	}

	function setFeatureUseState(featureId: string, nextState: CharacterFeatureUseState | null) {
		if (!build || !sheet || !canEdit) return;
		const current = { ...(sheet.play_state.feature_uses ?? {}) };
		if (nextState === null) {
			delete current[featureId];
		} else {
			current[featureId] = nextState;
		}
		build.play_state = { ...sheet.play_state, feature_uses: current };
		void persistSheetState();
	}

	function resetFeatureUses(scope: 'encounter' | 'day') {
		if (!build || !sheet || !canEdit) return;
		build.play_state = {
			...sheet.play_state,
			feature_uses: resetFeatureUsesForRest(sheet.play_state.feature_uses, scope)
		};
		toast.success(
			scope === 'encounter'
				? 'Encounter ability uses restored.'
				: 'Encounter and daily ability uses restored.'
		);
		void persistSheetState();
	}

	function togglePinFeature(featureId: string) {
		if (!build || !sheet || !canEdit) return;
		const current = sheet.play_state.pinned_features ?? [];
		const next = current.includes(featureId)
			? current.filter((id) => id !== featureId)
			: [...current, featureId];
		build.play_state = { ...sheet.play_state, pinned_features: next };
		void persistSheetState();
	}

	function spendFeatureMp(label: string, mpCost: number) {
		if (!build || !sheet || !canEdit || mpCost <= 0) return;
		if (sheet.play_state.mp_current < mpCost) {
			toast.error(`Not enough MP for ${label} (requires ${mpCost} MP).`);
			return;
		}
		const nextMp = Math.max(0, sheet.play_state.mp_current - mpCost);
		build.play_state = { ...sheet.play_state, mp_current: nextMp };
		toast.success(`Spent ${mpCost} MP for ${label} (${nextMp}/${sheet.stats.max_mp} MP left).`);
		void persistSheetState();
	}

	function toggleBoundAeon(aeonName: string) {
		if (!build || !canEdit) return;
		const current = build.aeons ?? [];
		const low = aeonName.trim().toLowerCase();
		const exists = current.some((a) => a.trim().toLowerCase() === low);
		build.aeons = exists
			? current.filter((a) => a.trim().toLowerCase() !== low)
			: [...current, aeonName.trim()];
		toast.success(exists ? `Unbound ${aeonName}.` : `Bound ${aeonName}.`);
		void persistSheetState();
	}

	function summonAeon(aeon: AeonOption, deductMp: boolean) {
		if (!build || !sheet || !canEdit) return;
		const effectiveLevel =
			sheet.spellbook.summoner_level && sheet.spellbook.summoner_level > 0
				? sheet.spellbook.summoner_level
				: Math.min(10, Math.max(1, sheet.level));
		const stats = resolveAeonStatsForLevel(
			aeon,
			effectiveLevel,
			sheet.attribute_modifiers.mnd ?? 0
		);
		let nextMp = sheet.play_state.mp_current;
		if (deductMp && stats.summonMpCost != null) {
			if (nextMp < stats.summonMpCost) {
				toast.error(`Need ${stats.summonMpCost} MP to summon ${aeon.name}.`);
				return;
			}
			nextMp = Math.max(0, nextMp - stats.summonMpCost);
		}
		build.play_state = {
			...sheet.play_state,
			mp_current: nextMp,
			active_aeon: {
				name: aeon.name,
				hp_current: stats.maxHp,
				mp_current: stats.maxMp,
				turns_remaining: stats.durationTurns,
				summoned: true
			}
		};
		toast.success(
			deductMp && stats.summonMpCost != null
				? `Summoned ${aeon.name} (-${stats.summonMpCost} MP, ${stats.durationTurns} turns).`
				: `Summoned ${aeon.name} (${stats.durationTurns} turns).`
		);
		void persistSheetState();
	}

	function dismissAeon() {
		if (!build || !sheet || !canEdit) return;
		const prevName = sheet.play_state.active_aeon?.name ?? 'Aeon';
		build.play_state = { ...sheet.play_state, active_aeon: null };
		toast.info(`Dismissed ${prevName}.`);
		void persistSheetState();
	}

	function updateActiveAeon(patch: Partial<ActiveAeonState>) {
		if (!build || !sheet || !canEdit || !sheet.play_state.active_aeon) return;
		build.play_state = {
			...sheet.play_state,
			active_aeon: {
				...sheet.play_state.active_aeon,
				...patch
			}
		};
		void persistSheetState();
	}

	function toggleSituationalEffect(effectId: string) {
		if (!build || !sheet || !canEdit) return;
		const current = sheet.play_state.active_effect_ids ?? [];
		const next = current.includes(effectId)
			? current.filter((id) => id !== effectId)
			: [...current, effectId];
		build.play_state = { ...sheet.play_state, active_effect_ids: next };
		void persistSheetState();
	}

	function selectSheetTalentTree(
		classKey: { classId?: number | null; className?: string | null },
		treeName: string | null
	) {
		if (!build || !canEdit) return;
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
		void persistSheetState();
	}

	function toggleSheetTalent(
		classKey: { classId?: number | null; className?: string | null },
		treeName: string,
		talentName: string
	) {
		if (!build || !canEdit) return;
		const next = applyToggleClassTalent(build, options.classes, classKey, treeName, talentName);
		if (!next) {
			toast.warning(
				`Each class is restricted to 1 talent tree. Switch ${classKey.className ?? 'this class'} to ${treeName} first.`
			);
			return;
		}
		build.classes = next.classes;
		build.talents = next.talents;
		void persistSheetState();
	}

	function toggleDualWield() {
		if (!sheet || !canDualWield) return;
		if (!canEdit || !build) {
			readOnlyDualWield = !readOnlyDualWield;
			return;
		}
		const next = !sheet.play_state.dual_wielding;
		build.play_state = { ...sheet.play_state, dual_wielding: next };
		void persistSheetState();
	}

	function preserveCurrentGoldInPlayState() {
		if (!build || !sheet) return;
		if (build.play_state?.gold_current == null) {
			build.play_state = {
				...sheet.play_state,
				gold_current: sheet.play_state.gold_current
			};
		}
	}

	function toggleEquipItem(index: number) {
		if (!build || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		if (!target.equipped) {
			const conflict = detectEquipSlotConflict(
				hydratedEquipment,
				index,
				sheet?.stats.size,
				sheet?.attributes.str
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
		void persistSheetState();
	}

	function handleConfirmEquipReplace(replaceIndices: number[]) {
		if (!build || !canEdit || !pendingEquipConflict) return;
		const conflict = pendingEquipConflict;
		const replacedNames = replaceIndices
			.map((idx) => build?.equipment[idx]?.name)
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
		void persistSheetState();
	}

	function adjustEquipmentQuantity(index: number, delta: number) {
		if (!build || !sheet || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		const nextQty = target.quantity + delta;
		if (nextQty < 1) return;
		preserveCurrentGoldInPlayState();
		const updated = [...build.equipment];
		updated[index] = { ...target, quantity: nextQty };
		build.equipment = updated;
		void persistSheetState();
	}

	function requestRemoveEquipmentItem(index: number) {
		if (!build || !sheet || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		pendingConfirm = { kind: 'remove_equipment', index, item: target };
		confirmDialogOpen = true;
	}

	function removeEquipmentItem(index: number) {
		if (!build || !sheet || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		preserveCurrentGoldInPlayState();
		build.equipment = build.equipment.filter((_, idx) => idx !== index);
		toast.success(`Removed ${target.name} from Equipage.`);
		void persistSheetState();
	}

	function findEquippedItemIndex(item: CharacterEquipmentItem): number {
		if (!build) return -1;
		const lowName = item.name.trim().toLowerCase();
		const lowCat = (item.category ?? '').trim().toLowerCase();
		const byIdAndEquipped =
			item.id != null ? build.equipment.findIndex((e) => e.equipped && e.id === item.id) : -1;
		if (byIdAndEquipped >= 0) return byIdAndEquipped;
		return build.equipment.findIndex(
			(e) =>
				e.equipped &&
				e.name.trim().toLowerCase() === lowName &&
				(e.category ?? '').trim().toLowerCase() === lowCat
		);
	}

	function unequipEquipmentItem(item: CharacterEquipmentItem) {
		if (!build || !canEdit) return;
		const idx = findEquippedItemIndex(item);
		if (idx < 0) return;
		const target = build.equipment[idx];
		const updated = [...build.equipment];
		updated[idx] = { ...target, equipped: false };
		build.equipment = updated;
		toast.success(`Unequipped ${target.name}.`);
		void persistSheetState();
	}

	function openLearnDialog(
		kind: LearnableRepertoireKind,
		targetName: string,
		fallbackSchool?: string,
		sourceItem: LearnSpellSourceItem | null = null
	) {
		if (!build || !sheet || !canEdit) return;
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
		if (!build) return -1;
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

	function requestUseInventoryScrollOrScore(index: number) {
		if (!build || !sheet || !canEdit) return;
		const item = build.equipment[index];
		if (!item) return;
		const target = resolveScrollOrScoreTarget(item);
		if (!target) return;
		openLearnDialog(target.kind, target.name, target.school, {
			name: item.name,
			category: item.category,
			consumeEquipmentIndex: index,
			remainingAfterUse: Math.max(0, item.quantity - 1)
		});
	}

	function requestUseCatalogScrollOrScore(entry: EquipageEntry) {
		if (!build || !sheet || !canEdit) return;
		const target = resolveScrollOrScoreTarget(entry);
		if (!target) return;
		const ownedIdx = findOwnedEquipmentIndex(entry);
		const consumeIdx = ownedIdx >= 0 ? ownedIdx : null;
		const remainingAfterUse =
			consumeIdx !== null ? Math.max(0, build.equipment[consumeIdx].quantity - 1) : undefined;
		openLearnDialog(target.kind, target.name, target.school, {
			name: entry.name,
			category: entry.category,
			consumeEquipmentIndex: consumeIdx,
			remainingAfterUse
		});
	}

	function handleConfirmLearn(overrideName: string | null) {
		const req = pendingLearnRequest;
		if (!build || !sheet || !canEdit || !req) return;
		if (req.sourceItem?.consumeEquipmentIndex !== null) {
			preserveCurrentGoldInPlayState();
		}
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
		void persistSheetState();
	}

	function requestDeductEquipmentItem(item: CharacterEquipmentItem) {
		if (!build || !sheet || !canEdit) return;
		const idx = findEquippedItemIndex(item);
		if (idx < 0) return;
		const target = build.equipment[idx];
		const learnTarget = resolveScrollOrScoreTarget(target);
		if (
			learnTarget &&
			!hasLearnedEntry(
				learnTarget.kind === 'magick' ? build.spells : build.performances,
				learnTarget.name
			)
		) {
			requestUseInventoryScrollOrScore(idx);
			return;
		}
		if (target.quantity > 1) {
			deductEquipmentItem(target);
			return;
		}
		pendingConfirm = { kind: 'deduct_last_equipment', item: target };
		confirmDialogOpen = true;
	}

	function deductEquipmentItem(item: CharacterEquipmentItem) {
		if (!build || !sheet || !canEdit) return;
		const idx = findEquippedItemIndex(item);
		if (idx < 0) return;
		const target = build.equipment[idx];
		preserveCurrentGoldInPlayState();
		if (target.quantity > 1) {
			const nextQty = target.quantity - 1;
			const updated = [...build.equipment];
			updated[idx] = { ...target, quantity: nextQty };
			build.equipment = updated;
			toast.success(`Used 1 × ${target.name} (${nextQty} remaining).`);
		} else {
			build.equipment = build.equipment.filter((_, i) => i !== idx);
			toast.success(`Used last ${target.name} (removed from Equipage).`);
		}
		void persistSheetState();
	}

	function handleConfirmSheetAction() {
		const action = pendingConfirm;
		confirmDialogOpen = false;
		pendingConfirm = null;
		if (!action) return;
		if (action.kind === 'remove_equipment') {
			removeEquipmentItem(action.index);
		} else if (action.kind === 'deduct_last_equipment') {
			deductEquipmentItem(action.item);
		}
	}

	function readEquipageStringProp(entry: EquipageEntry, key: string): string | undefined {
		const value = entry[key];
		return typeof value === 'string' && value.trim() ? value : undefined;
	}

	function buildEquipmentItemFromEntry(entry: EquipageEntry): CharacterEquipmentItem {
		const lowName = entry.name.trim().toLowerCase();
		const lowCat = (entry.category ?? '').trim().toLowerCase();
		const matchedOption =
			(entry.id != null ? options.equipage.find((e) => e.id === entry.id) : undefined) ??
			options.equipage.find(
				(e) => e.name.toLowerCase() === lowName && e.category.toLowerCase() === lowCat
			);
		return {
			id: entry.id ?? matchedOption?.id,
			source_id: entry.source_id ?? matchedOption?.source_id,
			name: entry.name,
			category: entry.category,
			cost: entry.cost,
			cost_value: parseCostValue(entry.cost),
			availability: entry.availability,
			bulk: entry.bulk,
			bulk_value: parseBulkValue(entry.bulk),
			quantity: 1,
			equipped: false,
			description: entry.description,
			damage: readEquipageStringProp(entry, 'damage') ?? matchedOption?.damage,
			damage_type: readEquipageStringProp(entry, 'damage_type') ?? matchedOption?.damage_type,
			attack_bonus: readEquipageStringProp(entry, 'attack_bonus') ?? matchedOption?.attack_bonus,
			size: readEquipageStringProp(entry, 'size') ?? matchedOption?.size,
			reflex_bonus: readEquipageStringProp(entry, 'reflex_bonus'),
			max_agility_bonus: readEquipageStringProp(entry, 'max_agility_bonus'),
			armour_check_penalty: readEquipageStringProp(entry, 'armour_check_penalty'),
			damage_reduction: readEquipageStringProp(entry, 'damage_reduction'),
			slot: readEquipageStringProp(entry, 'slot'),
			effect: readEquipageStringProp(entry, 'effect'),
			fields_of_study: readEquipageStringProp(entry, 'fields_of_study'),
			magicks: entry.magicks ?? matchedOption?.magicks,
			performances: entry.performances ?? matchedOption?.performances
		};
	}

	function acquireEquipmentItem(entry: EquipageEntry, mode: 'buy' | 'give') {
		if (!build || !sheet || !canEdit) return;
		const startingGold = sheet.play_state.gold_current;
		const newItem = buildEquipmentItemFromEntry(entry);
		const result = applyEquipmentAcquisition({
			equipment: build.equipment,
			currentGold: startingGold,
			item: newItem,
			mode
		});

		if (!result.ok) {
			toast.error(result.error ?? `Unable to ${mode} ${entry.name}.`);
			return;
		}

		build.play_state = {
			...sheet.play_state,
			gold_current: result.gold_current
		};
		build.equipment = result.equipment;

		if (mode === 'buy') {
			toast.success(
				result.cost > 0
					? `Bought ${entry.name} for ${result.cost.toLocaleString()} gil (${result.gold_current.toLocaleString()} gil remaining).`
					: `Bought ${entry.name}.`
			);
		} else {
			toast.success(`Gave ${entry.name} to ${character?.name ?? 'character'} (no gil spent).`);
		}
		void persistSheetState();
	}

	function buyEquipmentItem(entry: EquipageEntry) {
		acquireEquipmentItem(entry, 'buy');
	}

	function giveEquipmentItem(entry: EquipageEntry) {
		acquireEquipmentItem(entry, 'give');
	}

	async function reloadSheetOptions(campId: string | null, srcIds: string[] | null) {
		const version = ++optionsReloadVersion;
		const capturedLoadVersion = loadVersion;
		deferredLoaded = false;
		let failedOffline = false;

		const deferredPromise = fetchCharacterOptionsSection({
			campaign_id: campId,
			sections: 'deferred',
			source_ids: srcIds,
			bypassCache: catalogsOffline
		})
			.then((deferred) => {
				if (version !== optionsReloadVersion || capturedLoadVersion !== loadVersion) return;
				options = {
					...options,
					technicks: deferred.technicks ?? [],
					magick: deferred.magick ?? [],
					performances: deferred.performances ?? [],
					equipage: deferred.equipage ?? [],
					aeons: deferred.aeons ?? []
				};
				deferredLoaded = true;
			})
			.catch((err) => {
				if (version !== optionsReloadVersion || capturedLoadVersion !== loadVersion) return;
				if (isOfflineError(err) || serverStatus.offline) {
					failedOffline = true;
					catalogsOffline = true;
				} else {
					toast.error(err instanceof Error ? err.message : 'Failed to reload extended catalogs.');
				}
			});

		try {
			const coreOpts = await fetchCharacterOptionsSection({
				campaign_id: campId,
				sections: 'core',
				source_ids: srcIds,
				bypassCache: catalogsOffline
			});
			if (version !== optionsReloadVersion || capturedLoadVersion !== loadVersion) return;
			catalogsOffline = failedOffline;
			options = {
				...options,
				races: coreOpts.races ?? [],
				classes: coreOpts.classes ?? [],
				skills: coreOpts.skills ?? []
			};
		} catch (err) {
			if (version !== optionsReloadVersion || capturedLoadVersion !== loadVersion) return;
			if (isOfflineError(err) || serverStatus.offline) {
				catalogsOffline = true;
			} else {
				toast.error(err instanceof Error ? err.message : 'Failed to reload source catalogs.');
			}
		}
		void deferredPromise;
	}

	function handleSourcesChange(nextSourceIds: string[] | null) {
		if (!build || !canEdit) return;
		const collapsed =
			nextSourceIds === null ? null : collapseAllSourcesSelection(nextSourceIds, books);
		build.enabled_source_ids = collapsed;
		void persistSheetState();
		void reloadSheetOptions(activeCampaignId, collapsed);
	}

	async function loadCharacterSheet(localId: string | null, cloudId: string | null) {
		const version = ++loadVersion;
		loading = true;
		deferredLoaded = false;
		loadError = null;
		requiresAuthForCloudOnly = false;
		campaignSourceIds = null;
		extraActionsAttributeFilter = 'all';
		equipageFilter = 'all';
		buySheetInitialCategory = null;
		shieldSkillOverrides = {};
		shieldBlocksThisTurn = 0;
		readOnlyDualWield = false;
		options = {
			races: [],
			classes: [],
			skills: [],
			technicks: [],
			magick: [],
			performances: [],
			equipage: [],
			aeons: []
		};
		try {
			await characterVault.init();
			if (version !== loadVersion) return;

			let localEnv =
				(localId ? characterVault.getByLocalId(localId) : null) ??
				(cloudId ? characterVault.getByAnyId(cloudId) : null);
			if (localEnv && !characterVault.isVisibleEnvelope(localEnv)) {
				localEnv = null;
			}

			let loadedChar: CharacterFullRecord | null = localEnv?.record ?? null;
			activeLocalId = localEnv?.localId ?? null;
			activeCloudId = localEnv?.cloudId ?? cloudId;

			if (
				localEnv &&
				localEnv.cloudId &&
				localEnv.syncStatus === 'synced' &&
				authState.isAuthenticated &&
				!serverStatus.offline
			) {
				try {
					const remote = await fetchCharacterById(localEnv.cloudId);
					if (version !== loadVersion) return;
					const remoteUpdatedAt = remote.updated_at ?? null;
					const cachedUpdatedAt = localEnv.cloudUpdatedAt ?? null;
					const remoteTime = Date.parse(remoteUpdatedAt ?? '') || 0;
					const cachedTime = Date.parse(cachedUpdatedAt ?? '') || 0;
					if (remoteUpdatedAt !== cachedUpdatedAt && remoteTime >= cachedTime) {
						localEnv = await characterVault.cacheCloudCharacterLocally(remote);
						if (version !== loadVersion) return;
						loadedChar = localEnv.record;
						activeLocalId = localEnv.localId;
						activeCloudId = localEnv.cloudId;
					}
				} catch {
					// Stay offline-resilient: keep the locally cached copy if cloud fetch fails
				}
			}

			if (!loadedChar) {
				if (!cloudId) {
					loadError = 'Character not found in your browser vault.';
					return;
				}
				if (!authState.isAuthenticated) {
					requiresAuthForCloudOnly = true;
					return;
				}
				loadedChar = await fetchCharacterById(cloudId);
				if (version !== loadVersion) return;
				activeCloudId = loadedChar.id;
				// Mirror owned cloud characters (e.g., existing main/prod heroes) into the local vault
				if (
					loadedChar.can_edit !== false &&
					authState.user?.id &&
					loadedChar.user_id === authState.user.id
				) {
					localEnv = await characterVault.cacheCloudCharacterLocally(loadedChar);
					if (version !== loadVersion) return;
					loadedChar = localEnv.record;
					activeLocalId = localEnv.localId;
					activeCloudId = localEnv.cloudId;
				}
			}

			const enabledSources = extractCharacterSourceIds(loadedChar.data);
			const loadedCampaignId =
				loadedChar.campaigns?.find((c) => c.active)?.campaign_id ??
				loadedChar.campaigns?.[0]?.campaign_id ??
				null;

			const booksPromise = fetchCompendiumBooks()
				.then((loadedBooks) => {
					if (version === loadVersion) {
						books = loadedBooks;
					}
				})
				.catch(() => {
					// Best-effort book names lookup
				});

			const campaignPromise = loadedCampaignId
				? fetchCampaignById(loadedCampaignId)
						.then((campaign) => {
							if (version === loadVersion) {
								campaignSourceIds =
									campaign.sources.length > 0
										? campaign.sources.filter((s) => s.enabled).map((s) => s.book_id)
										: null;
							}
						})
						.catch(() => {
							// Best-effort campaign source lookup when offline or unauthorized
						})
				: Promise.resolve();

			let optionsFailedOffline = false;
			const deferredPromise = fetchCharacterOptionsSection({
				campaign_id: loadedCampaignId,
				sections: 'deferred',
				source_ids: enabledSources
			})
				.then((deferred) => {
					if (version !== loadVersion) return;
					options = {
						...options,
						technicks: deferred.technicks ?? [],
						magick: deferred.magick ?? [],
						performances: deferred.performances ?? [],
						equipage: deferred.equipage ?? [],
						aeons: deferred.aeons ?? []
					};
					deferredLoaded = true;
				})
				.catch((err) => {
					if (version !== loadVersion) return;
					if (isOfflineError(err) || serverStatus.offline) {
						optionsFailedOffline = true;
						catalogsOffline = true;
					}
				});

			const coreOpts = await fetchCharacterOptionsSection({
				campaign_id: loadedCampaignId,
				sections: 'core',
				source_ids: enabledSources
			}).catch((err) => {
				if (isOfflineError(err) || serverStatus.offline) {
					optionsFailedOffline = true;
				}
				return { races: [], classes: [], skills: [] };
			});
			if (version !== loadVersion) return;

			catalogsOffline = optionsFailedOffline;

			const races = coreOpts.races ?? [];
			const classes = coreOpts.classes ?? [];
			const skills = coreOpts.skills ?? [];
			character = loadedChar;
			options = { ...options, races, classes, skills };
			canEdit = localEnv
				? true
				: Boolean(loadedChar.can_edit ?? loadedChar.user_id === authState.user?.id);
			build = extractBuildDataFromRecord(loadedChar, { races, classes });
			void booksPromise;
			void campaignPromise;
			void deferredPromise;
		} catch (err) {
			if (version !== loadVersion) return;
			const msg = err instanceof Error ? err.message : 'Unable to load character sheet.';
			loadError = msg;
			toast.error(msg);
		} finally {
			if (version === loadVersion) {
				loading = false;
			}
		}
	}

	let loadedKey: string | null = null;

	$effect(() => {
		if (!authState.ready) return;
		const params = new URLSearchParams(window.location.search);
		const localId = params.get('local_id');
		const cloudId = params.get('id');
		if (!localId && !cloudId) {
			loadError = 'No character ID specified.';
			loading = false;
			return;
		}
		const key = `${localId ?? ''}|${cloudId ?? ''}|${authState.user?.id ?? ''}`;
		if (key !== loadedKey) {
			loadedKey = key;
			void loadCharacterSheet(localId, cloudId);
		}
	});
</script>

<svelte:head>
	<title>{character?.name ?? 'Character Sheet'} — Last Arc Toolkit</title>
</svelte:head>

{#if !authState.ready || loading}
	<main class="page-container page-main gap-4">
		<Card.Root class="flex items-center justify-center py-20">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	</main>
{:else if requiresAuthForCloudOnly}
	<main class="page-container page-main gap-4">
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Login01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Sign in to view this cloud Character Sheet</Empty.Title>
					<Empty.Description>
						This character is stored in an online account or campaign. Sign in to view it, or return
						to your browser vault.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<div class="flex flex-wrap items-center justify-center gap-2">
						<Button onclick={() => authState.openSheet('sign-in')}>Sign In</Button>
						<Button variant="outline" href={resolve('/characters')}>Back to Characters</Button>
					</div>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	</main>
{:else if !character || !sheet || !build}
	<main class="page-container page-main gap-4">
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={UserIcon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Character Not Found</Empty.Title>
					<Empty.Description>
						{loadError ?? 'The requested character sheet could not be loaded.'}
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<Button href={resolve('/characters')}>Back to Characters</Button>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	</main>
{:else}
	<div class="viewport-shell">
		<!-- Mobile Compact Sticky Header + Pinned Quick-Vitals Strip -->
		<SheetMobileHeader
			{character}
			{sheet}
			{selectedRace}
			{selectedClass}
			{builderQueryString}
			{canEdit}
			{saving}
			{syncLabel}
			isOffline={catalogsOffline || serverStatus.offline}
			{isCloudSynced}
			{breakPenalties}
			{effectiveSpeed}
			{effectiveDefences}
			onInspectRace={() => {
				if (selectedRace) {
					openCompendiumEntry('races', {
						id: selectedRace.id,
						source_id: selectedRace.source_id,
						name: selectedRace.name,
						metadata: selectedRace.metadata,
						traits: selectedRace.traits,
						technicks: selectedRace.technicks
					});
				}
			}}
			onInspectClass={(classId, className) => {
				const targetClass =
					(classId != null ? options.classes.find((c) => c.id === classId) : undefined) ??
					(className ? options.classes.find((c) => c.name === className) : undefined) ??
					selectedClass;
				if (targetClass) {
					openCompendiumEntry('classes', resolveClassCompendiumEntry(targetClass));
				}
			}}
			onOpenSettings={() => (settingsSheetOpen = true)}
			onTriggerFullRest={triggerFullRest}
			onOpenHpSheet={() => (hpSheetOpen = true)}
			onOpenMpSheet={() => (mpSheetOpen = true)}
			onOpenBreakSheet={() => (breakSheetOpen = true)}
			onOpenXpSheet={() => (xpSheetOpen = true)}
			onOpenEquipageTab={() => openEquipageTab('all')}
		/>

		<!-- 12-Column Split-Rail Living Character Sheet -->
		<main class="page-container sheet-main min-w-0 overflow-x-clip">
			{#if catalogsOffline}
				<Alert.Root class="shrink-0">
					<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} />
					<Alert.Title>Offline Local Sheet Mode</Alert.Title>
					<Alert.Description>
						Loaded from your browser vault. Live HP, MP, XP, gold, Break Gauge, and equipment
						changes save directly to local storage while the server is offline.
					</Alert.Description>
				</Alert.Root>
			{/if}

			<div class="split-workspace split-workspace--viewport gap-5">
				<!-- Left 4-Col Desktop Sticky Ledger -->
				<SheetSidebar
					{character}
					{sheet}
					{selectedRace}
					{selectedClass}
					{builderQueryString}
					{canEdit}
					{saving}
					{syncLabel}
					isOffline={catalogsOffline || serverStatus.offline}
					{isCloudSynced}
					{breakPenalties}
					{effectiveSpeed}
					{effectiveDefences}
					onInspectRace={() => {
						if (selectedRace) {
							openCompendiumEntry('races', {
								id: selectedRace.id,
								source_id: selectedRace.source_id,
								name: selectedRace.name,
								metadata: selectedRace.metadata,
								traits: selectedRace.traits,
								technicks: selectedRace.technicks
							});
						}
					}}
					onInspectClass={(classId, className) => {
						const targetClass =
							(classId != null ? options.classes.find((c) => c.id === classId) : undefined) ??
							(className ? options.classes.find((c) => c.name === className) : undefined) ??
							selectedClass;
						if (targetClass) {
							openCompendiumEntry('classes', resolveClassCompendiumEntry(targetClass));
						}
					}}
					onTriggerFullRest={triggerFullRest}
					onOpenSettings={() => (settingsSheetOpen = true)}
					onAdjustHp={adjustHp}
					onTriggerSecondWind={triggerSecondWind}
					onAdjustMp={adjustMp}
					onCycleHeroPoints={cycleHeroPoints}
					onSetBreakGauge={setBreakGauge}
					onOpenHpSheet={() => (hpSheetOpen = true)}
					onOpenMpSheet={() => (mpSheetOpen = true)}
					onOpenBreakSheet={() => (breakSheetOpen = true)}
					onOpenXpSheet={() => (xpSheetOpen = true)}
					onOpenEquipageTab={() => openEquipageTab('all')}
				/>

				<!-- Right 8-Col Play Stage -->
				<section
					aria-label="Character Sheet Workspace"
					class="split-stage-viewport flex min-w-0 flex-col gap-3 lg:col-span-8"
				>
					<!-- Desktop Horizontal Section Tabs -->
					<div
						role="tablist"
						aria-label="Sheet Sections"
						class="hidden shrink-0 flex-wrap items-center gap-1 border-b border-border pb-2.5 lg:flex"
					>
						{#each desktopTabs as tab, idx (tab.id)}
							{@const isSelected = activeDesktopTab === tab.id}
							<button
								type="button"
								role="tab"
								id={`sheet-tab-${tab.id}`}
								aria-selected={isSelected}
								tabindex={isSelected ? 0 : -1}
								onclick={() => (activeSection = tab.id)}
								onkeydown={(e) => handleDesktopTabKeydown(e, idx)}
								class={cn(
									'relative shrink-0 rounded-full px-2.5 py-1.5 text-xs font-semibold whitespace-nowrap transition-colors',
									isSelected
										? 'border border-secondary bg-secondary text-secondary-foreground dark:border-accent dark:bg-secondary'
										: 'border border-transparent text-muted-foreground hover:bg-muted/60 hover:text-foreground'
								)}
							>
								{tab.label}
							</button>
						{/each}
					</div>

					<!-- Mobile Combat Sub-Switcher (Combat vs Extra Actions) -->
					{#if activeSection === 'combat' || activeSection === 'actions'}
						<div
							role="tablist"
							aria-label="Combat Sections"
							class="grid grid-cols-2 gap-1.5 rounded-xl border border-border bg-card p-1 lg:hidden"
						>
							<button
								type="button"
								role="tab"
								aria-selected={activeSection === 'combat'}
								onclick={() => (activeSection = 'combat')}
								class={cn(
									'min-h-10 min-w-0 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors',
									activeSection === 'combat'
										? 'bg-secondary text-secondary-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Combat &amp; Gear
							</button>
							<button
								type="button"
								role="tab"
								aria-selected={activeSection === 'actions'}
								onclick={() => (activeSection = 'actions')}
								class={cn(
									'min-h-10 min-w-0 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors',
									activeSection === 'actions'
										? 'bg-secondary text-secondary-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Extra Actions ({availableSkillActionCount})
							</button>
						</div>
					{/if}

					<!-- Mobile Abilities Sub-Switcher (Features/Talents vs Magick vs Aeons) -->
					{#if activeSection === 'talents_technicks' || activeSection === 'magick' || activeSection === 'aeons'}
						<div
							role="tablist"
							aria-label="Abilities Sections"
							class={cn(
								'grid gap-1.5 rounded-xl border border-border bg-card p-1 lg:hidden',
								showAeonsTab ? 'grid-cols-3' : 'grid-cols-2'
							)}
						>
							<button
								type="button"
								role="tab"
								aria-selected={activeSection === 'talents_technicks'}
								onclick={() => (activeSection = 'talents_technicks')}
								class={cn(
									'min-h-10 min-w-0 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors',
									activeSection === 'talents_technicks'
										? 'bg-secondary text-secondary-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Features ({unlockedClassFeatures.length +
									resolvedTalents.length +
									resolvedTechnicks.length +
									(selectedRace?.traits ?? []).length})
							</button>
							<button
								type="button"
								role="tab"
								aria-selected={activeSection === 'magick'}
								onclick={() => (activeSection = 'magick')}
								class={cn(
									'min-h-10 min-w-0 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors',
									activeSection === 'magick'
										? 'bg-secondary text-secondary-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Magick ({resolvedSpells.length + resolvedPerformances.length})
							</button>
							{#if showAeonsTab}
								<button
									type="button"
									role="tab"
									aria-selected={activeSection === 'aeons'}
									onclick={() => (activeSection = 'aeons')}
									class={cn(
										'min-h-10 min-w-0 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors',
										activeSection === 'aeons'
											? 'bg-secondary text-secondary-foreground'
											: 'text-muted-foreground hover:text-foreground'
									)}
								>
									Aeons ({(sheet.spellbook.aeons ?? []).length})
								</button>
							{/if}
						</div>
					{/if}

					<!-- Active Section Content -->
					<div
						role="tabpanel"
						aria-labelledby={`sheet-tab-${activeDesktopTab}`}
						class="flex min-h-0 min-w-0 flex-1 flex-col gap-3 lg:overflow-hidden"
					>
						{#if activeSection === 'combat' || activeSection === 'skills'}
							<SheetCombatTab
								{sheet}
								{canEdit}
								{saving}
								mobileTab={activeSection === 'skills' ? 'skills' : 'combat'}
								{maxAttributeScore}
								{breakPenalties}
								{dualWieldSummary}
								{canDualWield}
								{dualWieldActive}
								{effectsBySource}
								{toggleableEffects}
								pinnedFeatures={pinnedCombatFeatures}
								{visibleSkills}
								{skillsTrainedOnlyFilter}
								{resolveWeaponAttack}
								{resolveShieldBlock}
								{shieldBlocksThisTurn}
								onToggleDualWield={toggleDualWield}
								onSelectWeaponSkill={(wpnKey, skillName) => {
									weaponSkillOverrides = { ...weaponSkillOverrides, [wpnKey]: skillName };
								}}
								onSelectShieldSkill={(shdKey, skillName) => {
									shieldSkillOverrides = { ...shieldSkillOverrides, [shdKey]: skillName };
								}}
								onUseShieldBlock={() => {
									shieldBlocksThisTurn += 1;
								}}
								onResetShieldBlocks={() => {
									shieldBlocksThisTurn = 0;
								}}
								onToggleSituationalEffect={toggleSituationalEffect}
								onSetFeatureUse={setFeatureUseState}
								onTogglePinFeature={togglePinFeature}
								onSpendFeatureMp={spendFeatureMp}
								onToggleSkillsFilter={(v) => (skillsTrainedOnlyFilter = v)}
								onTriggerSecondWind={triggerSecondWind}
								onCycleHeroPoints={cycleHeroPoints}
								onTriggerFullRest={triggerFullRest}
								onOpenBreakSheet={() => (breakSheetOpen = true)}
								onOpenEquipageTab={openEquipageTab}
								onOpenSkillsTab={() => (activeSection = 'skills')}
								onOpenExtraActions={openExtraActions}
								onInspectEquipage={inspectEquipage}
								onInspectSkill={inspectSkill}
								onUnequipItem={unequipEquipmentItem}
								onDeductItem={requestDeductEquipmentItem}
							/>
						{:else if activeSection === 'actions'}
							<SheetExtraActionsTab
								{sheet}
								actionGroups={availableSkillActionGroups}
								{breakPenalties}
								{effectiveSpeed}
								{activeShieldBlock}
								{canEdit}
								{saving}
								bind:attributeFilter={extraActionsAttributeFilter}
								onInspectSkill={inspectSkill}
								onTriggerSecondWind={triggerSecondWind}
							/>
						{:else if activeSection === 'equipment'}
							<SheetEquipageTab
								{sheet}
								{canEdit}
								{effectsBySource}
								{sourceRestricted}
								{sourceScopeLabel}
								{enabledSourceNames}
								{noSourcesEnabled}
								allowedEquipage={options.equipage}
								equipageCatalogLoaded={deferredLoaded && !catalogsOffline}
								knownSpells={sheet.spellbook.spells}
								knownPerformances={sheet.spellbook.performances}
								bind:activeFilter={equipageFilter}
								onAdjustGold={adjustGold}
								onSetGold={setGold}
								onOpenBuySheet={openBuyEquipmentSheet}
								onInspectEquipage={inspectEquipage}
								onAdjustQuantity={adjustEquipmentQuantity}
								onToggleEquip={toggleEquipItem}
								onRemoveItem={requestRemoveEquipmentItem}
								onUseScrollOrScore={requestUseInventoryScrollOrScore}
								onToggleSituationalEffect={toggleSituationalEffect}
							/>
						{:else if activeSection === 'talents_technicks'}
							<SheetTalentsTechnicksTab
								{sheet}
								classesCatalog={options.classes}
								{selectedClass}
								{resolvedTalents}
								{resolvedTechnicks}
								{selectedRace}
								{effectsBySource}
								{canEdit}
								onInspectTechnick={inspectTechnick}
								onToggleSituationalEffect={toggleSituationalEffect}
								onSelectTalentTree={selectSheetTalentTree}
								onToggleTalent={toggleSheetTalent}
								onSetFeatureUse={setFeatureUseState}
								onResetFeatureUses={resetFeatureUses}
								onTogglePinFeature={togglePinFeature}
								onSpendMp={spendFeatureMp}
							/>
						{:else if activeSection === 'magick'}
							<SheetMagickTab
								{resolvedSpells}
								{resolvedPerformances}
								maxSpellsKnown={sheet.spellbook.max_spells_known}
								maxPerformancesKnown={sheet.spellbook.max_performances_known}
								mpCurrent={sheet.play_state.mp_current}
								{canEdit}
								availableSpells={options.magick}
								availablePerformances={options.performances}
								onInspectMagick={inspectMagick}
								onInspectPerformance={inspectPerformance}
								onLearnSpell={(name) => openLearnDialog('magick', name)}
								onLearnPerformance={(name) => openLearnDialog('performances', name)}
								onSpendMp={spendFeatureMp}
							/>
						{:else if activeSection === 'aeons'}
							<SheetAeonsTab
								{sheet}
								availableAeons={options.aeons ?? []}
								{canEdit}
								onInspectAeon={inspectAeon}
								onToggleBindAeon={toggleBoundAeon}
								onSummonAeon={summonAeon}
								onDismissAeon={dismissAeon}
								onUpdateActiveAeon={updateActiveAeon}
							/>
						{:else if activeSection === 'bio'}
							<SheetBioTab
								bio={sheet.bio}
								bind:notes={build.bio.notes}
								{canEdit}
								onNotesBlur={() => void persistSheetState()}
							/>
						{/if}
					</div>
				</section>
			</div>

			<SheetVitalsDrawers
				{sheet}
				{canEdit}
				{builderQueryString}
				bind:hpSheetOpen
				bind:mpSheetOpen
				bind:breakSheetOpen
				bind:xpSheetOpen
				onAdjustHp={adjustHp}
				onSetExactHp={setExactHp}
				onTriggerSecondWind={triggerSecondWind}
				onResetSecondWind={() => setSecondWindUsed(0)}
				onAdjustMp={adjustMp}
				onSetExactMp={setExactMp}
				onSetBreakGauge={setBreakGauge}
				onAdjustXp={adjustXp}
				onSetExactXp={setExactXp}
			/>

			{#if canEdit}
				<BuyEquipmentSheet
					bind:open={buyEquipmentSheetOpen}
					currentGold={sheet.play_state.gold_current}
					ownedEquipment={sheet.equipment.items}
					initialCategory={buySheetInitialCategory}
					enabledSourceIds={effectiveSourceIds}
					{sourceScopeLabel}
					{enabledSourceNames}
					{bookNameById}
					knownSpells={sheet.spellbook.spells}
					knownPerformances={sheet.spellbook.performances}
					onBuyItem={buyEquipmentItem}
					onGiveItem={giveEquipmentItem}
					onUseScrollOrScore={requestUseCatalogScrollOrScore}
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
					onConfirm={handleConfirmSheetAction}
					onCancel={() => {
						pendingConfirm = null;
					}}
				/>
			{/if}

			<CompendiumEntrySheet
				bind:open={compendiumSheetOpen}
				type={compendiumSheetType}
				entry={compendiumSheetEntry}
				sourceName={compendiumSheetSourceName}
				openPageInNewTab={compendiumSheetType === 'equipage'}
			/>

			<VaultBackupSheet
				bind:open={settingsSheetOpen}
				title="Character Settings"
				{activeLocalId}
				activeCharacterName={character.name}
				campaignId={activeCampaignId}
				showSources={true}
				canEditSources={canEdit}
				{books}
				selectedSourceIds={characterSourceIds}
				{sourceScopeLabel}
				{enabledSourceNames}
				{syncLabel}
				isOffline={catalogsOffline || serverStatus.offline}
				{isCloudSynced}
				campaignSourcesNote={campaignSourceIds !== null
					? 'Campaign is assigned — active sources are intersected with campaign-enabled rulebooks.'
					: null}
				onSourcesChange={canEdit ? handleSourcesChange : undefined}
				onExportSingle={() => void handleExportJson()}
				onVaultChanged={() => {
					void loadCharacterSheet(activeLocalId, activeCloudId);
				}}
			/>
		</main>

		<!-- Mobile Fixed Bottom Navigation Bar (5 Tabs) -->
		<SheetMobileBottomNav {activeSection} onSelectSection={(sec) => (activeSection = sec)} />
	</div>
{/if}
