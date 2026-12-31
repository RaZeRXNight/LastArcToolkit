<script lang="ts">
	import {
		classifyShieldForWielder,
		classifyWeaponForWielder,
		ETHOS_SUGGESTIONS,
		KNOWN_WORLD_LANGUAGES,
		xpThresholdForLevel
	} from '#lib/characters/calculator.js';
	import { isShieldCategory } from '#lib/characters/equipSlots.js';
	import { previewEntryEffects } from '#lib/characters/effects.js';
	import type {
		AeonOption,
		CharacterBuildData,
		CharacterEquipmentItem,
		ClassOption,
		ClassRules,
		ComputedCharacterSheet,
		EquipageOption,
		MagickOption,
		PerformanceOption,
		RaceRules
	} from '#lib/characters/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { hasLearnedEntry, resolveScrollOrScoreTarget } from '#lib/shared/scrollLinks.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		FireIcon,
		MagicWand01Icon,
		MinusSignIcon,
		MusicNote01Icon,
		PlusSignIcon,
		Search01Icon,
		Shield01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onDestroy, untrack } from 'svelte';

	interface Props {
		step: 9 | 10;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedClass: ClassOption | null;
		classRules: ClassRules;
		raceRules: RaceRules;
		deferredLoading: boolean;
		totalEquipageCount: number;
		equipCategories: string[];
		filteredEquipage: EquipageOption[];
		filteredSpells: MagickOption[];
		filteredPerformances: PerformanceOption[];
		filteredAeons?: AeonOption[];
		totalAeonsCount?: number;
		bookNameById?: Record<string, string>;
		equipSectionTab: 'shop' | 'spells' | 'performances' | 'aeons';
		equipSearch: string;
		equipCategory: string;
		spellSearch: string;
		perfSearch: string;
		aeonSearch?: string;
		allowGmAeonPacts?: boolean;
		onInspectEquipage: (item: CharacterEquipmentItem | EquipageOption) => void;
		onInspectMagick: (spell: MagickOption) => void;
		onInspectPerformance: (perf: PerformanceOption) => void;
		onInspectAeon?: (aeon: AeonOption) => void;
		onAddEquipmentItem: (item: EquipageOption) => void;
		onUseScrollOrScore: (
			item: CharacterEquipmentItem | EquipageOption,
			inventoryIndex: number | null
		) => void;
		onUpdateEquipmentQuantity: (index: number, delta: number) => void;
		onToggleEquipmentEquipped: (index: number) => void;
		onToggleSpell: (name: string) => void;
		onTogglePerformance: (name: string) => void;
		onToggleAeon?: (name: string) => void;
		onToggleBonusLanguage: (lang: string) => void;
	}

	let {
		step,
		build,
		sheet,
		selectedClass,
		classRules,
		raceRules,
		deferredLoading,
		totalEquipageCount,
		equipCategories,
		filteredEquipage,
		filteredSpells,
		filteredPerformances,
		filteredAeons = [],
		totalAeonsCount = 0,
		bookNameById = {},
		equipSectionTab = $bindable<'shop' | 'spells' | 'performances' | 'aeons'>('shop'),
		equipSearch = $bindable(''),
		equipCategory = $bindable('all'),
		spellSearch = $bindable(''),
		perfSearch = $bindable(''),
		aeonSearch = $bindable(''),
		allowGmAeonPacts = $bindable(false),
		onInspectEquipage,
		onInspectMagick,
		onInspectPerformance,
		onInspectAeon,
		onAddEquipmentItem,
		onUseScrollOrScore,
		onUpdateEquipmentQuantity,
		onToggleEquipmentEquipped,
		onToggleSpell,
		onTogglePerformance,
		onToggleAeon,
		onToggleBonusLanguage
	}: Props = $props();

	const EQUIPAGE_PAGE_STEP = 20;
	const SCROLL_LOAD_THRESHOLD = 0.95;
	const SCROLL_LOAD_DEBOUNCE_MS = 180;

	let visibleEquipageLimit = $state(EQUIPAGE_PAGE_STEP);
	let loadingMoreEquipage = $state(false);
	let equipageViewport = $state<HTMLElement | null>(null);
	let loadMoreTimer: ReturnType<typeof setTimeout> | null = null;

	let showSourceBadge = $derived(Object.keys(bookNameById).length > 1);
	let visibleEquipage = $derived(filteredEquipage.slice(0, visibleEquipageLimit));
	let hasSpellsTab = $derived(sheet.spellbook.arcane_study_count > 0 || build.spells.length > 0);
	let hasPerformancesTab = $derived(
		sheet.spellbook.bardic_study_count > 0 || build.performances.length > 0
	);
	let hasAeonsTab = $derived(
		Boolean(sheet.spellbook.can_summon_aeons) || (build.aeons?.length ?? 0) > 0 || allowGmAeonPacts
	);
	let effectiveEquipTab = $derived<'shop' | 'spells' | 'performances' | 'aeons'>(
		equipSectionTab === 'spells' && !hasSpellsTab
			? 'shop'
			: equipSectionTab === 'performances' && !hasPerformancesTab
				? 'shop'
				: equipSectionTab === 'aeons' && !hasAeonsTab
					? 'shop'
					: equipSectionTab
	);
	let nonRacialBonusLanguageCount = $derived(
		build.bonus_languages.filter((lang) => !raceRules.known_languages.includes(lang)).length
	);

	function hasReachedLoadThreshold(el: HTMLElement): boolean {
		const maxScroll = el.scrollHeight - el.clientHeight;
		if (maxScroll <= 0) return true;
		return el.scrollTop / maxScroll >= SCROLL_LOAD_THRESHOLD;
	}

	function clearLoadMoreTimer() {
		if (loadMoreTimer) {
			clearTimeout(loadMoreTimer);
			loadMoreTimer = null;
		}
		loadingMoreEquipage = false;
	}

	function loadMoreEquipage() {
		clearLoadMoreTimer();
		visibleEquipageLimit = Math.min(
			filteredEquipage.length,
			visibleEquipageLimit + EQUIPAGE_PAGE_STEP
		);
	}

	function scheduleLoadMoreEquipage() {
		if (visibleEquipageLimit >= filteredEquipage.length || loadMoreTimer !== null) return;
		loadingMoreEquipage = true;
		loadMoreTimer = setTimeout(() => {
			loadMoreTimer = null;
			visibleEquipageLimit = Math.min(
				filteredEquipage.length,
				visibleEquipageLimit + EQUIPAGE_PAGE_STEP
			);
			loadingMoreEquipage = false;
		}, SCROLL_LOAD_DEBOUNCE_MS);
	}

	$effect(() => {
		void equipSearch;
		void equipCategory;
		void build.allow_uncommon_gear;
		clearLoadMoreTimer();
		visibleEquipageLimit = EQUIPAGE_PAGE_STEP;
		untrack(() => {
			if (equipageViewport) {
				equipageViewport.scrollTop = 0;
			}
		});
	});

	$effect(() => {
		const el = equipageViewport;
		if (!el) return;
		const handleScroll = () => {
			if (visibleEquipageLimit >= filteredEquipage.length) return;
			if (hasReachedLoadThreshold(el)) {
				scheduleLoadMoreEquipage();
			}
		};
		el.addEventListener('scroll', handleScroll, { passive: true });
		return () => el.removeEventListener('scroll', handleScroll);
	});

	$effect(() => {
		const el = equipageViewport;
		const currentLimit = visibleEquipageLimit;
		const total = filteredEquipage.length;
		if (!el || currentLimit >= total || loadingMoreEquipage) return;
		const rafId = requestAnimationFrame(() => {
			if (el.clientHeight > 0 && el.scrollHeight <= el.clientHeight + 4) {
				scheduleLoadMoreEquipage();
			}
		});
		return () => cancelAnimationFrame(rafId);
	});

	onDestroy(clearLoadMoreTimer);

	$effect(() => {
		if (effectiveEquipTab !== equipSectionTab) {
			equipSectionTab = effectiveEquipTab;
		}
	});
	let levelXpThreshold = $derived(xpThresholdForLevel(sheet.level));
	let halfLevelXpGold = $derived(sheet.level > 1 ? Math.floor(levelXpThreshold / 2) : 0);
</script>

{#if step === 9}
	<Card.Root class="builder-step-card-fill rounded-2xl border-border/80">
		<Card.Header class="shrink-0 pb-2">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<Card.Title class="font-serif text-lg font-bold">
					Step 9: Purchase Starting Equipment &amp; Repertoire
				</Card.Title>
				<div class="flex flex-wrap items-center gap-1.5 font-mono">
					<Badge variant={sheet.equipment.gold_remaining >= 0 ? 'default' : 'destructive'}>
						{sheet.equipment.gold_remaining.toLocaleString()} / {sheet.equipment.starting_gold.toLocaleString()}
						gp remaining
					</Badge>
					<Badge variant="outline">
						Bulk {sheet.equipment.bulk_total} / {sheet.equipment.bulk_limit}
					</Badge>
				</div>
			</div>
			<Card.Description class="text-xs">
				{#if sheet.level > 1}
					Starting gold: <strong>{sheet.equipment.starting_gold.toLocaleString()} gp</strong>
					{#if build.starting_gold_override != null}
						(custom override; rulebook default:
						{(classRules.starting_gold + halfLevelXpGold).toLocaleString()} gp =
						{classRules.starting_gold.toLocaleString()} gp {selectedClass?.name ?? 'Class'} +
						{halfLevelXpGold.toLocaleString()} gp from ½ of {levelXpThreshold.toLocaleString()} XP at
						Lv {sheet.level}).
					{:else}
						({classRules.starting_gold.toLocaleString()} gp {selectedClass?.name ?? 'Class'} +
						{halfLevelXpGold.toLocaleString()} gp from ½ of {levelXpThreshold.toLocaleString()} XP at
						Lv {sheet.level}).
					{/if}
					Higher-availability gear may be purchased at the GM’s discretion.
				{:else}
					Starting gold: <strong>{sheet.equipment.starting_gold.toLocaleString()} gp</strong>
					({selectedClass?.name ?? 'Class'}{build.starting_gold_override != null
						? ' · custom override'
						: ''}). At 1st level, characters may only purchase Common items.
				{/if}
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col gap-3">
			<!-- Current Inventory & Equipped Loadout -->
			<div class="flex shrink-0 flex-col gap-2 rounded-xl border border-border bg-muted/25 p-2.5">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<span class="text-xs font-bold text-foreground">
						Purchased Gear &amp; Loadout ({sheet.equipment.items.length} items)
					</span>
					<div class="flex flex-wrap items-center gap-1.5">
						{#if totalAeonsCount > 0 && !sheet.spellbook.can_summon_aeons}
							<Toggle
								variant="outline"
								size="sm"
								pressed={allowGmAeonPacts}
								onPressedChange={(v) => {
									allowGmAeonPacts = v;
									if (v) equipSectionTab = 'aeons';
								}}
								title="Enable Aeon / Primal pacts granted by your GM"
							>
								<HugeiconsIcon icon={FireIcon} strokeWidth={2} class="size-3.5" />
								<span class="text-xs">GM Aeon Pact</span>
							</Toggle>
						{/if}
						<Toggle
							variant="outline"
							size="sm"
							pressed={build.allow_uncommon_gear}
							onPressedChange={(v) => (build.allow_uncommon_gear = v)}
							title={sheet.level > 1
								? 'Characters starting above 1st level may purchase higher-availability gear at the GM’s discretion'
								: 'At 1st level, characters may only purchase Common items unless unlocked'}
						>
							<span class="text-xs">
								{build.allow_uncommon_gear
									? 'All Availabilities'
									: sheet.level === 1
										? 'Lv 1: Common Only'
										: 'Common Only (GM Discretion)'}
							</span>
						</Toggle>
					</div>
				</div>

				{#if sheet.equipment.items.length === 0}
					<p class="text-[11px] text-muted-foreground">
						No equipment purchased yet. Browse weapons, armour, shields, and gear below.
					</p>
				{:else}
					<div class="grid max-h-28 grid-cols-1 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2">
						{#each sheet.equipment.items as item, idx (`inv-${item.category}-${item.name}`)}
							{@const learnTarget = resolveScrollOrScoreTarget(item)}
							{@const isAlreadyLearned = learnTarget
								? hasLearnedEntry(
										learnTarget.kind === 'magick' ? build.spells : build.performances,
										learnTarget.name
									)
								: false}
							<div
								class="flex flex-col gap-2 rounded-lg border border-border bg-background px-2.5 py-2 sm:flex-row sm:items-center sm:justify-between sm:gap-1.5 sm:py-1.5"
							>
								<div class="flex min-w-0 flex-col">
									<div class="flex flex-wrap items-center gap-1">
										<button
											type="button"
											onclick={() => onInspectEquipage(item)}
											class="min-w-0 text-left text-xs font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary sm:truncate"
										>
											{item.name}
										</button>
										<Badge variant="outline" class="h-4 shrink-0 px-1 text-[9px]">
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

								<div class="flex shrink-0 items-center justify-end gap-1">
									{#if learnTarget}
										<Button
											type="button"
											variant={isAlreadyLearned ? 'secondary' : 'default'}
											size="xs"
											disabled={isAlreadyLearned}
											onclick={() => onUseScrollOrScore(item, idx)}
											title={isAlreadyLearned
												? `${learnTarget.name} is already learned`
												: `Use ${item.name} to learn ${learnTarget.name}`}
										>
											{isAlreadyLearned ? 'Learned' : 'Use'}
										</Button>
									{/if}
									<Button
										type="button"
										variant={item.equipped ? 'default' : 'outline'}
										size="xs"
										onclick={() => onToggleEquipmentEquipped(idx)}
									>
										{item.equipped ? 'Equipped' : 'Equip'}
									</Button>
									<Button
										type="button"
										variant="ghost"
										size="icon-xs"
										onclick={() => onUpdateEquipmentQuantity(idx, -1)}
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
										onclick={() => onUpdateEquipmentQuantity(idx, 1)}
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

			<!-- Section Tabs: Equipage Shop / Spells / Performances / Aeons -->
			<Tabs.Root
				class="min-h-0 flex-1"
				value={effectiveEquipTab}
				onValueChange={(v) => {
					if (v === 'shop' || v === 'spells' || v === 'performances' || v === 'aeons') {
						equipSectionTab = v;
					}
				}}
			>
				<Tabs.List
					class="flex h-auto w-full shrink-0 flex-wrap gap-1 sm:inline-flex sm:h-9 sm:w-fit sm:flex-nowrap sm:gap-0"
				>
					<Tabs.Trigger
						value="shop"
						class="min-w-0 flex-1 px-2.5 py-1.5 text-xs sm:flex-initial sm:px-3 sm:py-1 sm:text-sm"
					>
						<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
						<span class="truncate sm:hidden">Equipage ({filteredEquipage.length})</span>
						<span class="hidden sm:inline">Equipage Catalog ({filteredEquipage.length})</span>
					</Tabs.Trigger>
					{#if hasSpellsTab}
						<Tabs.Trigger
							value="spells"
							class="min-w-0 flex-1 px-2.5 py-1.5 text-xs sm:flex-initial sm:px-3 sm:py-1 sm:text-sm"
						>
							<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
							<span class="truncate sm:hidden">
								Spells ({build.spells.length}/{sheet.spellbook.max_spells_known})
							</span>
							<span class="hidden sm:inline">
								Known Spells ({build.spells.length}/{sheet.spellbook.max_spells_known})
							</span>
						</Tabs.Trigger>
					{/if}
					{#if hasPerformancesTab}
						<Tabs.Trigger
							value="performances"
							class="min-w-0 flex-1 px-2.5 py-1.5 text-xs sm:flex-initial sm:px-3 sm:py-1 sm:text-sm"
						>
							<HugeiconsIcon icon={MusicNote01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
							<span class="truncate sm:hidden">
								Perform. ({build.performances.length}/{sheet.spellbook.max_performances_known})
							</span>
							<span class="hidden sm:inline">
								Performances ({build.performances.length}/{sheet.spellbook.max_performances_known})
							</span>
						</Tabs.Trigger>
					{/if}
					{#if hasAeonsTab}
						<Tabs.Trigger
							value="aeons"
							class="min-w-0 flex-1 px-2.5 py-1.5 text-xs sm:flex-initial sm:px-3 sm:py-1 sm:text-sm"
						>
							<HugeiconsIcon icon={FireIcon} strokeWidth={2} class="size-3.5 shrink-0" />
							<span class="truncate">
								Aeons ({(build.aeons ?? []).length})
							</span>
						</Tabs.Trigger>
					{/if}
				</Tabs.List>

				<Tabs.Content value="shop" class="flex min-h-0 flex-1 flex-col gap-2.5 pt-2">
					<div class="grid shrink-0 grid-cols-1 gap-2 sm:grid-cols-12">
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
										<Select.Item value="all" label="All Categories">All Categories</Select.Item>
										{#each equipCategories as cat (cat)}
											<Select.Item value={cat} label={cat}>{cat}</Select.Item>
										{/each}
									</Select.Group>
								</Select.Content>
							</Select.Root>
						</div>
					</div>

					{#if deferredLoading && totalEquipageCount === 0}
						<div class="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground">
							<Spinner class="size-5 text-primary" />
							<span>Loading equipage catalog...</span>
						</div>
					{:else}
						<ScrollArea.Root
							bind:viewportRef={equipageViewport}
							type="auto"
							orientation="vertical"
							class="builder-step-scroll-list"
						>
							<div class="grid grid-cols-1 gap-2 p-0.5 sm:grid-cols-2">
								{#each visibleEquipage as item (item.id)}
									{@const isShield = isShieldCategory(item.category)}
									{@const wpnClass = classifyWeaponForWielder(item, sheet.stats.size)}
									{@const shdClass = isShield
										? classifyShieldForWielder(item, sheet.stats.size, sheet.attributes.str)
										: null}
									{@const eqEffects = previewEntryEffects({
										sourceType: 'equipage',
										name: item.name,
										description: item.description,
										special: item.effect,
										level: sheet.level,
										knownSkillNames: sheet.skills.list.map((s) => s.name)
									})}
									{@const learnTarget = resolveScrollOrScoreTarget(item)}
									{@const isAlreadyLearned = learnTarget
										? hasLearnedEntry(
												learnTarget.kind === 'magick' ? build.spells : build.performances,
												learnTarget.name
											)
										: false}
									<div
										class="flex flex-col justify-between gap-1.5 rounded-xl border border-border bg-card p-2.5"
									>
										<div class="flex flex-col gap-1">
											<div class="flex flex-wrap items-center justify-between gap-1.5">
												<button
													type="button"
													onclick={() => onInspectEquipage(item)}
													class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{item.name}
												</button>
												<div class="flex shrink-0 items-center gap-1">
													{#if learnTarget}
														<Button
															type="button"
															variant={isAlreadyLearned ? 'secondary' : 'default'}
															size="xs"
															disabled={isAlreadyLearned}
															onclick={() => onUseScrollOrScore(item, null)}
															title={isAlreadyLearned
																? `${learnTarget.name} is already learned`
																: `Use ${item.name} to learn ${learnTarget.name}`}
														>
															<HugeiconsIcon
																icon={learnTarget.kind === 'performances'
																	? MusicNote01Icon
																	: MagicWand01Icon}
																strokeWidth={2}
																data-icon="inline-start"
															/>
															<span>{isAlreadyLearned ? 'Learned' : 'Use'}</span>
														</Button>
													{/if}
													<Button
														type="button"
														variant="outline"
														size="xs"
														onclick={() => onAddEquipmentItem(item)}
													>
														<HugeiconsIcon
															icon={PlusSignIcon}
															strokeWidth={2}
															data-icon="inline-start"
														/>
														<span class="font-mono">Buy ({item.cost_value} gp)</span>
													</Button>
												</div>
											</div>
											<div class="flex flex-wrap gap-1 text-[10px]">
												<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
													{item.category}
												</Badge>
												{#if showSourceBadge && bookNameById[item.source_id]}
													<Badge
														variant="outline"
														class="h-4 px-1.5 text-[10px] text-muted-foreground"
													>
														{bookNameById[item.source_id]}
													</Badge>
												{/if}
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
												{#if shdClass}
													<Badge
														variant="secondary"
														class="h-4 px-1.5 text-[10px]"
														title={`${shdClass.size_label}: uses ${shdClass.allowed_skills.join(' or ')} (${shdClass.hands_required}H)`}
													>
														{shdClass.size_label} · {shdClass.bulk_label}
													</Badge>
													{#if item.attack_bonus && item.attack_bonus.trim() !== '-'}
														<Badge variant="secondary" class="h-4 px-1.5 font-mono text-[10px]">
															{item.attack_bonus} Block
														</Badge>
													{/if}
													{#if !sheet.equipment.shield_proficient}
														<Badge
															variant="outline"
															class="h-4 border-amber-500/50 bg-amber-500/10 px-1.5 text-[10px] text-amber-800 dark:text-amber-300"
															title="Not proficient with shields (-5 to shield checks, -10 cumulative block penalty)"
														>
															Not Proficient
														</Badge>
													{/if}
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
												{#each eqEffects as eff (eff.id)}
													<Badge
														variant={eff.active ? 'default' : 'outline'}
														class="h-4 px-1.5 font-mono text-[10px]"
														title={eff.condition ?? 'Applies while equipped'}
													>
														{eff.active ? eff.label : `Situational: ${eff.label}`}
													</Badge>
												{/each}
											</div>
											{#if item.description}
												<p class="line-clamp-1 text-[11px] text-muted-foreground">
													{item.description}
												</p>
											{/if}
										</div>
									</div>
								{/each}
								{#if filteredEquipage.length > visibleEquipageLimit}
									<div
										class="col-span-full flex items-center justify-center gap-2 py-2.5 text-xs text-muted-foreground"
									>
										{#if loadingMoreEquipage}
											<Spinner class="size-4 text-primary" />
											<span>Loading more equipage...</span>
										{:else}
											<span>
												Showing {visibleEquipage.length} of {filteredEquipage.length} items
											</span>
											<Button type="button" variant="outline" size="xs" onclick={loadMoreEquipage}>
												Load more
											</Button>
										{/if}
									</div>
								{/if}
							</div>
						</ScrollArea.Root>
					{/if}
				</Tabs.Content>

				{#if hasSpellsTab}
					<Tabs.Content value="spells" class="flex min-h-0 flex-1 flex-col gap-2.5 pt-2">
						<div
							class="flex shrink-0 flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between"
						>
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
							<InputGroup.Root class="w-full sm:max-w-xs sm:flex-1">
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
						<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-list">
							<div class="grid grid-cols-1 gap-2 p-0.5 sm:grid-cols-2">
								{#each filteredSpells as spell (spell.id)}
									{@const isLearned = build.spells.includes(spell.name)}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-xl border p-2.5',
											isLearned ? 'border-primary bg-primary/10' : 'border-border bg-card'
										)}
									>
										<div class="flex min-w-0 flex-col">
											<div class="flex flex-wrap items-center gap-1.5">
												<button
													type="button"
													onclick={() => onInspectMagick(spell)}
													class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{spell.name}
												</button>
												{#if spell.school}
													<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
														{spell.school}
													</Badge>
												{/if}
												{#if showSourceBadge && bookNameById[spell.source_id]}
													<Badge
														variant="outline"
														class="h-4 px-1.5 text-[10px] text-muted-foreground"
													>
														{bookNameById[spell.source_id]}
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
											onclick={() => onToggleSpell(spell.name)}
										>
											{isLearned ? 'Learned' : 'Learn'}
										</Button>
									</div>
								{/each}
							</div>
						</ScrollArea.Root>
					</Tabs.Content>
				{/if}

				{#if hasPerformancesTab}
					<Tabs.Content value="performances" class="flex min-h-0 flex-1 flex-col gap-2.5 pt-2">
						<div
							class="flex shrink-0 flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between"
						>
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
							<InputGroup.Root class="w-full sm:max-w-xs sm:flex-1">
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
						<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-list">
							<div class="grid grid-cols-1 gap-2 p-0.5 sm:grid-cols-2">
								{#each filteredPerformances as perf (perf.id)}
									{@const isLearned = build.performances.includes(perf.name)}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-xl border p-2.5',
											isLearned ? 'border-primary bg-primary/10' : 'border-border bg-card'
										)}
									>
										<div class="flex min-w-0 flex-col">
											<div class="flex flex-wrap items-center gap-1.5">
												<button
													type="button"
													onclick={() => onInspectPerformance(perf)}
													class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{perf.name}
												</button>
												{#if showSourceBadge && bookNameById[perf.source_id]}
													<Badge
														variant="outline"
														class="h-4 px-1.5 text-[10px] text-muted-foreground"
													>
														{bookNameById[perf.source_id]}
													</Badge>
												{/if}
											</div>
											<span class="line-clamp-1 text-[11px] text-muted-foreground">
												{perf.description ?? ''}
											</span>
										</div>
										<Button
											type="button"
											variant={isLearned ? 'default' : 'outline'}
											size="xs"
											onclick={() => onTogglePerformance(perf.name)}
										>
											{isLearned ? 'Learned' : 'Learn'}
										</Button>
									</div>
								{/each}
							</div>
						</ScrollArea.Root>
					</Tabs.Content>
				{/if}

				{#if hasAeonsTab}
					<Tabs.Content value="aeons" class="flex min-h-0 flex-1 flex-col gap-2.5 pt-2">
						<div
							class="flex shrink-0 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between"
						>
							<p class="min-w-0 text-xs text-muted-foreground">
								Bind Primals &amp; Special Summons for which your hero holds an idol or GM-granted
								pact.
							</p>
							<InputGroup.Root class="w-full shrink-0 sm:w-64">
								<InputGroup.Addon align="inline-start">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</InputGroup.Addon>
								<InputGroup.Input
									type="search"
									placeholder="Search aeons, affinity, idol..."
									bind:value={aeonSearch}
								/>
							</InputGroup.Root>
						</div>

						{#if filteredAeons.length === 0}
							<div
								class="rounded-xl border border-dashed border-border p-8 text-center text-xs text-muted-foreground"
							>
								No Aeons available in your currently enabled source books.
							</div>
						{:else}
							<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-list">
								<div class="grid grid-cols-1 gap-2 p-0.5 sm:grid-cols-2">
									{#each filteredAeons as aeon (aeon.id)}
										{@const isBound = (build.aeons ?? []).some(
											(a) => a.toLowerCase() === aeon.name.toLowerCase()
										)}
										<div
											class={cn(
												'flex items-start justify-between gap-2 rounded-xl border p-2.5',
												isBound ? 'border-primary bg-primary/10' : 'border-border bg-card'
											)}
										>
											<div class="flex min-w-0 flex-col gap-1">
												<div class="flex flex-wrap items-center gap-1.5">
													<button
														type="button"
														onclick={() => onInspectAeon?.(aeon)}
														class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
													>
														{aeon.name}
													</button>
													{#if aeon.affinity}
														<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
															{aeon.affinity}
														</Badge>
													{/if}
													{#if aeon.summon_cost}
														<Badge
															variant="outline"
															class="h-auto max-w-full px-1.5 py-0.5 font-mono text-[10px] leading-tight whitespace-normal"
														>
															{aeon.summon_cost}
														</Badge>
													{/if}
												</div>
												{#if aeon.idol_name}
													<span class="text-[11px] font-medium text-muted-foreground">
														Idol: {aeon.idol_name}
														{aeon.idol_availability ? ` (${aeon.idol_availability})` : ''}
													</span>
												{/if}
												{#if aeon.description}
													<span class="line-clamp-2 text-[11px] text-muted-foreground">
														{aeon.description}
													</span>
												{/if}
											</div>
											<Button
												type="button"
												variant={isBound ? 'default' : 'outline'}
												size="xs"
												onclick={() => onToggleAeon?.(aeon.name)}
											>
												{isBound ? 'Bound' : 'Bind'}
											</Button>
										</div>
									{/each}
								</div>
							</ScrollArea.Root>
						{/if}
					</Tabs.Content>
				{/if}
			</Tabs.Root>
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root class="rounded-2xl border-border/80">
		<Card.Header>
			<Card.Title class="font-serif text-xl font-bold">Step 10: Finishing Touches</Card.Title>
			<Card.Description>
				Give your character an ethos appropriate to their morals and values, name your character,
				select bonus languages, and detail their appearance and background.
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
					<Field.FieldLabel for="finish-char-ethos">Ethos (Morals &amp; Values)</Field.FieldLabel>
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

			<div class="flex flex-col gap-2 rounded-2xl border border-border bg-muted/25 p-4">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<span class="text-xs font-bold uppercase">Known Languages</span>
					<Badge variant="secondary" class="font-mono text-xs">
						Bonus Languages (Int + Linguist): {nonRacialBonusLanguageCount} / {sheet.bio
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
							onclick={() => onToggleBonusLanguage(lang)}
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
