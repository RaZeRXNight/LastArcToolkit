<script lang="ts">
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
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		BookOpen01Icon,
		Delete02Icon,
		MinusSignIcon,
		PlusSignIcon,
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
		onAdjustGold: (delta: number) => void;
		onSetGold: (value: number) => void;
		onOpenBuySheet: () => void;
		onInspectEquipage: (item: CharacterEquipmentItem) => void;
		onAdjustQuantity: (index: number, delta: number) => void;
		onToggleEquip: (index: number) => void;
		onRemoveItem: (index: number) => void;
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
		onAdjustGold,
		onSetGold,
		onOpenBuySheet,
		onInspectEquipage,
		onAdjustQuantity,
		onToggleEquip,
		onRemoveItem,
		onToggleSituationalEffect
	}: Props = $props();

	let allowedEquipageLookup = $derived.by(() => {
		const ids: Record<number, true> = {};
		const nameCatKeys: Record<string, true> = {};
		for (const opt of allowedEquipage) {
			if (opt.id != null) ids[opt.id] = true;
			nameCatKeys[`${opt.category.trim().toLowerCase()}:${opt.name.trim().toLowerCase()}`] = true;
		}
		return { ids, nameCatKeys };
	});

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
		<div class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
			<div class="min-w-0">
				<div class="flex flex-wrap items-center gap-2">
					<Card.Title class="font-serif text-xl font-bold">
						Equipage ({sheet.equipment.items.length})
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
					<Button type="button" variant="default" size="sm" onclick={onOpenBuySheet}>
						<HugeiconsIcon icon={ShoppingBag01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Buy Equipment</span>
					</Button>
				{/if}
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
								<Button type="button" variant="default" size="sm" onclick={onOpenBuySheet}>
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
						{@const itemEffects = effectsBySource[`equipage:${item.name.toLowerCase()}`] ?? []}
						{@const outsideSources = isItemOutsideCharacterSources(item)}
						<div
							class="flex flex-col justify-between gap-2.5 rounded-xl border border-border/80 bg-muted/20 p-3.5 sm:flex-row sm:items-center"
						>
							<div class="flex min-w-0 flex-1 flex-col gap-1">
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
											onclick={() => onAdjustQuantity(idx, -1)}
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
											onclick={() => onAdjustQuantity(idx, 1)}
											aria-label={`Increase quantity of ${item.name}`}
										>
											<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
										</Button>
									</div>

									<Button
										type="button"
										variant={item.equipped ? 'secondary' : 'outline'}
										size="xs"
										onclick={() => onToggleEquip(idx)}
									>
										{item.equipped ? 'Unequip' : 'Equip'}
									</Button>

									<Button
										type="button"
										variant="ghost"
										size="icon-xs"
										class="text-muted-foreground hover:text-destructive"
										onclick={() => onRemoveItem(idx)}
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
