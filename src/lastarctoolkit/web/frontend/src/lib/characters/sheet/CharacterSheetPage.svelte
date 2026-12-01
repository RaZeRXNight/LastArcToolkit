<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		BREAK_GAUGE_LABELS,
		calculateCharacterSheet,
		extractBuildDataFromRecord,
		formatSignedModifier,
		getBreakGaugePenalties,
		getWeaponAttackSummary,
		parseBulkValue,
		parseCostValue,
		serializeBuildDataToPayload
	} from '#lib/characters/calculator.js';
	import CompendiumEntrySheet, {
		resolveEquipageCompendiumEntry,
		resolveMagickCompendiumEntry,
		resolvePerformanceCompendiumEntry,
		resolveSkillCompendiumEntry,
		resolveTechnickCompendiumEntry
	} from '#lib/characters/CompendiumEntrySheet.svelte';
	import BuyEquipmentSheet from '#lib/characters/sheet/BuyEquipmentSheet.svelte';
	import {
		fetchCharacterById,
		fetchCharacterOptionsSection,
		updateCharacterFullApi,
		type CharacterBuildData,
		type CharacterBuilderOptions,
		type CharacterEquipmentItem,
		type CharacterFullRecord,
		type ComputedSkillEntry,
		type MagickOption,
		type PerformanceOption
	} from '#lib/characters/types.js';
	import type { CompendiumEntry, ElementType, EquipageEntry } from '#lib/compendium/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		Delete02Icon,
		Login01Icon,
		MinusSignIcon,
		PlusSignIcon,
		RefreshIcon,
		Settings02Icon,
		ShoppingBag01Icon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	type SheetSection = 'combat' | 'equipment' | 'talents_technicks' | 'magick' | 'bio';

	let character = $state.raw<CharacterFullRecord | null>(null);
	let options = $state.raw<CharacterBuilderOptions>({
		races: [],
		classes: [],
		skills: [],
		technicks: [],
		magick: [],
		performances: [],
		equipage: []
	});

	let build = $state<CharacterBuildData | null>(null);
	let canEdit = $state(false);

	let loading = $state(true);
	let saving = $state(false);
	let errorMessage = $state<string | null>(null);
	let statusMessage = $state<string | null>(null);

	let skillsTrainedOnlyFilter = $state(false);
	let activeSection = $state<SheetSection>('combat');
	let weaponSkillOverrides = $state<Record<string, string>>({});

	let hpSheetOpen = $state(false);
	let mpSheetOpen = $state(false);
	let breakSheetOpen = $state(false);
	let buyEquipmentSheetOpen = $state(false);
	let customHpAmount = $state<number>(5);
	let customMpAmount = $state<number>(2);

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

	let sheet = $derived(
		build
			? calculateCharacterSheet(build, {
					race: selectedRace,
					cls: selectedClass,
					skillsCatalog: options.skills,
					technicksCatalog: options.technicks
				})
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

	let resolvedTalents = $derived.by(() => {
		if (!sheet || !selectedClass) return [];
		const allTalents = (selectedClass.talent_trees ?? []).flatMap((tree) =>
			tree.talents.map((t) => ({ ...t, treeName: tree.name }))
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

	function resolveWeaponAttack(weapon: {
		name: string;
		category: string;
		size?: string | null;
		damage?: string;
		damage_type?: string;
	}) {
		if (!sheet) {
			return {
				skill_name: '1-Handed',
				attack_mod: 0,
				damage_mod: 0,
				is_light: false,
				must_use_light_skill: false,
				can_be_thrown: false,
				finesse_applied: false,
				allowed_skills: ['1-Handed'],
				skill_options: [{ skill_name: '1-Handed', attack_mod: 0, trained: false }]
			};
		}
		const key = `${weapon.category}:${weapon.name}`;
		return getWeaponAttackSummary(weapon, sheet, weaponSkillOverrides[key]);
	}

	async function persistSheetState() {
		if (!character || !build || !sheet || !canEdit) return;
		saving = true;
		errorMessage = null;
		try {
			const payload = build.is_quick_create
				? {
						data: {
							...(character.data ?? {}),
							equipment: sheet.equipment.items,
							bio: sheet.bio,
							play_state: sheet.play_state
						}
					}
				: serializeBuildDataToPayload(build, sheet);
			const updated = await updateCharacterFullApi(character.id, payload);
			character = updated;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to save character sheet.';
		} finally {
			saving = false;
		}
	}

	function adjustHp(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextHp = Math.min(sheet.stats.max_hp, Math.max(0, sheet.play_state.hp_current + delta));
		build.play_state = {
			...sheet.play_state,
			hp_current: nextHp
		};
		void persistSheetState();
	}

	function setExactHp(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		const nextHp = Math.min(sheet.stats.max_hp, Math.max(0, Math.trunc(value)));
		build.play_state = {
			...sheet.play_state,
			hp_current: nextHp
		};
		void persistSheetState();
	}

	function setSecondWindUsed(used: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(used)) return;
		const clamped = Math.min(sheet.stats.second_wind_uses, Math.max(0, Math.trunc(used)));
		build.play_state = {
			...sheet.play_state,
			second_wind_used: clamped
		};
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
		statusMessage = `Used Second Wind (+${sheet.stats.second_wind_heal} HP).`;
		void persistSheetState();
	}

	function adjustMp(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextMp = Math.min(sheet.stats.max_mp, Math.max(0, sheet.play_state.mp_current + delta));
		build.play_state = {
			...sheet.play_state,
			mp_current: nextMp
		};
		void persistSheetState();
	}

	function setExactMp(value: number) {
		if (!build || !sheet || !canEdit || Number.isNaN(value)) return;
		const nextMp = Math.min(sheet.stats.max_mp, Math.max(0, Math.trunc(value)));
		build.play_state = {
			...sheet.play_state,
			mp_current: nextMp
		};
		void persistSheetState();
	}

	function adjustGold(delta: number) {
		if (!build || !sheet || !canEdit) return;
		const nextGold = Math.max(0, sheet.play_state.gold_current + delta);
		build.play_state = {
			...sheet.play_state,
			gold_current: nextGold
		};
		void persistSheetState();
	}

	function setBreakGauge(step: number) {
		if (!build || !sheet || !canEdit) return;
		build.play_state = {
			...sheet.play_state,
			break_gauge: Math.min(0, Math.max(-5, step))
		};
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
			active_effect_ids: []
		};
		statusMessage = 'Completed a Full Rest: HP, MP, Break Gauge, and Hero Points restored.';
		void persistSheetState();
	}

	function toggleSituationalEffect(effectId: string) {
		if (!build || !sheet || !canEdit) return;
		const current = sheet.play_state.active_effect_ids ?? [];
		const next = current.includes(effectId)
			? current.filter((id) => id !== effectId)
			: [...current, effectId];
		build.play_state = {
			...sheet.play_state,
			active_effect_ids: next
		};
		void persistSheetState();
	}

	function toggleEquipItem(index: number) {
		if (!build || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		const updated = [...build.equipment];
		updated[index] = { ...target, equipped: !target.equipped };
		build.equipment = updated;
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

	function removeEquipmentItem(index: number) {
		if (!build || !sheet || !canEdit) return;
		const target = build.equipment[index];
		if (!target) return;
		preserveCurrentGoldInPlayState();
		build.equipment = build.equipment.filter((_, idx) => idx !== index);
		statusMessage = `Removed ${target.name} from Equipage.`;
		void persistSheetState();
	}

	function readEquipageStringProp(entry: EquipageEntry, key: string): string | undefined {
		const value = entry[key];
		return typeof value === 'string' && value.trim() ? value : undefined;
	}

	function buyEquipmentItem(entry: EquipageEntry) {
		if (!build || !sheet || !canEdit) return;

		// Preserve current gold in play_state so adding equipment never deducts currency.
		preserveCurrentGoldInPlayState();

		const lowName = entry.name.trim().toLowerCase();
		const lowCat = (entry.category ?? '').trim().toLowerCase();
		const existingIdx = build.equipment.findIndex(
			(e) =>
				e.name.trim().toLowerCase() === lowName &&
				(e.category ?? '').trim().toLowerCase() === lowCat
		);

		if (existingIdx >= 0) {
			const updated = [...build.equipment];
			updated[existingIdx] = {
				...updated[existingIdx],
				quantity: updated[existingIdx].quantity + 1
			};
			build.equipment = updated;
		} else {
			const matchedOption = options.equipage.find(
				(e) => e.name.toLowerCase() === lowName && e.category.toLowerCase() === lowCat
			);
			const newItem: CharacterEquipmentItem = {
				id: matchedOption?.id,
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
				damage: readEquipageStringProp(entry, 'damage'),
				damage_type: readEquipageStringProp(entry, 'damage_type'),
				attack_bonus: readEquipageStringProp(entry, 'attack_bonus'),
				size: readEquipageStringProp(entry, 'size'),
				reflex_bonus: readEquipageStringProp(entry, 'reflex_bonus'),
				max_agility_bonus: readEquipageStringProp(entry, 'max_agility_bonus'),
				armour_check_penalty: readEquipageStringProp(entry, 'armour_check_penalty'),
				damage_reduction: readEquipageStringProp(entry, 'damage_reduction'),
				slot: readEquipageStringProp(entry, 'slot'),
				effect: readEquipageStringProp(entry, 'effect')
			};
			build.equipment = [...build.equipment, newItem];
		}

		statusMessage = `Added ${entry.name} to Equipage.`;
		void persistSheetState();
	}

	async function loadCharacterSheet(charId: string) {
		loading = true;
		errorMessage = null;
		try {
			const deferredPromise = fetchCharacterOptionsSection({ sections: 'deferred' })
				.then((deferred) => {
					options = {
						...options,
						technicks: deferred.technicks ?? [],
						magick: deferred.magick ?? [],
						performances: deferred.performances ?? [],
						equipage: deferred.equipage ?? []
					};
				})
				.catch(() => {});

			const [loadedChar, coreOpts] = await Promise.all([
				fetchCharacterById(charId),
				fetchCharacterOptionsSection({ sections: 'core' })
			]);
			const races = coreOpts.races ?? [];
			const classes = coreOpts.classes ?? [];
			const skills = coreOpts.skills ?? [];
			character = loadedChar;
			options = {
				...options,
				races,
				classes,
				skills
			};
			canEdit = Boolean(loadedChar.can_edit ?? loadedChar.user_id === authState.user?.id);
			build = extractBuildDataFromRecord(loadedChar, {
				races,
				classes
			});
			void deferredPromise;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Unable to load character sheet.';
		} finally {
			loading = false;
		}
	}

	let loadedCharId: string | null = null;

	$effect(() => {
		if (!authState.initialized) return;
		if (!authState.isAuthenticated) {
			loading = false;
			return;
		}
		const params = new URLSearchParams(window.location.search);
		const charId = params.get('id');
		if (!charId) {
			errorMessage = 'No character ID specified.';
			loading = false;
			return;
		}
		if (charId !== loadedCharId) {
			loadedCharId = charId;
			void loadCharacterSheet(charId);
		}
	});
</script>

<svelte:head>
	<title>{character?.name ?? 'Character Sheet'} — Last Arc Toolkit</title>
</svelte:head>

<main class="mx-auto flex w-full max-w-7xl flex-col gap-4 px-4 py-4 sm:px-6">
	{#if !authState.initialized || loading}
		<Card.Root class="flex items-center justify-center py-20">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else if !authState.isAuthenticated}
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Login01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Sign in to view Character Sheets</Empty.Title>
					<Empty.Description>
						Sign in with your account to view your character sheets or party members in your
						campaigns.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<Button onclick={() => authState.openSheet('sign-in')}>Sign In</Button>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else if !character || !sheet || !build}
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={UserIcon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Character Not Found</Empty.Title>
					<Empty.Description>
						{errorMessage ?? 'The requested character sheet could not be loaded.'}
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<Button href={resolve('/characters')}>Back to Characters</Button>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else}
		{#if errorMessage}
			<Alert.Root variant="destructive">
				<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
				<Alert.Title>Error</Alert.Title>
				<Alert.Description>{errorMessage}</Alert.Description>
			</Alert.Root>
		{/if}

		{#if statusMessage}
			<Alert.Root>
				<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
				<Alert.Title>{statusMessage}</Alert.Title>
			</Alert.Root>
		{/if}

		<!-- TWO-COLUMN CHARACTER SHEET LAYOUT -->
		<div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[21rem_minmax(0,1fr)]">
			<!-- LEFT SIDEBAR: IDENTITY, VITALS & SECTION NAVIGATION -->
			<aside aria-label="Character Summary & Navigation" class="flex flex-col gap-3.5">
				<!-- CARD 1: CHARACTER IDENTITY & ACTIONS -->
				<Card.Root class="rounded-2xl border-border/80 p-4">
					<div class="flex flex-col gap-3">
						<div class="flex flex-wrap items-center gap-1.5">
							<Badge variant="default" class="rounded-full px-2.5 py-0.5 text-[11px] font-bold">
								Level {sheet.level}
							</Badge>

							{#if character.race_name || sheet.race_name}
								<button
									type="button"
									onclick={() => {
										if (selectedRace) {
											openCompendiumEntry('races', {
												name: selectedRace.name,
												metadata: selectedRace.metadata,
												traits: selectedRace.traits,
												technicks: selectedRace.technicks
											});
										}
									}}
									class="inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground transition-colors hover:bg-muted/80 hover:text-primary"
								>
									{character.race_name ?? sheet.race_name}
								</button>
							{/if}

							{#if character.class_name || sheet.class_name}
								<button
									type="button"
									onclick={() => {
										if (selectedClass) {
											openCompendiumEntry('classes', {
												name: selectedClass.name,
												description: selectedClass.description,
												progression: selectedClass.progression,
												class_skills: selectedClass.class_skills,
												hit_points: selectedClass.hit_points,
												mana_points: selectedClass.mana_points,
												defence_bonuses: selectedClass.defence_bonuses,
												initiative: selectedClass.initiative,
												starting_technicks: selectedClass.starting_technicks,
												bonus_technicks: selectedClass.bonus_technicks,
												talent_trees: selectedClass.talent_trees,
												starting_gold: selectedClass.starting_gold
											});
										}
									}}
									class="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground transition-colors hover:bg-muted/80 hover:text-primary"
								>
									<span>{character.class_name ?? sheet.class_name}</span>
								</button>
							{/if}

							{#if !canEdit}
								<Badge variant="outline" class="rounded-full text-[10px]">Party View</Badge>
							{/if}
						</div>

						<div class="flex flex-col gap-1">
							<h1 class="font-serif text-3xl font-bold tracking-tight text-foreground">
								{character.name}
							</h1>

							<p class="font-mono text-xs text-muted-foreground">
								{sheet.stats.size} ·
								<span
									class={cn(
										(breakPenalties.half_speed || breakPenalties.is_broken) &&
											'font-bold text-destructive'
									)}
									title={breakPenalties.is_broken
										? `Base ${sheet.stats.speed} sq (Broken: Helpless)`
										: breakPenalties.half_speed
											? `Base ${sheet.stats.speed} sq (Halved by Break Gauge ${breakPenalties.step})`
											: undefined}
								>
									{effectiveSpeed} sq
								</span>
								· Init 1{sheet.stats.init_die}
								{#if sheet.stats.special_senses && sheet.stats.special_senses !== 'None'}
									· {sheet.stats.special_senses}
								{/if}
							</p>

							{#if breakPenalties.is_broken || breakPenalties.single_action_only || breakPenalties.half_speed}
								<div class="flex flex-wrap items-center gap-1 pt-0.5">
									{#if breakPenalties.is_broken}
										<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
											Broken · Helpless
										</Badge>
									{:else}
										{#if breakPenalties.half_speed}
											<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
												Half Speed
											</Badge>
										{/if}
										{#if breakPenalties.single_action_only}
											<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
												Single Action Only
											</Badge>
										{/if}
									{/if}
								</div>
							{/if}

							<div class="text-xs leading-relaxed text-muted-foreground">
								{#if sheet.bio.ethos}
									<span>
										Ethos: <strong class="font-semibold text-foreground">{sheet.bio.ethos}</strong>
									</span>
								{/if}
								{#if sheet.bio.ethos && sheet.bio.languages.length > 0}
									<span> · </span>
								{/if}
								{#if sheet.bio.languages.length > 0}
									<span>
										Languages: <strong class="font-semibold text-foreground"
											>{sheet.bio.languages.join(', ')}</strong
										>
									</span>
								{/if}
								{#each character.campaigns ?? [] as camp (camp.campaign_id)}
									<span> · </span>
									<a
										href={resolve(`/campaigns?id=${encodeURIComponent(camp.campaign_id)}`)}
										class="font-semibold text-primary hover:underline"
									>
										{camp.name ?? 'Campaign'}
									</a>
								{/each}
							</div>
						</div>

						<div class="flex flex-col gap-2 pt-1">
							{#if canEdit}
								<Button
									variant="default"
									size="sm"
									class="w-full justify-center rounded-xl font-semibold"
									href={resolve(`/characters/builder?id=${encodeURIComponent(character.id)}`)}
								>
									<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
									<span>Edit in Builder</span>
								</Button>
							{/if}

							<div class={cn('grid gap-2', canEdit ? 'grid-cols-2' : 'grid-cols-1')}>
								<Button
									variant="outline"
									size="sm"
									class="w-full justify-center rounded-xl"
									href={resolve('/characters')}
								>
									<span>All Characters</span>
								</Button>

								{#if canEdit}
									<Button
										variant="secondary"
										size="sm"
										class="w-full justify-center rounded-xl"
										disabled={saving}
										onclick={triggerFullRest}
									>
										<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
										<span>Full Rest</span>
									</Button>
								{/if}
							</div>
						</div>
					</div>
				</Card.Root>

				<!-- CARD 2: VITALS (HP & MANA) + DEFENCES, DR, HERO POINTS & BREAK GAUGE -->
				<Card.Root class="rounded-2xl border-border/80 p-4">
					<div class="flex flex-col gap-3.5">
						<!-- Hit Points -->
						<div class="flex flex-col gap-1.5">
							<div class="flex items-center justify-between gap-2">
								<button
									type="button"
									onclick={() => (hpSheetOpen = true)}
									class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
								>
									Hit Points
								</button>

								<div class="flex items-center gap-1.5">
									{#if canEdit}
										<div class="flex items-center gap-0.5">
											{#each [-5, -1, 1, 5] as delta (delta)}
												<button
													type="button"
													onclick={() => adjustHp(delta)}
													class="rounded border border-border/60 bg-muted/30 px-1 py-0.5 font-mono text-[10px] font-semibold text-muted-foreground transition-colors hover:border-primary/60 hover:text-foreground"
												>
													{delta > 0 ? `+${delta}` : delta}
												</button>
											{/each}
										</div>
									{/if}
									<button
										type="button"
										onclick={() => (hpSheetOpen = true)}
										class="font-mono text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
										title="Open Hit Points & Second Wind details"
									>
										{sheet.play_state.hp_current} / {sheet.stats.max_hp}
									</button>
								</div>
							</div>

							<button
								type="button"
								onclick={() => (hpSheetOpen = true)}
								aria-label="Open Hit Points sheet"
								class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
							>
								<div
									class="h-full rounded-full bg-primary transition-all"
									style:width={`${Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))}%`}
								></div>
							</button>
						</div>

						<!-- Mana Points -->
						<div class="flex flex-col gap-1.5">
							<div class="flex items-center justify-between gap-2">
								<button
									type="button"
									onclick={() => (mpSheetOpen = true)}
									class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
								>
									Mana Points
								</button>

								<div class="flex items-center gap-1.5">
									{#if canEdit}
										<div class="flex items-center gap-0.5">
											{#each [-5, -1, 1, 5] as delta (delta)}
												<button
													type="button"
													onclick={() => adjustMp(delta)}
													class="rounded border border-border/60 bg-muted/30 px-1 py-0.5 font-mono text-[10px] font-semibold text-muted-foreground transition-colors hover:border-primary/60 hover:text-foreground"
												>
													{delta > 0 ? `+${delta}` : delta}
												</button>
											{/each}
										</div>
									{/if}
									<button
										type="button"
										onclick={() => (mpSheetOpen = true)}
										class="font-mono text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
										title="Open Mana Points details"
									>
										{sheet.play_state.mp_current} / {sheet.stats.max_mp}
									</button>
								</div>
							</div>

							<button
								type="button"
								onclick={() => (mpSheetOpen = true)}
								aria-label="Open Mana Points sheet"
								class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
							>
								<div
									class="h-full rounded-full bg-teal-500 transition-all"
									style:width={`${sheet.stats.max_mp > 0 ? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100)) : 0}%`}
								></div>
							</button>
						</div>

						<Separator />

						<!-- Compact Defences, DR, Hero Points & Break Gauge Row -->
						<div class="grid grid-cols-6 gap-1 text-center">
							<div
								class="flex flex-col items-center"
								title={breakPenalties.defence_penalty < 0
									? `Base Reflex ${sheet.stats.defences.ref} (${breakPenalties.defence_penalty} Break Gauge)`
									: `Reflex ${sheet.stats.defences.ref}`}
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Ref
								</span>
								<span
									class={cn(
										'font-mono text-sm font-bold',
										breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
									)}
								>
									{effectiveDefences.ref}
								</span>
							</div>

							<div
								class="flex flex-col items-center"
								title={breakPenalties.defence_penalty < 0
									? `Base Fortitude ${sheet.stats.defences.fort} (${breakPenalties.defence_penalty} Break Gauge)`
									: `Fortitude ${sheet.stats.defences.fort}`}
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Fort
								</span>
								<span
									class={cn(
										'font-mono text-sm font-bold',
										breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
									)}
								>
									{effectiveDefences.fort}
								</span>
							</div>

							<div
								class="flex flex-col items-center"
								title={breakPenalties.defence_penalty < 0
									? `Base Will ${sheet.stats.defences.will} (${breakPenalties.defence_penalty} Break Gauge)`
									: `Will ${sheet.stats.defences.will}`}
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Will
								</span>
								<span
									class={cn(
										'font-mono text-sm font-bold',
										breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
									)}
								>
									{effectiveDefences.will}
								</span>
							</div>

							<div class="flex flex-col items-center">
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									DR
								</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.damage_reduction}
								</span>
							</div>

							<button
								type="button"
								disabled={!canEdit}
								onclick={cycleHeroPoints}
								title={canEdit ? 'Click to spend or restore Hero Points' : 'Daily Hero Points'}
								class={cn(
									'flex flex-col items-center rounded-lg transition-colors',
									canEdit ? 'hover:bg-muted/40' : 'cursor-default'
								)}
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Hero
								</span>
								<span class="font-mono text-sm font-bold text-primary">
									{sheet.play_state.hero_points_current}/{sheet.stats.hero_points_max}
								</span>
							</button>

							<button
								type="button"
								onclick={() => (breakSheetOpen = true)}
								title={`Break Threshold ${sheet.stats.break_threshold} — Click to open Break Gauge Track`}
								class="flex flex-col items-center rounded-lg transition-colors hover:bg-muted/40"
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Break
								</span>
								<span
									class={cn(
										'font-mono text-sm font-bold underline decoration-primary/40 underline-offset-2',
										sheet.play_state.break_gauge <= -3
											? 'text-destructive'
											: sheet.play_state.break_gauge < 0
												? 'text-primary'
												: 'text-foreground'
									)}
								>
									{sheet.play_state.break_gauge}
								</span>
							</button>
						</div>

						{#if breakPenalties.step < 0}
							<button
								type="button"
								onclick={() => (breakSheetOpen = true)}
								class="rounded-lg border border-destructive/40 bg-destructive/10 px-2.5 py-1.5 text-left font-mono text-[10px] leading-snug text-destructive transition-colors hover:bg-destructive/15"
							>
								<strong>{breakPenalties.label}:</strong>
								{breakPenalties.effect}
							</button>
						{/if}
					</div>
				</Card.Root>

				<!-- CARD 3: VERTICAL SECTION NAVIGATION -->
				<Card.Root class="rounded-2xl border-border/80 p-2">
					<nav aria-label="Character Sheet Sections" class="flex flex-col gap-1">
						{#each [{ id: 'combat' as const, label: 'Combat, Attributes & Skills' }, { id: 'equipment' as const, label: `Equipage (${sheet.equipment.items.length})` }, { id: 'talents_technicks' as const, label: `Talents & Technicks (${resolvedTalents.length + resolvedTechnicks.length})` }, { id: 'magick' as const, label: `Magick & Performances (${resolvedSpells.length + resolvedPerformances.length})` }, { id: 'bio' as const, label: 'Bio & Notes' }] as navItem (navItem.id)}
							{@const isActive = activeSection === navItem.id}
							<button
								type="button"
								onclick={() => (activeSection = navItem.id)}
								class={cn(
									'flex w-full items-center rounded-xl px-3.5 py-2.5 text-left text-xs font-semibold transition-colors',
									isActive
										? 'border-l-2 border-primary bg-muted/60 font-bold text-foreground'
										: 'text-muted-foreground hover:bg-muted/30 hover:text-foreground'
								)}
							>
								<span>{navItem.label}</span>
							</button>
						{/each}
					</nav>
				</Card.Root>
			</aside>

			<!-- RIGHT WORKSPACE COLUMN -->
			<section
				aria-label="Character Sheet Workspace"
				class={cn(
					'flex min-w-0 flex-col gap-3.5',
					activeSection === 'combat' && 'lg:h-[calc(100dvh-var(--nav-height)-2rem)] lg:min-h-144'
				)}
			>
				{#if activeSection === 'combat'}
					<!-- SECTION 1: CORE ATTRIBUTES (Compact 3x2 Horizontal Cards) -->
					<div class="flex shrink-0 flex-col gap-2">
						<h2 class="font-serif text-lg font-bold text-foreground">Core Attributes</h2>

						<div class="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
							{#each ATTRIBUTES as attrKey (attrKey)}
								{@const d = sheet.attributes_detail[attrKey]}
								{@const isPeak = d.final === maxAttributeScore && d.final > 10}
								<div
									class={cn(
										'flex items-center justify-between rounded-2xl border bg-card/80 px-3.5 py-2.5 transition-colors',
										isPeak ? 'border-accent/70' : 'border-border/80'
									)}
								>
									<div class="flex flex-col">
										<span
											class={cn(
												'font-mono text-xs font-bold uppercase',
												isPeak ? 'text-accent' : 'text-muted-foreground'
											)}
										>
											{ATTRIBUTE_ABBR[attrKey]}
										</span>
										<span class="font-mono text-[10px] text-muted-foreground">
											Cap {d.cap}
										</span>
									</div>

									<div class="flex items-center gap-1.5">
										<span class="font-mono text-xl font-bold text-foreground">
											{d.final}
										</span>
										<Badge
											variant={d.modifier >= 0 ? 'default' : 'secondary'}
											class="rounded-full px-2 py-0.5 font-mono text-[11px] font-bold"
										>
											{formatSignedModifier(d.modifier)}
										</Badge>
									</div>
								</div>
							{/each}
						</div>
					</div>

					<!-- SECTION 2: PRIMARY ATTACK & EQUIPPED DEFENCE (Fixed height & scrollable) -->
					<div class="flex shrink-0 flex-col gap-2">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="font-serif text-lg font-bold text-foreground">
								Primary Attack &amp; Equipped Defence
							</h2>
							<button
								type="button"
								onclick={() => (breakSheetOpen = true)}
								class="font-mono text-xs text-muted-foreground hover:text-primary"
							>
								Break Threshold: <strong class="text-foreground"
									>{sheet.stats.break_threshold}</strong
								>
								· Break Step:
								<strong
									class={cn(
										breakPenalties.step <= -3
											? 'text-destructive'
											: breakPenalties.step < 0
												? 'text-primary'
												: 'text-foreground'
									)}
								>
									{breakPenalties.step === 0
										? '0 (OK)'
										: `${breakPenalties.step} (${breakPenalties.roll_penalty} rolls/def)`}
								</strong>
							</button>
						</div>

						{#if toggleableEffects.length > 0}
							<div
								class="flex flex-wrap items-center gap-1.5 rounded-xl border border-border/70 bg-muted/20 px-3 py-2"
							>
								<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
									Situational Effects:
								</span>
								{#each toggleableEffects as eff (eff.id)}
									<button
										type="button"
										disabled={!canEdit}
										onclick={() => toggleSituationalEffect(eff.id)}
										title={canEdit
											? `${eff.source_name}: click to ${eff.active ? 'deactivate' : 'activate'}`
											: `${eff.source_name} (${eff.active ? 'Active' : 'Inactive'})`}
										class={cn(
											'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold transition-colors',
											eff.active
												? 'border-primary bg-primary text-primary-foreground'
												: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground',
											!canEdit && 'cursor-default opacity-80'
										)}
									>
										<span>{eff.source_name}: {eff.label}</span>
									</button>
								{/each}
							</div>
						{/if}

						<div class="flex h-52 flex-col gap-2.5 overflow-y-auto pr-1">
							{#if sheet.equipment.equipped_weapons.length === 0 && !sheet.equipment.equipped_armour && !sheet.equipment.equipped_shield}
								<Card.Root class="flex h-full items-center justify-center rounded-2xl p-4">
									<Empty.Root>
										<Empty.Header>
											<Empty.Title>No weapons or armour equipped</Empty.Title>
											<Empty.Description>
												Equip weapons, armour, or shields from Equipage to view active attack rolls
												and defences here.
											</Empty.Description>
										</Empty.Header>
										<Empty.Content>
											<Button
												variant="outline"
												size="sm"
												onclick={() => (activeSection = 'equipment')}
											>
												Open Equipage ({sheet.equipment.items.length})
											</Button>
										</Empty.Content>
									</Empty.Root>
								</Card.Root>
							{:else}
								<!-- Equipped Weapons -->
								{#each sheet.equipment.equipped_weapons as wpn (`wpn-${wpn.category}-${wpn.name}`)}
									{@const wpnKey = `${wpn.category}:${wpn.name}`}
									{@const atk = resolveWeaponAttack(wpn)}
									{@const effectiveAtkMod = atk.attack_mod + breakPenalties.roll_penalty}
									<div
										class="flex shrink-0 flex-col gap-2 rounded-2xl border border-primary/50 bg-card/80 p-4"
									>
										<div class="flex flex-wrap items-center justify-between gap-2">
											<button
												type="button"
												onclick={() => inspectEquipage(wpn)}
												class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{wpn.name}
											</button>
											<Badge
												variant={breakPenalties.roll_penalty < 0 ? 'destructive' : 'default'}
												class="rounded-full px-3 py-0.5 font-mono text-xs font-bold"
												title={breakPenalties.roll_penalty < 0
													? `Base ${formatSignedModifier(atk.attack_mod)} (${breakPenalties.roll_penalty} Break Gauge)`
													: undefined}
											>
												{atk.skill_name}
												{formatSignedModifier(effectiveAtkMod)}
											</Badge>
										</div>

										<div class="font-mono text-xs text-muted-foreground">
											<span>
												Damage: <strong class="text-foreground"
													>{wpn.damage ?? '1d6'}{atk.damage_mod !== 0
														? ` ${formatSignedModifier(atk.damage_mod)}`
														: ''}</strong
												>
											</span>
											{#if wpn.damage_type}
												<span> · {wpn.damage_type}</span>
											{/if}
										</div>

										{#if atk.is_light || atk.can_be_thrown || atk.finesse_applied || (atk.applied_weapon_effects?.length ?? 0) > 0 || atk.skill_options.length > 1}
											<div class="flex flex-wrap items-center justify-between gap-2 pt-0.5">
												<div class="flex flex-wrap items-center gap-1.5">
													{#if atk.is_light}
														<Badge
															variant="secondary"
															class="rounded-md px-2 py-0.5 font-mono text-[10px]"
														>
															Light · 1/10 Bulk
														</Badge>
													{/if}
													{#if atk.can_be_thrown}
														<Badge variant="outline" class="rounded-md px-2 py-0.5 text-[10px]">
															Thrown
														</Badge>
													{/if}
													{#if atk.finesse_applied}
														<Badge variant="default" class="rounded-md px-2 py-0.5 text-[10px]">
															Weapon Finesse
														</Badge>
													{/if}
													{#each atk.applied_weapon_effects ?? [] as effLabel (effLabel)}
														<Badge
															variant="default"
															class="rounded-md px-2 py-0.5 font-mono text-[10px]"
														>
															{effLabel}
														</Badge>
													{/each}
												</div>

												{#if atk.skill_options.length > 1}
													<div class="flex items-center gap-1">
														{#each atk.skill_options as opt (opt.skill_name)}
															{@const effectiveOptMod =
																opt.attack_mod + breakPenalties.roll_penalty}
															<button
																type="button"
																onclick={() => {
																	weaponSkillOverrides = {
																		...weaponSkillOverrides,
																		[wpnKey]: opt.skill_name
																	};
																}}
																class={cn(
																	'rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold transition-colors',
																	atk.skill_name === opt.skill_name
																		? breakPenalties.roll_penalty < 0
																			? 'border-destructive bg-destructive text-destructive-foreground'
																			: 'border-primary bg-primary text-primary-foreground'
																		: 'border-border bg-background text-muted-foreground hover:text-foreground'
																)}
															>
																{opt.skill_name}
																{formatSignedModifier(effectiveOptMod)}
															</button>
														{/each}
													</div>
												{/if}
											</div>
										{/if}
									</div>
								{/each}

								<!-- Equipped Armour -->
								{#if sheet.equipment.equipped_armour}
									{@const arm = sheet.equipment.equipped_armour}
									<div
										class="flex shrink-0 flex-col gap-1.5 rounded-2xl border border-border/80 bg-card/80 p-4"
									>
										<div class="flex flex-wrap items-center justify-between gap-2">
											<button
												type="button"
												onclick={() => inspectEquipage(arm)}
												class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{arm.name}
											</button>
											<Badge
												variant="default"
												class="rounded-full px-2.5 py-0.5 text-[11px] font-bold"
											>
												Equipped
											</Badge>
										</div>

										{#if arm.description}
											<p class="line-clamp-2 text-xs leading-snug text-muted-foreground">
												{arm.description}
											</p>
										{/if}

										<div class="font-mono text-xs text-accent">
											<span>{arm.category}</span>
											<span> · DR {sheet.stats.damage_reduction}</span>
											{#if arm.reflex_bonus}
												<span> · +{arm.reflex_bonus} Reflex</span>
											{/if}
											<span> · Break Threshold {sheet.stats.break_threshold}</span>
										</div>
									</div>
								{/if}

								<!-- Equipped Shield -->
								{#if sheet.equipment.equipped_shield}
									{@const shd = sheet.equipment.equipped_shield}
									<div
										class="flex shrink-0 flex-col gap-1.5 rounded-2xl border border-border/80 bg-card/80 p-4"
									>
										<div class="flex flex-wrap items-center justify-between gap-2">
											<button
												type="button"
												onclick={() => inspectEquipage(shd)}
												class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{shd.name}
											</button>
											<Badge
												variant="default"
												class="rounded-full px-2.5 py-0.5 text-[11px] font-bold"
											>
												Equipped
											</Badge>
										</div>

										{#if shd.description}
											<p class="line-clamp-2 text-xs leading-snug text-muted-foreground">
												{shd.description}
											</p>
										{/if}

										<div class="font-mono text-xs text-accent">
											<span>{shd.category}</span>
											{#if shd.reflex_bonus}
												<span> · +{shd.reflex_bonus} Reflex</span>
											{/if}
										</div>
									</div>
								{/if}
							{/if}
						</div>
					</div>

					<!-- SECTION 3: SKILLS & PROFICIENCIES (Fills remaining height & scrolls) -->
					<Card.Root
						class="flex min-h-48 flex-1 flex-col overflow-hidden rounded-2xl border-border/80 py-3"
					>
						<Card.Header class="shrink-0 px-4 py-0 pb-2">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<div class="flex flex-wrap items-baseline gap-2">
									<Card.Title class="font-serif text-lg font-bold">
										Skills &amp; Proficiencies
									</Card.Title>
									<span class="text-xs text-muted-foreground">
										Trained: {sheet.skills.slots_used}/{sheet.skills.slots_total}
										{#if sheet.equipment.effective_acp > 0}
											· ACP -{sheet.equipment.effective_acp}
										{/if}
										{#if breakPenalties.roll_penalty < 0}
											· <strong class="font-mono text-destructive"
												>Break {breakPenalties.roll_penalty}</strong
											>
										{/if}
									</span>
								</div>
								<Toggle
									variant="outline"
									size="sm"
									pressed={skillsTrainedOnlyFilter}
									onPressedChange={(v) => (skillsTrainedOnlyFilter = v)}
								>
									<span class="text-xs">
										{skillsTrainedOnlyFilter ? 'Trained Only' : 'All (27)'}
									</span>
								</Toggle>
							</div>
						</Card.Header>

						<Card.Content class="min-h-0 flex-1 overflow-hidden px-4 py-0">
							<div
								class="grid h-full max-h-96 grid-cols-1 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:max-h-none"
							>
								{#each visibleSkills as sk (sk.name)}
									{@const effectiveSkillMod = sk.modifier + breakPenalties.roll_penalty}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-xl border px-3 py-1.5 text-xs',
											sk.trained
												? 'border-primary/50 bg-primary/10 font-medium'
												: 'border-border/60 bg-background/50'
										)}
										title={breakPenalties.roll_penalty < 0
											? `Base ${formatSignedModifier(sk.modifier)} (${breakPenalties.roll_penalty} Break Gauge)`
											: undefined}
									>
										<div class="flex min-w-0 flex-wrap items-center gap-1.5">
											<button
												type="button"
												onclick={() => inspectSkill(sk)}
												class="text-left font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{sk.name}
											</button>
											<span class="font-mono text-[10px] text-muted-foreground">
												({sk.attribute})
											</span>
											{#if sk.trained}
												<Badge variant="default" class="h-4 px-1.5 text-[9px]">Trained</Badge>
											{/if}
											{#if sk.focused}
												<Badge variant="secondary" class="h-4 px-1.5 text-[9px]">Focus +5</Badge>
											{/if}
											{#if !sk.can_use}
												<Badge variant="outline" class="h-4 px-1.5 text-[9px]">Trained Only</Badge>
											{/if}
										</div>

										<span
											class={cn(
												'font-mono text-sm font-bold',
												!sk.can_use
													? 'text-muted-foreground/50'
													: breakPenalties.roll_penalty < 0
														? 'text-destructive'
														: 'text-foreground'
											)}
										>
											{formatSignedModifier(effectiveSkillMod)}
										</span>
									</div>
								{/each}
							</div>
						</Card.Content>
					</Card.Root>
				{:else if activeSection === 'equipment'}
					<!-- EQUIPAGE SECTION (Includes Gold & Carrying Capacity) -->
					<Card.Root class="rounded-2xl border-border/80">
						<Card.Header class="pb-3">
							<div class="flex flex-wrap items-center justify-between gap-3">
								<div>
									<Card.Title class="font-serif text-xl font-bold">
										Equipage ({sheet.equipment.items.length})
									</Card.Title>
									<Card.Description class="text-xs">
										Carrying Capacity (Bulk):
										<strong class="font-mono text-foreground"
											>{sheet.equipment.bulk_total} / {sheet.equipment.bulk_limit}</strong
										>
									</Card.Description>
								</div>

								<!-- Gold & Buy Equipment in Equipage Tab -->
								<div class="flex flex-wrap items-center gap-2">
									<div
										class="flex items-center gap-1.5 rounded-xl border border-border bg-muted/25 px-3 py-1.5 text-xs"
									>
										<span class="font-semibold text-muted-foreground">Gold:</span>
										{#if canEdit}
											<Button
												type="button"
												variant="outline"
												size="icon-xs"
												onclick={() => adjustGold(-10)}
												aria-label="Subtract 10 gold"
											>
												<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
											</Button>
											<Input
												type="number"
												min="0"
												value={sheet.play_state.gold_current}
												onchange={(e) => {
													const val = Number.parseInt(
														(e.currentTarget as HTMLInputElement).value,
														10
													);
													if (!Number.isNaN(val) && build && sheet) {
														build.play_state = {
															...sheet.play_state,
															gold_current: Math.max(0, val)
														};
														void persistSheetState();
													}
												}}
												class="h-7 w-24 font-mono text-xs font-bold"
												aria-label="Current gold pieces"
											/>
											<Button
												type="button"
												variant="outline"
												size="icon-xs"
												onclick={() => adjustGold(10)}
												aria-label="Add 10 gold"
											>
												<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
											</Button>
											<span class="font-mono text-xs text-muted-foreground">gp</span>
										{:else}
											<strong class="font-mono text-sm text-foreground">
												{sheet.play_state.gold_current} gp
											</strong>
										{/if}
									</div>

									{#if canEdit}
										<Button
											type="button"
											variant="default"
											size="sm"
											onclick={() => (buyEquipmentSheetOpen = true)}
										>
											<HugeiconsIcon
												icon={ShoppingBag01Icon}
												strokeWidth={2}
												data-icon="inline-start"
											/>
											<span>Buy Equipment</span>
										</Button>
									{/if}
								</div>
							</div>
						</Card.Header>

						<Card.Content>
							<div
								class="flex max-h-[calc(100dvh-var(--nav-height)-11rem)] min-h-80 flex-col gap-3 overflow-y-auto pr-1"
							>
								{#if sheet.equipment.items.length === 0}
									<Empty.Root class="py-12">
										<Empty.Header>
											<Empty.Title>No equipment recorded</Empty.Title>
											<Empty.Description>
												Buy equipment from the compendium or open the Character Builder (Step 9) to
												add weapons, armour, and gear.
											</Empty.Description>
										</Empty.Header>
										{#if canEdit}
											<Empty.Content>
												<Button
													type="button"
													variant="default"
													size="sm"
													onclick={() => (buyEquipmentSheetOpen = true)}
												>
													<HugeiconsIcon
														icon={ShoppingBag01Icon}
														strokeWidth={2}
														data-icon="inline-start"
													/>
													<span>Buy Equipment</span>
												</Button>
											</Empty.Content>
										{/if}
									</Empty.Root>
								{:else}
									{#each sheet.equipment.items as item, idx (`sheet-eq-${item.category}-${item.name}`)}
										<div
											class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/20 p-3.5"
										>
											<div class="flex min-w-0 flex-1 flex-col gap-1">
												<div class="flex flex-wrap items-center gap-1.5">
													<button
														type="button"
														onclick={() => inspectEquipage(item)}
														class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{item.name}
														{item.quantity > 1 ? `×${item.quantity}` : ''}
													</button>
													<Badge variant="outline" class="text-[10px]">{item.category}</Badge>
													{#if item.equipped}
														<Badge variant="default" class="text-[10px]">Equipped</Badge>
													{/if}
												</div>
												{#if item.description}
													<p class="text-xs text-muted-foreground">{item.description}</p>
												{/if}
											</div>

											{#if canEdit}
												<div class="flex shrink-0 items-center gap-1.5">
													<div
														class="flex items-center gap-1 rounded-lg border border-border bg-background/60 px-1 py-0.5"
													>
														<Button
															type="button"
															variant="ghost"
															size="icon-xs"
															disabled={item.quantity <= 1}
															onclick={() => adjustEquipmentQuantity(idx, -1)}
															aria-label={`Decrease quantity of ${item.name}`}
														>
															<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
														</Button>
														<span
															class="min-w-5 text-center font-mono text-xs font-semibold text-foreground"
														>
															{item.quantity}
														</span>
														<Button
															type="button"
															variant="ghost"
															size="icon-xs"
															onclick={() => adjustEquipmentQuantity(idx, 1)}
															aria-label={`Increase quantity of ${item.name}`}
														>
															<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
														</Button>
													</div>

													<Button
														type="button"
														variant={item.equipped ? 'secondary' : 'outline'}
														size="xs"
														onclick={() => toggleEquipItem(idx)}
													>
														{item.equipped ? 'Unequip' : 'Equip'}
													</Button>

													<Button
														type="button"
														variant="ghost"
														size="icon-xs"
														class="text-muted-foreground hover:text-destructive"
														onclick={() => removeEquipmentItem(idx)}
														aria-label={`Remove ${item.name}`}
													>
														<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
													</Button>
												</div>
											{/if}
										</div>
									{/each}
								{/if}
							</div>
						</Card.Content>
					</Card.Root>
				{:else if activeSection === 'talents_technicks'}
					<!-- TALENTS, TECHNICKS & RACIAL TRAITS SECTION -->
					<Card.Root class="rounded-2xl border-border/80">
						<Card.Header class="pb-3">
							<Card.Title class="font-serif text-xl font-bold">
								Talents, Technicks &amp; Racial Traits
							</Card.Title>
							<Card.Description class="text-xs">
								{resolvedTalents.length} Class Talents · {resolvedTechnicks.length} Technicks · {(
									selectedRace?.traits ?? []
								).length} Racial Traits
							</Card.Description>
						</Card.Header>

						<Card.Content>
							<div
								class="flex max-h-[calc(100dvh-var(--nav-height)-11rem)] min-h-80 flex-col gap-5 overflow-y-auto pr-1"
							>
								<!-- Class Talents -->
								<div class="flex flex-col gap-2">
									<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
										Selected Class Talents ({resolvedTalents.length})
									</span>
									{#if resolvedTalents.length === 0}
										<p class="text-xs text-muted-foreground">No class talents selected.</p>
									{:else}
										<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
											{#each resolvedTalents as tal (tal.name)}
												{@const talEffects =
													effectsBySource[`talent:${tal.name.toLowerCase()}`] ?? []}
												<div
													class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-3"
												>
													<div class="flex items-center justify-between gap-2">
														<span class="text-sm font-bold text-foreground">{tal.name}</span>
														<Badge variant="secondary" class="text-[10px]">
															{tal.treeName} Tree
														</Badge>
													</div>
													{#if talEffects.length > 0}
														<div class="flex flex-wrap items-center gap-1 pt-0.5">
															{#each talEffects as eff (eff.id)}
																{#if eff.toggleable && canEdit}
																	<button
																		type="button"
																		onclick={() => toggleSituationalEffect(eff.id)}
																		title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
																		class={cn(
																			'inline-flex h-4 items-center rounded-full border px-1.5 font-mono text-[10px] font-semibold transition-colors',
																			eff.active
																				? 'border-primary bg-primary text-primary-foreground'
																				: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
																		)}
																	>
																		{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
																	</button>
																{:else}
																	<Badge
																		variant={eff.active ? 'default' : 'outline'}
																		class="h-4 px-1.5 font-mono text-[10px]"
																		title={eff.condition ?? 'Applied to character sheet'}
																	>
																		{eff.active ? eff.label : `Situational: ${eff.label}`}
																	</Badge>
																{/if}
															{/each}
														</div>
													{/if}
													{#if tal.description}
														<p class="text-xs leading-relaxed text-muted-foreground">
															{tal.description}
														</p>
													{/if}
												</div>
											{/each}
										</div>
									{/if}
								</div>

								<Separator />

								<!-- Technicks -->
								<div class="flex flex-col gap-2">
									<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
										Technicks ({resolvedTechnicks.length})
									</span>
									<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
										{#each resolvedTechnicks as tech (tech.name)}
											{@const techEffects =
												effectsBySource[`technick:${tech.name.toLowerCase()}`] ?? []}
											<div
												class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-3"
											>
												<div class="flex items-center justify-between gap-2">
													<button
														type="button"
														onclick={() => inspectTechnick(tech)}
														class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{tech.name}
														{tech.count > 1 ? `(×${tech.count})` : ''}
													</button>
													<Badge
														variant={tech.isStarting ? 'outline' : 'secondary'}
														class="text-[10px]"
													>
														{tech.isStarting ? 'Starting' : 'Selected'}
													</Badge>
												</div>
												{#if techEffects.length > 0}
													<div class="flex flex-wrap items-center gap-1 pt-0.5">
														{#each techEffects as eff (eff.id)}
															{#if eff.toggleable && canEdit}
																<button
																	type="button"
																	onclick={() => toggleSituationalEffect(eff.id)}
																	title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
																	class={cn(
																		'inline-flex h-4 items-center rounded-full border px-1.5 font-mono text-[10px] font-semibold transition-colors',
																		eff.active
																			? 'border-primary bg-primary text-primary-foreground'
																			: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
																	)}
																>
																	{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
																</button>
															{:else}
																<Badge
																	variant={eff.active ? 'default' : 'outline'}
																	class="h-4 px-1.5 font-mono text-[10px]"
																	title={eff.condition ?? 'Applied to character sheet'}
																>
																	{eff.active ? eff.label : `Situational: ${eff.label}`}
																</Badge>
															{/if}
														{/each}
													</div>
												{/if}
												{#if tech.description}
													<p class="text-xs leading-relaxed text-muted-foreground">
														{tech.description}
													</p>
												{/if}
												{#if tech.special}
													<p class="text-[11px] text-muted-foreground italic">
														Special: {tech.special}
													</p>
												{/if}
											</div>
										{/each}
									</div>
								</div>

								<Separator />

								<!-- Racial Traits -->
								<div class="flex flex-col gap-2">
									<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
										Racial Traits ({selectedRace?.name ?? 'Race'})
									</span>
									<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
										{#each selectedRace?.traits ?? [] as trait (trait.name)}
											<div
												class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-3"
											>
												<span class="text-sm font-bold text-foreground">{trait.name}</span>
												<p class="text-xs leading-relaxed text-muted-foreground">
													{trait.description}
												</p>
											</div>
										{/each}
									</div>
								</div>
							</div>
						</Card.Content>
					</Card.Root>
				{:else if activeSection === 'magick'}
					<!-- MAGICK & PERFORMANCES SECTION -->
					<Card.Root class="rounded-2xl border-border/80">
						<Card.Header class="pb-3">
							<Card.Title class="font-serif text-xl font-bold">
								Magick &amp; Performances ({resolvedSpells.length + resolvedPerformances.length})
							</Card.Title>
							<Card.Description class="text-xs">
								Learned spells from Arcane Study and bardic songs from Bardic Study.
							</Card.Description>
						</Card.Header>

						<Card.Content>
							<div
								class="flex max-h-[calc(100dvh-var(--nav-height)-11rem)] min-h-80 flex-col gap-5 overflow-y-auto pr-1"
							>
								{#if resolvedSpells.length === 0 && resolvedPerformances.length === 0}
									<Empty.Root class="py-12">
										<Empty.Header>
											<Empty.Title>No spells or performances learned</Empty.Title>
											<Empty.Description>
												Characters with Arcane Study or Bardic Study can select their learned spells
												and performances in Step 9 of the Character Builder.
											</Empty.Description>
										</Empty.Header>
									</Empty.Root>
								{:else}
									{#if resolvedSpells.length > 0}
										<div class="flex flex-col gap-2.5">
											<span
												class="text-xs font-bold tracking-wider text-muted-foreground uppercase"
											>
												Magick Spellbook ({resolvedSpells.length})
											</span>
											<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
												{#each resolvedSpells as spell (spell.name)}
													<div
														class="flex flex-col gap-1.5 rounded-xl border border-border bg-muted/20 p-3"
													>
														<div class="flex flex-wrap items-center justify-between gap-2">
															<button
																type="button"
																onclick={() => inspectMagick(spell)}
																class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
															>
																{spell.name}
															</button>
															<div class="flex items-center gap-1.5">
																{#if spell.school}
																	<Badge variant="outline" class="text-[10px]">
																		{spell.school}
																	</Badge>
																{/if}
																{#if spell.mp_cost != null}
																	<Badge variant="default" class="font-mono text-[10px]">
																		{spell.mp_cost} MP
																	</Badge>
																{/if}
																{#if spell.time}
																	<Badge variant="secondary" class="text-[10px]">
																		{spell.time}
																	</Badge>
																{/if}
															</div>
														</div>
														{#if spell.description}
															<p class="text-xs text-muted-foreground">{spell.description}</p>
														{/if}
														{#if (spell.dc_effects ?? []).length > 0}
															<div
																class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs"
															>
																{#each spell.dc_effects ?? [] as eff (eff.dc)}
																	<div>
																		<strong class="font-mono text-primary">DC {eff.dc}:</strong>
																		<span class="text-muted-foreground"> {eff.description}</span>
																	</div>
																{/each}
															</div>
														{/if}
													</div>
												{/each}
											</div>
										</div>
									{/if}

									{#if resolvedPerformances.length > 0}
										<div class="flex flex-col gap-2.5">
											<span
												class="text-xs font-bold tracking-wider text-muted-foreground uppercase"
											>
												Bardic Performances ({resolvedPerformances.length})
											</span>
											<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
												{#each resolvedPerformances as perf (perf.name)}
													<div
														class="flex flex-col gap-1.5 rounded-xl border border-border bg-muted/20 p-3"
													>
														<div>
															<button
																type="button"
																onclick={() => inspectPerformance(perf)}
																class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
															>
																{perf.name}
															</button>
														</div>
														{#if perf.description}
															<p class="text-xs text-muted-foreground">{perf.description}</p>
														{/if}
														{#if (perf.dc_effects ?? []).length > 0}
															<div
																class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs"
															>
																{#each perf.dc_effects ?? [] as eff (eff.dc)}
																	<div>
																		<strong class="font-mono text-primary">DC {eff.dc}:</strong>
																		<span class="text-muted-foreground"> {eff.description}</span>
																	</div>
																{/each}
															</div>
														{/if}
													</div>
												{/each}
											</div>
										</div>
									{/if}
								{/if}
							</div>
						</Card.Content>
					</Card.Root>
				{:else if activeSection === 'bio'}
					<!-- BIO & NOTES SECTION -->
					<Card.Root class="rounded-2xl border-border/80">
						<Card.Header class="pb-3">
							<Card.Title class="font-serif text-xl font-bold">Bio &amp; Session Notes</Card.Title>
							<Card.Description class="text-xs">
								Appearance, ethos, background lore, and live session notes.
							</Card.Description>
						</Card.Header>

						<Card.Content>
							<div
								class="flex max-h-[calc(100dvh-var(--nav-height)-11rem)] min-h-80 flex-col gap-4 overflow-y-auto pr-1"
							>
								<div
									class="grid grid-cols-2 gap-3 rounded-xl border border-border bg-muted/20 p-3.5 text-xs sm:grid-cols-4"
								>
									<div>
										<span class="text-muted-foreground">Ethos:</span>
										<p class="font-semibold text-foreground">{sheet.bio.ethos || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Gender:</span>
										<p class="font-semibold text-foreground">{sheet.bio.gender || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Age:</span>
										<p class="font-semibold text-foreground">{sheet.bio.age || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Deity / Patron:</span>
										<p class="font-semibold text-foreground">{sheet.bio.deity || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Height:</span>
										<p class="font-semibold text-foreground">{sheet.bio.height || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Weight:</span>
										<p class="font-semibold text-foreground">{sheet.bio.weight || '—'}</p>
									</div>
									<div>
										<span class="text-muted-foreground">Eyes / Hair:</span>
										<p class="font-semibold text-foreground">
											{[sheet.bio.eye_colour, sheet.bio.hair_colour].filter(Boolean).join(' / ') ||
												'—'}
										</p>
									</div>
									<div>
										<span class="text-muted-foreground">Skin:</span>
										<p class="font-semibold text-foreground">{sheet.bio.skin_colour || '—'}</p>
									</div>
								</div>

								{#if sheet.bio.background}
									<div
										class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-3.5"
									>
										<span class="text-xs font-bold text-muted-foreground uppercase">
											Background
										</span>
										<p class="text-xs leading-relaxed whitespace-pre-line text-foreground">
											{sheet.bio.background}
										</p>
									</div>
								{/if}

								<div class="flex flex-col gap-1.5">
									<span class="text-xs font-bold text-muted-foreground uppercase">
										Session Notes
									</span>
									<Textarea
										rows={5}
										disabled={!canEdit}
										placeholder="Record quest notes, status reminders, or loot..."
										bind:value={build.bio.notes}
										onblur={() => void persistSheetState()}
									/>
								</div>
							</div>
						</Card.Content>
					</Card.Root>
				{/if}
			</section>
		</div>

		<!-- HP MANAGEMENT SHEET -->
		<Sheet.Root bind:open={hpSheetOpen}>
			<Sheet.Content
				side="right"
				class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md"
			>
				<Sheet.Header>
					<Sheet.Title class="font-serif text-xl font-bold"
						>Hit Points &amp; Second Wind</Sheet.Title
					>
					<Sheet.Description>
						Manage current Hit Points, apply custom damage or healing, and track daily Second Wind
						recovery.
					</Sheet.Description>
				</Sheet.Header>

				<Separator />

				<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/25 p-4">
					<div class="flex items-center justify-between">
						<span class="text-xs font-bold text-muted-foreground uppercase">Current / Max HP</span>
						<span class="font-mono text-2xl font-bold text-foreground">
							{sheet.play_state.hp_current} / {sheet.stats.max_hp}
						</span>
					</div>
					<div class="h-2.5 w-full overflow-hidden rounded-full bg-muted">
						<div
							class="h-full rounded-full bg-primary transition-all"
							style:width={`${Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))}%`}
						></div>
					</div>
				</div>

				{#if canEdit}
					<Field.FieldGroup class="flex flex-col gap-4">
						<Field.Field>
							<Field.FieldLabel for="sheet-hp-custom-delta">
								Custom Damage / Healing Amount
							</Field.FieldLabel>
							<div class="flex items-center gap-2">
								<Input
									id="sheet-hp-custom-delta"
									type="number"
									min="1"
									class="w-24 font-mono font-bold"
									bind:value={customHpAmount}
								/>
								<Button
									type="button"
									variant="destructive"
									size="sm"
									onclick={() => adjustHp(-Math.max(1, Math.trunc(customHpAmount || 1)))}
								>
									<span>Damage (-{Math.max(1, Math.trunc(customHpAmount || 1))})</span>
								</Button>
								<Button
									type="button"
									variant="default"
									size="sm"
									onclick={() => adjustHp(Math.max(1, Math.trunc(customHpAmount || 1)))}
								>
									<span>Heal (+{Math.max(1, Math.trunc(customHpAmount || 1))})</span>
								</Button>
							</div>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="sheet-hp-exact">Set Exact Current HP</Field.FieldLabel>
							<div class="flex items-center gap-2">
								<Input
									id="sheet-hp-exact"
									type="number"
									min="0"
									max={sheet.stats.max_hp}
									value={sheet.play_state.hp_current}
									onchange={(e) =>
										setExactHp(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
									class="w-28 font-mono font-bold"
								/>
								<Button
									type="button"
									variant="outline"
									size="sm"
									onclick={() => setExactHp(sheet!.stats.max_hp)}
								>
									<span>Restore to Full ({sheet.stats.max_hp})</span>
								</Button>
							</div>
						</Field.Field>
					</Field.FieldGroup>

					<Separator />

					<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/20 p-4">
						<div class="flex items-center justify-between gap-2">
							<div class="flex flex-col">
								<span class="text-xs font-bold uppercase">Second Wind</span>
								<span class="text-xs text-muted-foreground">
									Heals {sheet.stats.second_wind_heal} HP (1/4 Max HP)
								</span>
							</div>
							<Badge variant="secondary" class="font-mono">
								{sheet.stats.second_wind_uses - sheet.play_state.second_wind_used} / {sheet.stats
									.second_wind_uses} left
							</Badge>
						</div>

						<div class="flex flex-wrap items-center justify-between gap-2">
							<Button
								type="button"
								variant="default"
								size="sm"
								disabled={sheet.play_state.second_wind_used >= sheet.stats.second_wind_uses}
								onclick={triggerSecondWind}
							>
								<span>Use Second Wind (+{sheet.stats.second_wind_heal} HP)</span>
							</Button>

							{#if sheet.play_state.second_wind_used > 0}
								<Button
									type="button"
									variant="ghost"
									size="xs"
									onclick={() => setSecondWindUsed(0)}
								>
									<span>Reset Uses</span>
								</Button>
							{/if}
						</div>
					</div>
				{/if}

				<div class="flex flex-col gap-1.5 rounded-xl border border-border/70 bg-card p-3.5 text-xs">
					<span class="font-bold text-muted-foreground uppercase">HP Calculation Breakdown</span>
					<div class="flex justify-between font-mono">
						<span class="text-muted-foreground">Level 1 Base + Vit</span>
						<span>{sheet.stats.lv1_hp}</span>
					</div>
					{#if sheet.level > 1}
						<div class="flex justify-between font-mono">
							<span class="text-muted-foreground">Levels 2–{sheet.level}</span>
							<span>+{(sheet.level - 1) * sheet.stats.per_level_hp}</span>
						</div>
					{/if}
					{#if sheet.stats.technick_hp_bonus > 0}
						<div class="flex justify-between font-mono">
							<span class="text-muted-foreground">HP Up Technick</span>
							<span>+{sheet.stats.technick_hp_bonus}</span>
						</div>
					{/if}
				</div>
			</Sheet.Content>
		</Sheet.Root>

		<!-- MANA MANAGEMENT SHEET -->
		<Sheet.Root bind:open={mpSheetOpen}>
			<Sheet.Content
				side="right"
				class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md"
			>
				<Sheet.Header>
					<Sheet.Title class="font-serif text-xl font-bold">Mana Points (MP)</Sheet.Title>
					<Sheet.Description>
						Manage current Mana Points for magick spells and channelled abilities.
					</Sheet.Description>
				</Sheet.Header>

				<Separator />

				<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/25 p-4">
					<div class="flex items-center justify-between">
						<span class="text-xs font-bold text-muted-foreground uppercase">Current / Max MP</span>
						<span class="font-mono text-2xl font-bold text-foreground">
							{sheet.play_state.mp_current} / {sheet.stats.max_mp}
						</span>
					</div>
					<div class="h-2.5 w-full overflow-hidden rounded-full bg-muted">
						<div
							class="h-full rounded-full bg-teal-500 transition-all"
							style:width={`${sheet.stats.max_mp > 0 ? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100)) : 0}%`}
						></div>
					</div>
				</div>

				{#if canEdit}
					<Field.FieldGroup class="flex flex-col gap-4">
						<Field.Field>
							<Field.FieldLabel for="sheet-mp-custom-delta">
								Custom Spend / Restore MP Amount
							</Field.FieldLabel>
							<div class="flex items-center gap-2">
								<Input
									id="sheet-mp-custom-delta"
									type="number"
									min="1"
									class="w-24 font-mono font-bold"
									bind:value={customMpAmount}
								/>
								<Button
									type="button"
									variant="outline"
									size="sm"
									onclick={() => adjustMp(-Math.max(1, Math.trunc(customMpAmount || 1)))}
								>
									<span>Spend (-{Math.max(1, Math.trunc(customMpAmount || 1))})</span>
								</Button>
								<Button
									type="button"
									variant="default"
									size="sm"
									onclick={() => adjustMp(Math.max(1, Math.trunc(customMpAmount || 1)))}
								>
									<span>Restore (+{Math.max(1, Math.trunc(customMpAmount || 1))})</span>
								</Button>
							</div>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="sheet-mp-exact">Set Exact Current MP</Field.FieldLabel>
							<div class="flex items-center gap-2">
								<Input
									id="sheet-mp-exact"
									type="number"
									min="0"
									max={sheet.stats.max_mp}
									value={sheet.play_state.mp_current}
									onchange={(e) =>
										setExactMp(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
									class="w-28 font-mono font-bold"
								/>
								<Button
									type="button"
									variant="outline"
									size="sm"
									onclick={() => setExactMp(sheet!.stats.max_mp)}
								>
									<span>Full MP ({sheet.stats.max_mp})</span>
								</Button>
							</div>
						</Field.Field>
					</Field.FieldGroup>
				{/if}

				<div class="flex flex-col gap-1.5 rounded-xl border border-border/70 bg-card p-3.5 text-xs">
					<span class="font-bold text-muted-foreground uppercase">MP Calculation Breakdown</span>
					<div class="flex justify-between font-mono">
						<span class="text-muted-foreground">Level 1 Base + Mnd</span>
						<span>{sheet.stats.lv1_mp}</span>
					</div>
					{#if sheet.level > 1}
						<div class="flex justify-between font-mono">
							<span class="text-muted-foreground">Levels 2–{sheet.level}</span>
							<span>+{(sheet.level - 1) * sheet.stats.per_level_mp}</span>
						</div>
					{/if}
					{#if sheet.stats.technick_mp_bonus > 0}
						<div class="flex justify-between font-mono">
							<span class="text-muted-foreground">MP Up Technick</span>
							<span>+{sheet.stats.technick_mp_bonus}</span>
						</div>
					{/if}
				</div>
			</Sheet.Content>
		</Sheet.Root>

		<!-- BREAK GAUGE SHEET -->
		<Sheet.Root bind:open={breakSheetOpen}>
			<Sheet.Content
				side="right"
				class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md"
			>
				<Sheet.Header>
					<Sheet.Title class="font-serif text-xl font-bold">Break Gauge Track</Sheet.Title>
					<Sheet.Description>
						When a single attack deals damage equal to or greater than your Break Threshold ({sheet
							.stats.break_threshold}), move 1 step down the Break Gauge.
					</Sheet.Description>
				</Sheet.Header>

				<Separator />

				<div
					class="flex items-center justify-between rounded-xl border border-border bg-muted/25 p-3.5"
				>
					<div class="flex flex-col">
						<span class="text-xs font-bold text-muted-foreground uppercase">Break Threshold</span>
						<span class="text-xs text-muted-foreground"
							>Fortitude ({sheet.stats.defences.fort}) + Bonuses</span
						>
					</div>
					<span class="font-mono text-2xl font-bold text-foreground">
						{sheet.stats.break_threshold}
					</span>
				</div>

				<div class="flex flex-col gap-2">
					<span class="text-xs font-bold text-muted-foreground uppercase">
						Select Break Gauge Step
					</span>
					<div class="flex flex-col gap-2">
						{#each [0, -1, -2, -3, -4, -5] as step (step)}
							{@const isCurrentStep = sheet.play_state.break_gauge === step}
							{@const stepInfo = BREAK_GAUGE_LABELS[step]}
							<button
								type="button"
								disabled={!canEdit}
								onclick={() => setBreakGauge(step)}
								class={cn(
									'flex flex-col gap-0.5 rounded-xl border p-3 text-left transition-colors',
									isCurrentStep
										? step <= -3
											? 'border-destructive bg-destructive/10'
											: 'border-primary bg-primary/10 ring-1 ring-primary'
										: 'border-border bg-card hover:bg-muted/40'
								)}
							>
								<div class="flex items-center justify-between gap-2">
									<span class="font-mono text-sm font-bold text-foreground">
										{stepInfo?.label ?? `Step ${step}`}
									</span>
									{#if isCurrentStep}
										<Badge variant={step <= -3 ? 'destructive' : 'default'}>Current</Badge>
									{/if}
								</div>
								<span class="text-xs text-muted-foreground">
									{stepInfo?.effect ?? ''}
								</span>
							</button>
						{/each}
					</div>
				</div>
			</Sheet.Content>
		</Sheet.Root>

		{#if canEdit}
			<BuyEquipmentSheet
				bind:open={buyEquipmentSheetOpen}
				ownedEquipment={sheet.equipment.items}
				onBuyItem={buyEquipmentItem}
			/>
		{/if}

		<CompendiumEntrySheet
			bind:open={compendiumSheetOpen}
			type={compendiumSheetType}
			entry={compendiumSheetEntry}
		/>
	{/if}
</main>
