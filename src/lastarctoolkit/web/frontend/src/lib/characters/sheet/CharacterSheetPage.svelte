<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		BREAK_GAUGE_LABELS,
		calculateCharacterSheet,
		extractBuildDataFromRecord,
		formatSignedModifier,
		getWeaponAttackSummary,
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
	import type { CompendiumEntry, ElementType } from '#lib/compendium/types.js';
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
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		Compass01Icon,
		CrownIcon,
		Login01Icon,
		MagicWand01Icon,
		MinusSignIcon,
		PlusSignIcon,
		RefreshIcon,
		Settings02Icon,
		Sword01Icon,
		UserGroupIcon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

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
	let sheetTab = $state<'equipment' | 'talents' | 'technicks' | 'magick' | 'bio'>('equipment');
	let weaponSkillOverrides = $state<Record<string, string>>({});

	let hpSheetOpen = $state(false);
	let mpSheetOpen = $state(false);
	let breakSheetOpen = $state(false);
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
					skillsCatalog: options.skills
				})
			: null
	);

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

	function triggerFullRest() {
		if (!build || !sheet || !canEdit) return;
		build.play_state = {
			...sheet.play_state,
			hp_current: sheet.stats.max_hp,
			mp_current: sheet.stats.max_mp,
			break_gauge: 0,
			hero_points_current: sheet.stats.hero_points_max,
			second_wind_used: 0
		};
		statusMessage = 'Completed a Full Rest: HP, MP, Break Gauge, and Hero Points restored.';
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
		<!-- 1. CHARACTER SHEET MASTHEAD (IDENTITY + HP/MANA ROW + BREAK GAUGE & HERO POINTS) -->
		<Card.Root class="p-4 sm:p-5">
			<div class="flex flex-col gap-3.5">
				<!-- Top Identity & Actions Row -->
				<div class="flex flex-wrap items-start justify-between gap-3">
					<div class="flex flex-col gap-1.5">
						<div class="flex flex-wrap items-center gap-1.5">
							<Badge variant="default" class="font-mono text-xs">Level {sheet.level}</Badge>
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
									class="inline-flex items-center rounded-md border border-transparent bg-secondary px-2 py-0.5 text-xs font-semibold text-secondary-foreground transition-opacity hover:opacity-85"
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
									class="inline-flex items-center gap-1 rounded-md border border-transparent bg-secondary px-2 py-0.5 text-xs font-semibold text-secondary-foreground transition-opacity hover:opacity-85"
								>
									<HugeiconsIcon icon={CrownIcon} strokeWidth={2} class="size-3.5" />
									<span>{character.class_name ?? sheet.class_name}</span>
								</button>
							{/if}
							<Badge variant="outline" class="font-mono">
								{sheet.stats.size} · {sheet.stats.speed} sq
							</Badge>
							<Badge variant="outline" class="font-mono">
								Init 1{sheet.stats.init_die}
							</Badge>
							{#if sheet.stats.special_senses && sheet.stats.special_senses !== 'None'}
								<Badge variant="outline">{sheet.stats.special_senses}</Badge>
							{/if}
							{#if !canEdit}
								<Badge variant="outline">Party View (Read-Only)</Badge>
							{/if}
						</div>

						<div class="flex flex-wrap items-baseline gap-3">
							<h1 class="font-serif text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
								{character.name}
							</h1>

							<div class="flex flex-wrap items-center gap-2.5 text-xs text-muted-foreground">
								{#if sheet.bio.ethos}
									<span>
										Ethos: <strong class="font-semibold text-foreground">{sheet.bio.ethos}</strong>
									</span>
								{/if}
								{#if sheet.bio.languages.length > 0}
									<span>
										Languages: <strong class="font-semibold text-foreground"
											>{sheet.bio.languages.join(', ')}</strong
										>
									</span>
								{/if}
								{#each character.campaigns ?? [] as camp (camp.campaign_id)}
									<a
										href={resolve(`/campaigns?id=${encodeURIComponent(camp.campaign_id)}`)}
										class="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
									>
										<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-3.5" />
										<span>{camp.name ?? 'Campaign'}</span>
									</a>
								{/each}
							</div>
						</div>
					</div>

					<!-- Simplified Break Gauge, Hero Points & Global Actions -->
					<div class="flex flex-wrap items-center gap-2">
						<!-- Simplified Break Gauge (Opens Sheet) -->
						<button
							type="button"
							onclick={() => (breakSheetOpen = true)}
							class={cn(
								'flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs transition-colors',
								sheet.play_state.break_gauge <= -3
									? 'border-destructive/60 bg-destructive/10 text-destructive hover:bg-destructive/15'
									: sheet.play_state.break_gauge < 0
										? 'border-primary/50 bg-primary/10 text-foreground hover:bg-primary/15'
										: 'border-border bg-muted/30 text-foreground hover:bg-muted/60'
							)}
							aria-label="Open Break Gauge details"
						>
							<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
								Break
							</span>
							<span class="font-mono font-bold">
								{sheet.play_state.break_gauge === 0
									? '0 (OK)'
									: `Step ${sheet.play_state.break_gauge}`}
							</span>
							<Badge variant="outline" class="h-4 px-1.5 font-mono text-[10px]">
								BT {sheet.stats.break_threshold}
							</Badge>
						</button>

						<!-- Simplified Hero Points (Inline only, no Sheet) -->
						<div
							class="flex items-center gap-1.5 rounded-xl border border-border bg-muted/30 px-2.5 py-1"
						>
							<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
								Hero
							</span>
							<div class="flex items-center gap-1">
								{#each Array.from({ length: sheet.stats.hero_points_max }, (_, i) => i + 1) as pip (pip)}
									{@const filled = pip <= sheet.play_state.hero_points_current}
									<button
										type="button"
										disabled={!canEdit}
										onclick={() =>
											setHeroPoints(pip === sheet!.play_state.hero_points_current ? pip - 1 : pip)}
										class={cn(
											'flex size-5 items-center justify-center rounded-full border font-mono text-[10px] font-bold transition-colors',
											filled
												? 'border-primary bg-primary text-primary-foreground'
												: 'border-border bg-background/60 text-muted-foreground'
										)}
										aria-label={`Set Hero Points to ${pip}`}
									>
										★
									</button>
								{/each}
							</div>
							<span class="font-mono text-[11px] font-semibold text-muted-foreground">
								{sheet.play_state.hero_points_current}/{sheet.stats.hero_points_max}
							</span>
						</div>

						<Button variant="outline" size="sm" href={resolve('/characters')}>
							<span>All Characters</span>
						</Button>

						{#if canEdit}
							<Button variant="secondary" size="sm" disabled={saving} onclick={triggerFullRest}>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Full Rest</span>
							</Button>

							<Button
								variant="default"
								size="sm"
								href={resolve(`/characters/builder?id=${encodeURIComponent(character.id)}`)}
							>
								<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Edit in Builder</span>
							</Button>
						{/if}
					</div>
				</div>

				<Separator />

				<!-- MastHead HP & Mana Row (2 elements in a row) -->
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
					<!-- Element 1: Hit Points (HP) -->
					<div
						class="flex flex-col gap-2 rounded-xl border border-border/80 bg-muted/20 px-3.5 py-2.5"
					>
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex items-center gap-2">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Hit Points (HP)
								</span>
								<span class="font-mono text-base font-bold text-foreground">
									{sheet.play_state.hp_current} / {sheet.stats.max_hp}
								</span>
							</div>

							<div class="flex flex-wrap items-center gap-1">
								{#if canEdit}
									{#each [-5, -1, 1, 5] as delta (delta)}
										<Button
											type="button"
											variant="outline"
											size="xs"
											class="h-6 px-1.5 font-mono text-[11px]"
											onclick={() => adjustHp(delta)}
										>
											{delta > 0 ? `+${delta}` : delta}
										</Button>
									{/each}
								{/if}
								<Button
									type="button"
									variant="secondary"
									size="xs"
									class="h-6 px-2 text-[11px]"
									onclick={() => (hpSheetOpen = true)}
								>
									<span>HP Details</span>
								</Button>
							</div>
						</div>

						<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
							<div
								class="h-full rounded-full bg-primary transition-all"
								style:width={`${Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))}%`}
							></div>
						</div>
					</div>

					<!-- Element 2: Mana Points (MP) -->
					<div
						class="flex flex-col gap-2 rounded-xl border border-border/80 bg-muted/20 px-3.5 py-2.5"
					>
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex items-center gap-2">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Mana Points (MP)
								</span>
								<span class="font-mono text-base font-bold text-foreground">
									{sheet.play_state.mp_current} / {sheet.stats.max_mp}
								</span>
							</div>

							<div class="flex flex-wrap items-center gap-1">
								{#if canEdit}
									{#each [-5, -1, 1, 5] as delta (delta)}
										<Button
											type="button"
											variant="outline"
											size="xs"
											class="h-6 px-1.5 font-mono text-[11px]"
											onclick={() => adjustMp(delta)}
										>
											{delta > 0 ? `+${delta}` : delta}
										</Button>
									{/each}
								{/if}
								<Button
									type="button"
									variant="secondary"
									size="xs"
									class="h-6 px-2 text-[11px]"
									onclick={() => (mpSheetOpen = true)}
								>
									<span>MP Details</span>
								</Button>
							</div>
						</div>

						<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
							<div
								class="h-full rounded-full bg-primary transition-all"
								style:width={`${sheet.stats.max_mp > 0 ? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100)) : 0}%`}
							></div>
						</div>
					</div>
				</div>
			</div>
		</Card.Root>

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

		<!-- 2. CORE ATTRIBUTES & DEFENCES ROW -->
		<div class="grid grid-cols-1 gap-4 lg:grid-cols-12">
			<!-- 6 Attributes (6 cols) -->
			<Card.Root class="py-3 lg:col-span-6">
				<Card.Header class="px-4 py-0 pb-2">
					<Card.Title class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Core Attributes
					</Card.Title>
				</Card.Header>
				<Card.Content class="grid grid-cols-3 gap-2 px-4 py-0 sm:grid-cols-6">
					{#each ATTRIBUTES as attrKey (attrKey)}
						{@const d = sheet.attributes_detail[attrKey]}
						<div
							class="flex flex-col items-center justify-between rounded-xl border border-border bg-muted/25 p-2 text-center"
						>
							<span class="font-mono text-[11px] font-bold text-primary">
								{ATTRIBUTE_ABBR[attrKey]}
							</span>
							<span class="my-0.5 font-mono text-xl font-bold text-foreground">
								{d.final}
							</span>
							<Badge variant="default" class="h-4 px-1.5 font-mono text-[10px]">
								{formatSignedModifier(d.modifier)}
							</Badge>
							<span class="mt-0.5 font-mono text-[9px] text-muted-foreground">
								Cap {d.cap}
							</span>
						</div>
					{/each}
				</Card.Content>
			</Card.Root>

			<!-- Defences (6 cols) -->
			<Card.Root class="py-3 lg:col-span-6">
				<Card.Header class="px-4 py-0 pb-2">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<Card.Title class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
							Defences &amp; Mitigation
						</Card.Title>
						<div class="flex items-center gap-1.5 font-mono text-xs">
							<Badge variant="secondary" class="text-[11px]">
								Break Threshold: {sheet.stats.break_threshold}
							</Badge>
							<Badge variant="outline" class="text-[11px]">
								DR: {sheet.stats.damage_reduction}
							</Badge>
						</div>
					</div>
				</Card.Header>
				<Card.Content class="grid grid-cols-3 gap-2.5 px-4 py-0">
					<div
						class="flex items-center justify-between rounded-xl border border-border bg-muted/25 px-3 py-2.5"
					>
						<div class="flex flex-col">
							<span class="text-xs font-bold text-foreground">Reflex</span>
							<span class="text-[10px] text-muted-foreground">10 + Lv + Agi</span>
						</div>
						<span class="font-mono text-xl font-bold text-foreground">
							{sheet.stats.defences.ref}
						</span>
					</div>

					<div
						class="flex items-center justify-between rounded-xl border border-border bg-muted/25 px-3 py-2.5"
					>
						<div class="flex flex-col">
							<span class="text-xs font-bold text-foreground">Fortitude</span>
							<span class="text-[10px] text-muted-foreground">10 + Lv + Vit</span>
						</div>
						<span class="font-mono text-xl font-bold text-foreground">
							{sheet.stats.defences.fort}
						</span>
					</div>

					<div
						class="flex items-center justify-between rounded-xl border border-border bg-muted/25 px-3 py-2.5"
					>
						<div class="flex flex-col">
							<span class="text-xs font-bold text-foreground">Will</span>
							<span class="text-[10px] text-muted-foreground">10 + Lv + Mnd</span>
						</div>
						<span class="font-mono text-xl font-bold text-foreground">
							{sheet.stats.defences.will}
						</span>
					</div>
				</Card.Content>
			</Card.Root>
		</div>

		<!-- 3. MAIN SHEET WORKSPACE: SCROLLABLE SKILLS (LEFT) + SCROLLABLE TABBED ABILITIES & EQUIPAGE (RIGHT) -->
		<div class="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
			<!-- Left Column: Skills List (5 cols) -->
			<Card.Root class="lg:col-span-5">
				<Card.Header class="pb-2">
					<div class="flex items-center justify-between gap-2">
						<div>
							<Card.Title class="font-serif text-lg font-bold">Skills</Card.Title>
							<Card.Description class="text-xs">
								Trained: {sheet.skills.slots_used} / {sheet.skills.slots_total}
								{#if sheet.equipment.effective_acp > 0}
									· ACP -{sheet.equipment.effective_acp}
								{/if}
							</Card.Description>
						</div>
						<Toggle
							variant="outline"
							size="sm"
							pressed={skillsTrainedOnlyFilter}
							onPressedChange={(v) => (skillsTrainedOnlyFilter = v)}
						>
							<span class="text-xs">{skillsTrainedOnlyFilter ? 'Trained Only' : 'All (27)'}</span>
						</Toggle>
					</div>
				</Card.Header>

				<Card.Content>
					<div
						class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-1.5 overflow-y-auto pr-1"
					>
						{#each visibleSkills as sk (sk.name)}
							<div
								class={cn(
									'flex items-center justify-between gap-2 rounded-xl border px-3 py-1.5 text-xs',
									sk.trained
										? 'border-primary/50 bg-primary/10 font-medium'
										: 'border-border/60 bg-background/50'
								)}
							>
								<div class="flex min-w-0 flex-wrap items-center gap-1.5">
									<button
										type="button"
										onclick={() => inspectSkill(sk)}
										class="text-left font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
									>
										{sk.name}
									</button>
									<span class="font-mono text-[10px] text-muted-foreground">({sk.attribute})</span>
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
										sk.can_use ? 'text-foreground' : 'text-muted-foreground/50'
									)}
								>
									{formatSignedModifier(sk.modifier)}
								</span>
							</div>
						{/each}
					</div>
				</Card.Content>
			</Card.Root>

			<!-- Right Column: Tabbed Loadout, Talents, Technicks, Spells & Bio (7 cols) -->
			<Card.Root class="lg:col-span-7">
				<Card.Content class="pt-4">
					<Tabs.Root
						value={sheetTab}
						onValueChange={(v) => {
							if (
								v === 'equipment' ||
								v === 'talents' ||
								v === 'technicks' ||
								v === 'magick' ||
								v === 'bio'
							) {
								sheetTab = v;
							}
						}}
					>
						<div class="overflow-x-auto pb-2">
							<Tabs.List class="w-max min-w-full">
								<Tabs.Trigger value="equipment">
									<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-3.5" />
									<span>Equipage ({sheet.equipment.items.length})</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="talents">
									<HugeiconsIcon icon={CrownIcon} strokeWidth={2} class="size-3.5" />
									<span>Talents &amp; Traits</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="technicks">
									<HugeiconsIcon icon={Compass01Icon} strokeWidth={2} class="size-3.5" />
									<span>Technicks ({resolvedTechnicks.length})</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="magick">
									<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-3.5" />
									<span>
										Magick &amp; Songs ({resolvedSpells.length + resolvedPerformances.length})
									</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="bio">
									<HugeiconsIcon icon={UserIcon} strokeWidth={2} class="size-3.5" />
									<span>Bio &amp; Notes</span>
								</Tabs.Trigger>
							</Tabs.List>
						</div>

						<!-- TAB 1: EQUIPAGE & ATTACKS (Scrollable + Gold Exclusively Here) -->
						<Tabs.Content
							value="equipment"
							class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-3.5 overflow-y-auto pt-2 pr-1"
						>
							<!-- Carrying Capacity & Gold Bar -->
							<div
								class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/25 px-3 py-2 text-xs"
							>
								<span class="text-muted-foreground">
									Carrying Capacity (Bulk): <strong class="font-mono text-foreground"
										>{sheet.equipment.bulk_total} / {sheet.equipment.bulk_limit}</strong
									>
								</span>

								<div class="flex items-center gap-1.5">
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
							</div>

							{#if sheet.equipment.equipped_weapons.length > 0}
								<div class="flex flex-col gap-2">
									<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
										Equipped Weapons &amp; Attack Rolls
									</span>
									<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
										{#each sheet.equipment.equipped_weapons as wpn (`wpn-${wpn.category}-${wpn.name}`)}
											{@const wpnKey = `${wpn.category}:${wpn.name}`}
											{@const atk = resolveWeaponAttack(wpn)}
											<div
												class="flex flex-col gap-1.5 rounded-xl border border-primary/40 bg-primary/5 p-2.5"
											>
												<div class="flex items-center justify-between gap-2">
													<button
														type="button"
														onclick={() => inspectEquipage(wpn)}
														class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{wpn.name}
													</button>
													<Badge variant="default" class="font-mono text-xs">
														{atk.skill_name}
														{formatSignedModifier(atk.attack_mod)}
													</Badge>
												</div>
												<div
													class="flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground"
												>
													<span>
														Damage: <strong class="text-foreground"
															>{wpn.damage ?? '1d6'}
															{atk.damage_mod !== 0
																? formatSignedModifier(atk.damage_mod)
																: ''}</strong
														>
													</span>
													{#if wpn.damage_type}
														<span>· {wpn.damage_type}</span>
													{/if}
												</div>
												{#if atk.is_light || atk.finesse_applied || atk.skill_options.length > 1}
													<div class="flex flex-wrap items-center justify-between gap-1.5 pt-0.5">
														<div class="flex flex-wrap items-center gap-1">
															{#if atk.is_light}
																<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
																	Light · 1/10 Bulk
																</Badge>
															{/if}
															{#if atk.can_be_thrown}
																<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
																	Thrown
																</Badge>
															{/if}
															{#if atk.finesse_applied}
																<Badge variant="default" class="h-4 px-1.5 text-[10px]">
																	Weapon Finesse
																</Badge>
															{/if}
														</div>
														{#if atk.skill_options.length > 1}
															<div class="flex items-center gap-1">
																{#each atk.skill_options as opt (opt.skill_name)}
																	<button
																		type="button"
																		onclick={() => {
																			weaponSkillOverrides = {
																				...weaponSkillOverrides,
																				[wpnKey]: opt.skill_name
																			};
																		}}
																		class={cn(
																			'rounded-md border px-1.5 py-0.5 font-mono text-[10px] font-semibold transition-colors',
																			atk.skill_name === opt.skill_name
																				? 'border-primary bg-primary text-primary-foreground'
																				: 'border-border bg-background text-muted-foreground hover:text-foreground'
																		)}
																	>
																		{opt.skill_name}
																		{formatSignedModifier(opt.attack_mod)}
																	</button>
																{/each}
															</div>
														{/if}
													</div>
												{/if}
											</div>
										{/each}
									</div>
								</div>
							{/if}

							{#if sheet.equipment.items.length === 0}
								<Empty.Root class="py-8">
									<Empty.Header>
										<Empty.Title>No equipment recorded</Empty.Title>
										<Empty.Description>
											Open the Character Builder (Step 9) to purchase weapons, armour, and
											equipment.
										</Empty.Description>
									</Empty.Header>
								</Empty.Root>
							{:else}
								<div class="flex flex-col gap-2">
									{#each sheet.equipment.items as item, idx (`sheet-eq-${item.category}-${item.name}`)}
										<div
											class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/20 p-2.5"
										>
											<div class="flex min-w-0 flex-1 flex-col gap-0.5">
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
												<Button
													type="button"
													variant={item.equipped ? 'secondary' : 'outline'}
													size="xs"
													onclick={() => toggleEquipItem(idx)}
												>
													{item.equipped ? 'Unequip' : 'Equip'}
												</Button>
											{/if}
										</div>
									{/each}
								</div>
							{/if}
						</Tabs.Content>

						<!-- TAB 2: TALENTS & RACIAL TRAITS (Scrollable) -->
						<Tabs.Content
							value="talents"
							class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-4 overflow-y-auto pt-2 pr-1"
						>
							<div class="flex flex-col gap-2">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Selected Class Talents ({resolvedTalents.length})
								</span>
								{#if resolvedTalents.length === 0}
									<p class="text-xs text-muted-foreground">No class talents selected.</p>
								{:else}
									{#each resolvedTalents as tal (tal.name)}
										<div
											class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-2.5"
										>
											<div class="flex items-center justify-between gap-2">
												<span class="text-sm font-bold text-foreground">{tal.name}</span>
												<Badge variant="secondary" class="text-[10px]">
													{tal.treeName} Tree
												</Badge>
											</div>
											{#if tal.description}
												<p class="text-xs leading-relaxed text-muted-foreground">
													{tal.description}
												</p>
											{/if}
										</div>
									{/each}
								{/if}
							</div>

							<Separator />

							<div class="flex flex-col gap-2">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Racial Traits ({selectedRace?.name ?? 'Race'})
								</span>
								{#each selectedRace?.traits ?? [] as trait (trait.name)}
									<div
										class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-2.5"
									>
										<span class="text-sm font-bold text-foreground">{trait.name}</span>
										<p class="text-xs leading-relaxed text-muted-foreground">
											{trait.description}
										</p>
									</div>
								{/each}
							</div>
						</Tabs.Content>

						<!-- TAB 3: TECHNICKS (Scrollable) -->
						<Tabs.Content
							value="technicks"
							class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-2 overflow-y-auto pt-2 pr-1"
						>
							{#each resolvedTechnicks as tech (tech.name)}
								<div class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-2.5">
									<div class="flex items-center justify-between gap-2">
										<button
											type="button"
											onclick={() => inspectTechnick(tech)}
											class="text-left text-sm font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
										>
											{tech.name}
											{tech.count > 1 ? `(×${tech.count})` : ''}
										</button>
										<Badge variant={tech.isStarting ? 'outline' : 'secondary'} class="text-[10px]">
											{tech.isStarting ? 'Starting Class Technick' : 'Selected Technick'}
										</Badge>
									</div>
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
						</Tabs.Content>

						<!-- TAB 4: MAGICK & PERFORMANCES (Scrollable) -->
						<Tabs.Content
							value="magick"
							class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-4 overflow-y-auto pt-2 pr-1"
						>
							{#if resolvedSpells.length === 0 && resolvedPerformances.length === 0}
								<Empty.Root class="py-8">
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
									<div class="flex flex-col gap-2">
										<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
											Magick Spellbook ({resolvedSpells.length})
										</span>
										{#each resolvedSpells as spell (spell.name)}
											<div
												class="flex flex-col gap-1.5 rounded-xl border border-border bg-muted/20 p-2.5"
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
															<Badge variant="outline" class="text-[10px]">{spell.school}</Badge>
														{/if}
														{#if spell.mp_cost != null}
															<Badge variant="default" class="font-mono text-[10px]">
																{spell.mp_cost} MP
															</Badge>
														{/if}
														{#if spell.time}
															<Badge variant="secondary" class="text-[10px]">{spell.time}</Badge>
														{/if}
													</div>
												</div>
												{#if spell.description}
													<p class="text-xs text-muted-foreground">{spell.description}</p>
												{/if}
												{#if (spell.dc_effects ?? []).length > 0}
													<div class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs">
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
								{/if}

								{#if resolvedPerformances.length > 0}
									<div class="flex flex-col gap-2">
										<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
											Bardic Performances ({resolvedPerformances.length})
										</span>
										{#each resolvedPerformances as perf (perf.name)}
											<div
												class="flex flex-col gap-1.5 rounded-xl border border-border bg-muted/20 p-2.5"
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
													<div class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs">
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
								{/if}
							{/if}
						</Tabs.Content>

						<!-- TAB 5: BIO & NOTES (Scrollable) -->
						<Tabs.Content
							value="bio"
							class="flex max-h-[calc(100dvh-var(--nav-height)-22rem)] min-h-72 flex-col gap-3.5 overflow-y-auto pt-2 pr-1"
						>
							<div
								class="grid grid-cols-2 gap-3 rounded-xl border border-border bg-muted/20 p-3 text-xs sm:grid-cols-4"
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
								<div class="flex flex-col gap-1 rounded-xl border border-border bg-muted/20 p-3">
									<span class="text-xs font-bold text-muted-foreground uppercase">Background</span>
									<p class="text-xs leading-relaxed whitespace-pre-line text-foreground">
										{sheet.bio.background}
									</p>
								</div>
							{/if}

							<div class="flex flex-col gap-1.5">
								<span class="text-xs font-bold text-muted-foreground uppercase">Session Notes</span>
								<Textarea
									rows={4}
									disabled={!canEdit}
									placeholder="Record quest notes, status reminders, or loot..."
									bind:value={build.bio.notes}
									onblur={() => void persistSheetState()}
								/>
							</div>
						</Tabs.Content>
					</Tabs.Root>
				</Card.Content>
			</Card.Root>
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
							class="h-full rounded-full bg-primary transition-all"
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

		<CompendiumEntrySheet
			bind:open={compendiumSheetOpen}
			type={compendiumSheetType}
			entry={compendiumSheetEntry}
		/>
	{/if}
</main>
