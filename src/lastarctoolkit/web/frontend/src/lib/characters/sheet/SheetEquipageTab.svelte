<script lang="ts">
	import { isShieldCategory } from '#lib/characters/equipSlots.js';
	import type {
		CharacterEffect,
		CharacterEquipmentItem,
		ComputedCharacterSheet,
		EquipageOption
	} from '#lib/characters/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import {
		EQUIPAGE_SLOT_FILTERS,
		countEquipmentBySlotFilter,
		filterCharacterEquipment,
		getEquipageFilterLabel,
		resolveBuySheetCategoryForFilter,
		type EquipageEquippedFilter,
		type EquipageTabFilter
	} from '#lib/shared/equipageFilters.js';
	import { hasLearnedEntry, resolveScrollOrScoreTarget } from '#lib/shared/scrollLinks.js';
	import ShieldRulesDisplay from '#lib/shared/ShieldRulesDisplay.svelte';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveEquipageWeaponRange } from '#lib/shared/weaponRanges.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		BookOpen01Icon,
		Cancel01Icon,
		Delete02Icon,
		MagicWand01Icon,
		MinusSignIcon,
		MusicNote01Icon,
		PlusSignIcon,
		RefreshIcon,
		Search01Icon,
		ShoppingBag01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		sheet: ComputedCharacterSheet;
		canEdit: boolean;
		effectsBySource: Record<string, CharacterEffect[]>;
		sourceRestricted: boolean;
		sourceScopeLabel: string | null;
		enabledSourceNames: string[];
		noSourcesEnabled: boolean;
		allowedEquipage: EquipageOption[];
		equipageCatalogLoaded: boolean;
		knownSpells?: string[];
		knownPerformances?: string[];
		activeFilter?: EquipageTabFilter;
		onAdjustGold: (delta: number) => void;
		onSetGold: (value: number) => void;
		onOpenBuySheet: (initialCategory?: string | null) => void;
		onInspectEquipage: (item: CharacterEquipmentItem) => void;
		onAdjustQuantity: (index: number, delta: number) => void;
		onToggleEquip: (index: number) => void;
		onRemoveItem: (index: number) => void;
		onUseScrollOrScore?: (index: number) => void;
		onToggleSituationalEffect: (effectId: string) => void;
	}

	let {
		sheet,
		canEdit,
		effectsBySource,
		sourceRestricted,
		sourceScopeLabel,
		enabledSourceNames,
		noSourcesEnabled,
		allowedEquipage,
		equipageCatalogLoaded,
		knownSpells = [],
		knownPerformances = [],
		activeFilter = $bindable<EquipageTabFilter>('all'),
		onAdjustGold,
		onSetGold,
		onOpenBuySheet,
		onInspectEquipage,
		onAdjustQuantity,
		onToggleEquip,
		onRemoveItem,
		onUseScrollOrScore,
		onToggleSituationalEffect
	}: Props = $props();

	let searchQuery = $state('');
	let equippedFilter = $state<EquipageEquippedFilter>('all');

	let allowedEquipageLookup = $derived.by(() => {
		const ids: Record<number, true> = {};
		const nameCatKeys: Record<string, true> = {};
		for (const opt of allowedEquipage) {
			if (opt.id != null) ids[opt.id] = true;
			nameCatKeys[`${opt.category.trim().toLowerCase()}:${opt.name.trim().toLowerCase()}`] = true;
		}
		return { ids, nameCatKeys };
	});

	let slotCounts = $derived(countEquipmentBySlotFilter(sheet.equipment.items));

	let ownedCategories = $derived.by(() => {
		const seen: Record<string, true> = {};
		const list: string[] = [];
		for (const item of sheet.equipment.items) {
			const cat = (item.category ?? '').trim();
			if (!cat) continue;
			const key = cat.toLowerCase();
			if (seen[key]) continue;
			seen[key] = true;
			list.push(cat);
		}
		return list.sort((a, b) => a.localeCompare(b));
	});

	let filteredItems = $derived(
		filterCharacterEquipment(sheet.equipment.items, {
			filter: activeFilter,
			searchQuery,
			equippedFilter
		})
	);

	let hasActiveFilters = $derived(
		activeFilter !== 'all' || searchQuery.trim().length > 0 || equippedFilter !== 'all'
	);

	let activeFilterLabel = $derived(getEquipageFilterLabel(activeFilter));

	let buySheetCategory = $derived(resolveBuySheetCategoryForFilter(activeFilter));

	let selectedCategoryValue = $derived(
		activeFilter.startsWith('category:') ? activeFilter.slice('category:'.length) : '__all__'
	);

	function resetFilters() {
		activeFilter = 'all';
		searchQuery = '';
		equippedFilter = 'all';
	}

	function isItemOutsideCharacterSources(item: CharacterEquipmentItem): boolean {
		if (!sourceRestricted || !equipageCatalogLoaded) return false;
		if (noSourcesEnabled) return true;
		if (item.id != null && allowedEquipageLookup.ids[item.id]) return false;
		const key = `${(item.category ?? '').trim().toLowerCase()}:${item.name.trim().toLowerCase()}`;
		return !allowedEquipageLookup.nameCatKeys[key];
	}
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<div class="flex flex-col gap-3">
			<div class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
				<div class="min-w-0">
					<div class="flex flex-wrap items-center gap-2">
						<Card.Title class="font-serif text-xl font-bold">
							Equipage ({hasActiveFilters
								? `${filteredItems.length} / ${sheet.equipment.items.length}`
								: sheet.equipment.items.length})
						</Card.Title>
						{#if sourceScopeLabel}
							<Badge
								variant={noSourcesEnabled ? 'destructive' : 'outline'}
								title={enabledSourceNames.length > 0
									? `Equipment catalog scoped to: ${enabledSourceNames.join(', ')}`
									: 'No source books enabled for this character'}
								class="max-w-52 gap-1 font-mono text-[10px]"
							>
								<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-3 shrink-0" />
								<span class="truncate">{sourceScopeLabel}</span>
							</Badge>
						{/if}
					</div>
					<Card.Description class="font-mono text-xs tabular-nums">
						Bulk:
						<strong class="text-foreground">
							{sheet.equipment.bulk_total} / {sheet.equipment.bulk_limit}
						</strong>
						· ACP <strong class="text-foreground">-{sheet.equipment.effective_acp}</strong>
					</Card.Description>
				</div>

				<!-- Gil & Buy Equipment Controls -->
				<div class="flex flex-wrap items-center justify-between gap-2 sm:justify-end">
					<div
						class="flex min-w-0 items-center gap-1.5 rounded-xl border border-border bg-muted/30 px-2.5 py-1.5 text-xs"
					>
						<span class="shrink-0 font-semibold text-muted-foreground">Gil:</span>
						{#if canEdit}
							<Button
								type="button"
								variant="outline"
								size="icon-xs"
								onclick={() => onAdjustGold(-10)}
								aria-label="Subtract 10 gil"
							>
								<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
							</Button>
							<Input
								type="number"
								min="0"
								value={sheet.play_state.gold_current}
								onchange={(e) => {
									const val = Number.parseInt((e.currentTarget as HTMLInputElement).value, 10);
									if (!Number.isNaN(val)) {
										onSetGold(Math.max(0, val));
									}
								}}
								class="h-7 w-20 font-mono text-xs font-bold tabular-nums"
								aria-label="Current gil"
							/>
							<Button
								type="button"
								variant="outline"
								size="icon-xs"
								onclick={() => onAdjustGold(10)}
								aria-label="Add 10 gil"
							>
								<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
							</Button>
							<span class="shrink-0 font-mono text-xs text-muted-foreground">gil</span>
						{:else}
							<strong class="font-mono text-sm text-foreground tabular-nums">
								{sheet.play_state.gold_current.toLocaleString()} gil
							</strong>
						{/if}
					</div>

					{#if canEdit}
						<Button
							type="button"
							variant="default"
							size="sm"
							onclick={() => onOpenBuySheet(buySheetCategory)}
						>
							<HugeiconsIcon icon={ShoppingBag01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>{buySheetCategory ? `Buy ${buySheetCategory}` : 'Buy Equipment'}</span>
						</Button>
					{/if}
				</div>
			</div>

			<!-- Slot / Type Quick Filter Pills & Equipped Status Toggle -->
			<div class="flex flex-col gap-2">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div
						role="group"
						aria-label="Filter equipment by type"
						class="flex flex-wrap items-center gap-1"
					>
						{#each EQUIPAGE_SLOT_FILTERS as filterDef (filterDef.id)}
							{@const isSelected = activeFilter === filterDef.id}
							{@const count = slotCounts[filterDef.id]}
							<button
								type="button"
								aria-pressed={isSelected}
								onclick={() => (activeFilter = filterDef.id)}
								class={cn(
									'inline-flex items-center gap-1 rounded-full border px-2.5 py-1 font-mono text-[11px] font-semibold transition-all duration-150',
									isSelected
										? 'border-primary bg-primary text-primary-foreground shadow-2xs'
										: 'border-border/80 bg-background/70 text-muted-foreground hover:border-primary/50 hover:bg-muted/50 hover:text-foreground'
								)}
							>
								<span>{filterDef.shortLabel}</span>
								<span
									class={cn('text-[10px] tabular-nums', isSelected ? 'opacity-90' : 'opacity-70')}
								>
									{count}
								</span>
							</button>
						{/each}
					</div>

					<div
						role="group"
						aria-label="Filter equipment by equipped status"
						class="flex items-center gap-0.5 rounded-full border border-border bg-muted/35 p-0.5"
					>
						{#each [{ id: 'all' as const, label: 'All' }, { id: 'equipped' as const, label: 'Equipped' }, { id: 'unequipped' as const, label: 'Stowed' }] as statusOpt (statusOpt.id)}
							<button
								type="button"
								aria-pressed={equippedFilter === statusOpt.id}
								onclick={() => (equippedFilter = statusOpt.id)}
								class={cn(
									'rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition-all duration-150',
									equippedFilter === statusOpt.id
										? 'bg-secondary text-secondary-foreground shadow-2xs'
										: 'text-muted-foreground hover:bg-muted/60 hover:text-foreground'
								)}
							>
								{statusOpt.label}
							</button>
						{/each}
					</div>
				</div>

				<!-- Search Input + Optional Exact Category Select -->
				<div class="flex flex-col gap-2 sm:flex-row sm:items-center">
					<InputGroup.Root class="min-w-0 flex-1">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder={activeFilter === 'all'
								? 'Search equipment by name, category, effect, or description...'
								: `Search within ${activeFilterLabel.toLowerCase()}...`}
							bind:value={searchQuery}
							aria-label="Search character equipment"
						/>
						{#if searchQuery}
							<InputGroup.Addon align="inline-end">
								<InputGroup.Button
									type="button"
									variant="ghost"
									size="icon-xs"
									onclick={() => (searchQuery = '')}
									aria-label="Clear equipment search"
								>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
								</InputGroup.Button>
							</InputGroup.Addon>
						{/if}
					</InputGroup.Root>

					{#if ownedCategories.length > 1}
						<div class="w-full sm:w-44 sm:shrink-0">
							<Select.Root
								type="single"
								value={selectedCategoryValue}
								onValueChange={(val) => {
									if (!val || val === '__all__') {
										activeFilter = 'all';
									} else {
										activeFilter = `category:${val}`;
									}
								}}
							>
								<Select.Trigger
									size="sm"
									class="w-full text-xs"
									aria-label="Filter by exact category"
								>
									<span
										class={cn(
											'truncate',
											selectedCategoryValue === '__all__' && 'text-muted-foreground'
										)}
									>
										{selectedCategoryValue === '__all__' ? 'Category: Any' : selectedCategoryValue}
									</span>
								</Select.Trigger>
								<Select.Content class="max-h-64">
									<Select.Group>
										<Select.Item value="__all__" label="All Categories">All Categories</Select.Item>
										{#each ownedCategories as cat (cat)}
											<Select.Item value={cat} label={cat}>{cat}</Select.Item>
										{/each}
									</Select.Group>
								</Select.Content>
							</Select.Root>
						</div>
					{/if}

					{#if hasActiveFilters}
						<Button
							type="button"
							variant="ghost"
							size="xs"
							onclick={resetFilters}
							class="shrink-0 self-end sm:self-center"
						>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Reset</span>
						</Button>
					{/if}
				</div>
			</div>
		</div>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-2.5 p-4 sm:p-5">
				{#if noSourcesEnabled}
					<Alert.Root>
						<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
						<Alert.Title>No source books enabled</Alert.Title>
						<Alert.Description>
							This character currently has 0 enabled source books. Enable one or more rulebooks in
							the Character Builder to browse and buy equipage.
						</Alert.Description>
					</Alert.Root>
				{/if}
				{#if sheet.equipment.items.length === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Title>No equipment recorded</Empty.Title>
							<Empty.Description>
								Buy equipment from the compendium or open the Character Builder to add weapons,
								armour, and gear.
							</Empty.Description>
						</Empty.Header>
						{#if canEdit}
							<Empty.Content>
								<Button
									type="button"
									variant="default"
									size="sm"
									onclick={() => onOpenBuySheet(buySheetCategory)}
								>
									<HugeiconsIcon
										icon={ShoppingBag01Icon}
										strokeWidth={2}
										data-icon="inline-start"
									/>
									<span>{buySheetCategory ? `Buy ${buySheetCategory}` : 'Buy Equipment'}</span>
								</Button>
							</Empty.Content>
						{/if}
					</Empty.Root>
				{:else if filteredItems.length === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No matching {activeFilterLabel.toLowerCase()}</Empty.Title>
							<Empty.Description>
								No equipment in your inventory matched the active filter{searchQuery.trim()
									? ` and search "${searchQuery.trim()}"`
									: ''}.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<div class="flex flex-wrap items-center justify-center gap-2">
								<Button type="button" variant="outline" size="sm" onclick={resetFilters}>
									<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
									<span>Reset Filters</span>
								</Button>
								{#if canEdit}
									<Button
										type="button"
										variant="default"
										size="sm"
										onclick={() => onOpenBuySheet(buySheetCategory)}
									>
										<HugeiconsIcon
											icon={ShoppingBag01Icon}
											strokeWidth={2}
											data-icon="inline-start"
										/>
										<span>{buySheetCategory ? `Buy ${buySheetCategory}` : 'Buy Equipment'}</span>
									</Button>
								{/if}
							</div>
						</Empty.Content>
					</Empty.Root>
				{:else}
					{#each filteredItems as entry (`sheet-eq-${entry.index}-${entry.item.category}-${entry.item.name}`)}
						{@const item = entry.item}
						{@const itemEffects = effectsBySource[`equipage:${item.name.toLowerCase()}`] ?? []}
						{@const outsideSources = isItemOutsideCharacterSources(item)}
						{@const isShield = isShieldCategory(item.category)}
						{@const learnTarget = resolveScrollOrScoreTarget(item)}
						{@const isAlreadyLearned = learnTarget
							? hasLearnedEntry(
									learnTarget.kind === 'magick' ? knownSpells : knownPerformances,
									learnTarget.name
								)
							: false}
						{@const weaponRange = resolveEquipageWeaponRange(
							{
								name: item.name,
								category: item.category,
								size: item.size,
								description: item.description
							},
							{ wielderSize: sheet.stats.size }
						)}
						<div
							class="flex flex-col justify-between gap-2.5 rounded-xl border border-border/80 bg-muted/20 p-3.5 sm:flex-row sm:items-center"
						>
							<div class="flex min-w-0 flex-1 flex-col gap-1.5">
								<div class="flex flex-wrap items-center gap-1.5">
									<button
										type="button"
										onclick={() => onInspectEquipage(item)}
										class="min-w-0 text-left text-sm font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
									>
										{item.name}
										{item.quantity > 1 ? `×${item.quantity}` : ''}
									</button>
									<Badge variant="outline" class="shrink-0 text-[10px]">{item.category}</Badge>
									{#if item.equipped}
										<Badge variant="default" class="shrink-0 text-[10px]">Equipped</Badge>
									{/if}
									{#if isShield && !sheet.equipment.shield_proficient}
										<Badge
											variant="outline"
											title="Not proficient with shields: -5 to shield checks and -10 cumulative block penalty"
											class="shrink-0 border-amber-500/50 bg-amber-500/10 text-[10px] text-amber-800 dark:text-amber-300"
										>
											Not Proficient
										</Badge>
									{/if}
									{#if outsideSources}
										<Badge
											variant="outline"
											title="This item is not in the character's currently enabled source books."
											class="shrink-0 border-amber-500/50 bg-amber-500/10 text-[10px] text-amber-800 dark:text-amber-300"
										>
											Outside Sources
										</Badge>
									{/if}
								</div>

								{#if weaponRange}
									<WeaponRangeDisplay profile={weaponRange} variant="compact" />
								{/if}

								{#if isShield}
									<ShieldRulesDisplay
										size={item.size}
										wielderSize={sheet.stats.size}
										wielderStr={sheet.attributes.str}
										variant="compact"
									/>
								{/if}

								{#if itemEffects.length > 0}
									<div class="flex flex-wrap items-center gap-1 pt-0.5">
										{#each itemEffects as eff (eff.id)}
											{#if eff.toggleable && canEdit}
												<button
													type="button"
													onclick={() => onToggleSituationalEffect(eff.id)}
													title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
													class={cn(
														'inline-flex h-5 items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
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
													class="h-5 px-2 font-mono text-[10px]"
													title={eff.condition ?? 'Applied while equipped'}
												>
													{eff.active ? eff.label : `Situational: ${eff.label}`}
												</Badge>
											{/if}
										{/each}
									</div>
								{/if}

								{#if item.description}
									<p class="text-xs leading-relaxed break-words text-muted-foreground">
										{item.description}
									</p>
								{/if}
							</div>

							{#if canEdit}
								<div class="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
									<div
										class="flex items-center gap-1 rounded-lg border border-border bg-background/60 px-1 py-0.5"
									>
										<Button
											type="button"
											variant="ghost"
											size="icon-xs"
											disabled={item.quantity <= 1}
											onclick={() => onAdjustQuantity(entry.index, -1)}
											aria-label={`Decrease quantity of ${item.name}`}
										>
											<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
										</Button>
										<span
											class="min-w-5 text-center font-mono text-xs font-semibold text-foreground tabular-nums"
										>
											{item.quantity}
										</span>
										<Button
											type="button"
											variant="ghost"
											size="icon-xs"
											onclick={() => onAdjustQuantity(entry.index, 1)}
											aria-label={`Increase quantity of ${item.name}`}
										>
											<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
										</Button>
									</div>

									{#if learnTarget && onUseScrollOrScore}
										<Button
											type="button"
											variant={isAlreadyLearned ? 'secondary' : 'default'}
											size="xs"
											disabled={isAlreadyLearned}
											onclick={() => onUseScrollOrScore(entry.index)}
											title={isAlreadyLearned
												? `${learnTarget.name} is already learned`
												: `Use ${item.name} to learn ${learnTarget.name}`}
											aria-label={isAlreadyLearned
												? `${learnTarget.name} already learned`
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
										variant={item.equipped ? 'secondary' : 'outline'}
										size="xs"
										onclick={() => onToggleEquip(entry.index)}
									>
										{item.equipped ? 'Unequip' : 'Equip'}
									</Button>

									<Button
										type="button"
										variant="ghost"
										size="icon-xs"
										class="text-muted-foreground hover:text-destructive"
										onclick={() => onRemoveItem(entry.index)}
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
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
