<script module lang="ts">
	import type {
		ComputedCharacterSheet,
		MagickOption,
		PerformanceOption
	} from '#lib/characters/types.js';
	import type { LearnableRepertoireKind } from '#lib/shared/scrollLinks.js';

	export interface KnownRepertoireChoice {
		name: string;
		subtitle?: string;
		badge?: string;
		secondaryBadge?: string;
	}

	export interface LearnSpellSourceItem {
		name: string;
		category: string;
		consumeEquipmentIndex: number | null;
		remainingAfterUse?: number;
	}

	export interface LearnSpellRequest {
		kind: LearnableRepertoireKind;
		name: string;
		school?: string;
		mpCost?: number;
		castingTime?: string;
		check?: string;
		description?: string;
		currentCount: number;
		maxAllowed: number;
		existingEntries: KnownRepertoireChoice[];
		sourceItem?: LearnSpellSourceItem | null;
	}

	export function buildLearnSpellRequest(params: {
		kind: LearnableRepertoireKind;
		name: string;
		fallbackSchool?: string;
		sheet: ComputedCharacterSheet;
		magickCatalog: readonly MagickOption[];
		performancesCatalog: readonly PerformanceOption[];
		sourceItem?: LearnSpellSourceItem | null;
	}): LearnSpellRequest {
		const {
			kind,
			name,
			fallbackSchool,
			sheet,
			magickCatalog,
			performancesCatalog,
			sourceItem = null
		} = params;
		const cleanName = name.trim();
		const lowName = cleanName.toLowerCase();

		if (kind === 'magick') {
			const matched = magickCatalog.find((m) => m.name.trim().toLowerCase() === lowName);
			const existingEntries: KnownRepertoireChoice[] = sheet.spellbook.spells.map((knownName) => {
				const knownMatch = magickCatalog.find(
					(m) => m.name.trim().toLowerCase() === knownName.trim().toLowerCase()
				);
				return {
					name: knownMatch?.name ?? knownName,
					badge: knownMatch?.school,
					secondaryBadge: knownMatch?.mp_cost != null ? `${knownMatch.mp_cost} MP` : undefined,
					subtitle: knownMatch?.description
				};
			});

			return {
				kind: 'magick',
				name: matched?.name ?? cleanName,
				school: matched?.school ?? fallbackSchool,
				mpCost: matched?.mp_cost,
				castingTime: matched?.time,
				description: matched?.description,
				currentCount: sheet.spellbook.spells.length,
				maxAllowed: sheet.spellbook.max_spells_known,
				existingEntries,
				sourceItem
			};
		}

		const matched = performancesCatalog.find((p) => p.name.trim().toLowerCase() === lowName);
		const existingEntries: KnownRepertoireChoice[] = sheet.spellbook.performances.map(
			(knownName) => {
				const knownMatch = performancesCatalog.find(
					(p) => p.name.trim().toLowerCase() === knownName.trim().toLowerCase()
				);
				return {
					name: knownMatch?.name ?? knownName,
					subtitle: knownMatch?.description || knownMatch?.check
				};
			}
		);

		return {
			kind: 'performances',
			name: matched?.name ?? cleanName,
			check: matched?.check,
			description: matched?.description,
			currentCount: sheet.spellbook.performances.length,
			maxAllowed: sheet.spellbook.max_performances_known,
			existingEntries,
			sourceItem
		};
	}
</script>

<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import * as AlertDialog from '#lib/components/ui/alert-dialog/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		CircleIcon,
		MagicWand01Icon,
		MusicNote01Icon,
		RefreshIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		open: boolean;
		session: number;
		request: LearnSpellRequest | null;
		onConfirm: (overrideName: string | null) => void;
		onCancel?: () => void;
	}

	let { open = $bindable(false), session, request, onConfirm, onCancel }: Props = $props();

	let selectionState = $state<{ session: number; name: string } | null>(null);

	let isPerformance = $derived(request?.kind === 'performances');
	let noun = $derived(isPerformance ? 'Performance' : 'Spell');
	let nounLower = $derived(isPerformance ? 'performance' : 'spell');
	let studyLabel = $derived(isPerformance ? 'Bardic Study' : 'Arcane Study');
	let HeaderIcon = $derived(isPerformance ? MusicNote01Icon : MagicWand01Icon);

	let requiresOverride = $derived(
		Boolean(
			request && request.currentCount >= request.maxAllowed && request.existingEntries.length > 0
		)
	);

	let hasNoStudySlots = $derived(
		Boolean(request && request.maxAllowed <= 0 && request.existingEntries.length === 0)
	);

	let selectedOverride = $derived.by(() => {
		if (!request || !requiresOverride || request.existingEntries.length === 0) return null;
		if (selectionState?.session === session) {
			const matched = request.existingEntries.find((entry) => entry.name === selectionState?.name);
			if (matched) return matched;
		}
		return request.existingEntries[0];
	});

	function handleOpenChange(nextOpen: boolean) {
		open = nextOpen;
		if (!nextOpen) {
			onCancel?.();
		}
	}

	function handleConfirm() {
		if (!request) return;
		if (requiresOverride) {
			if (!selectedOverride) return;
			onConfirm(selectedOverride.name);
		} else {
			onConfirm(null);
		}
	}
</script>

<AlertDialog.Root {open} onOpenChange={handleOpenChange}>
	<AlertDialog.Content
		class="w-[calc(100%-2rem)] max-w-md min-w-0 grid-cols-[minmax(0,1fr)] gap-4 overflow-hidden rounded-2xl border border-border bg-card p-5 text-card-foreground shadow-lg sm:w-full sm:max-w-md sm:p-6"
	>
		{#if request}
			<AlertDialog.Header
				class="min-w-0 place-items-start gap-2 text-left sm:place-items-start sm:text-left"
			>
				<div class="flex min-w-0 items-center gap-2.5">
					<div
						class="flex size-9 shrink-0 items-center justify-center rounded-xl border border-secondary/40 bg-secondary/15 text-secondary dark:text-accent"
					>
						<HugeiconsIcon icon={HeaderIcon} strokeWidth={2} class="size-5" />
					</div>
					<AlertDialog.Title class="min-w-0 font-serif text-xl font-bold break-words">
						{#if requiresOverride}
							Override Known {noun}?
						{:else}
							Learn {noun}?
						{/if}
					</AlertDialog.Title>
				</div>
				<AlertDialog.Description
					class="min-w-0 text-sm leading-relaxed break-words text-muted-foreground"
				>
					{#if requiresOverride}
						You have reached your {studyLabel} limit ({request.currentCount}/{request.maxAllowed}).
						Choose an existing {nounLower} to override in order to learn
						<strong class="text-foreground">{request.name}</strong>.
					{:else if hasNoStudySlots}
						This character currently has 0 {studyLabel} slots. You can still add
						<strong class="text-foreground">{request.name}</strong> to Magick &amp; Performances, which
						will flag a limit warning on the character sheet.
					{:else}
						Add <strong class="text-foreground">{request.name}</strong> to your character's Magick
						&amp; Performances ({request.currentCount + 1}/{request.maxAllowed}
						{studyLabel} slots used).
					{/if}
				</AlertDialog.Description>
			</AlertDialog.Header>

			<!-- New Spell / Performance Preview -->
			<div
				class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-primary/35 bg-primary/10 p-3"
			>
				<div class="flex min-w-0 flex-wrap items-center justify-between gap-1.5">
					<span class="text-[10px] font-bold tracking-wider text-primary uppercase">
						{request.sourceItem ? `Using ${request.sourceItem.category}` : `Learning New ${noun}`}
					</span>
					<div class="flex shrink-0 flex-wrap items-center gap-1">
						{#if request.school}
							<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
								{request.school}
							</Badge>
						{/if}
						{#if request.mpCost != null}
							<Badge variant="default" class="h-4 px-1.5 font-mono text-[10px] tabular-nums">
								{request.mpCost} MP
							</Badge>
						{/if}
						{#if request.castingTime}
							<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
								{request.castingTime}
							</Badge>
						{/if}
					</div>
				</div>

				<span class="min-w-0 font-serif text-sm font-bold break-words text-foreground">
					{request.name}
				</span>

				{#if request.description}
					<p class="line-clamp-3 text-xs leading-relaxed break-words text-muted-foreground">
						{request.description}
					</p>
				{:else if request.check}
					<p class="line-clamp-2 text-xs leading-relaxed break-words text-muted-foreground">
						{request.check}
					</p>
				{/if}

				{#if request.sourceItem}
					<p class="border-t border-primary/20 pt-1.5 font-mono text-[11px] text-muted-foreground">
						{#if request.sourceItem.consumeEquipmentIndex !== null}
							{#if (request.sourceItem.remainingAfterUse ?? 0) > 0}
								Consumes 1 &times; {request.sourceItem.name} from Equipage ({request.sourceItem
									.remainingAfterUse} remaining).
							{:else}
								Consumes your last {request.sourceItem.name} and removes it from Equipage.
							{/if}
						{:else}
							Learns directly from {request.sourceItem.category} without spending gil.
						{/if}
					</p>
				{/if}
			</div>

			{#if requiresOverride}
				<!-- Override Selection List -->
				<div class="flex min-w-0 flex-col gap-2">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						{request.existingEntries.length > 1
							? `Select Known ${noun} to Override`
							: `Known ${noun} to Override`}
					</span>

					<ScrollArea.Root orientation="vertical" class="max-h-56 overflow-hidden">
						<div
							role={request.existingEntries.length > 1 ? 'radiogroup' : undefined}
							aria-label={`Known ${nounLower} to override`}
							class="flex min-w-0 flex-col gap-2 pe-1"
						>
							{#each request.existingEntries as choice (choice.name)}
								{@const isSelected = selectedOverride?.name === choice.name}
								<button
									type="button"
									role={request.existingEntries.length > 1 ? 'radio' : undefined}
									aria-checked={request.existingEntries.length > 1 ? isSelected : undefined}
									onclick={() => {
										selectionState = { session, name: choice.name };
									}}
									class={cn(
										'flex min-w-0 items-start gap-2.5 rounded-xl border p-3 text-left transition-all duration-150',
										isSelected
											? 'border-primary bg-primary/10 ring-1 ring-primary/40'
											: 'border-border/80 bg-muted/20 hover:border-primary/50 hover:bg-muted/35'
									)}
								>
									{#if request.existingEntries.length > 1}
										<HugeiconsIcon
											icon={isSelected ? CheckmarkCircle02Icon : CircleIcon}
											strokeWidth={2}
											class={cn(
												'mt-0.5 size-4 shrink-0',
												isSelected ? 'text-primary' : 'text-muted-foreground'
											)}
										/>
									{/if}

									<div class="flex min-w-0 flex-1 flex-col gap-1">
										<div class="flex min-w-0 flex-wrap items-center justify-between gap-1.5">
											<span
												class="min-w-0 font-serif text-sm font-bold break-words text-foreground"
											>
												{choice.name}
											</span>
											<div class="flex shrink-0 flex-wrap items-center gap-1">
												{#if choice.badge}
													<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
														{choice.badge}
													</Badge>
												{/if}
												{#if choice.secondaryBadge}
													<Badge
														variant={isSelected ? 'default' : 'secondary'}
														class="h-4 px-1.5 font-mono text-[10px] tabular-nums"
													>
														{choice.secondaryBadge}
													</Badge>
												{/if}
											</div>
										</div>
										{#if choice.subtitle}
											<span class="line-clamp-2 text-[11px] break-words text-muted-foreground">
												{choice.subtitle}
											</span>
										{/if}
									</div>
								</button>
							{/each}
						</div>
					</ScrollArea.Root>
				</div>
			{:else if hasNoStudySlots}
				<Alert.Root>
					<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
					<Alert.Title>{studyLabel} not unlocked</Alert.Title>
					<Alert.Description class="text-xs">
						Take the <strong>{studyLabel}</strong> technick in the Character Builder to gain
						{nounLower} slots (1 + Int modifier per rank).
					</Alert.Description>
				</Alert.Root>
			{/if}

			<AlertDialog.Footer class="min-w-0 pt-1">
				<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
				<Button
					type="button"
					variant="default"
					disabled={requiresOverride && !selectedOverride}
					onclick={handleConfirm}
				>
					{#if requiresOverride}
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Override &amp; Learn</span>
					{:else}
						<HugeiconsIcon icon={HeaderIcon} strokeWidth={2} data-icon="inline-start" />
						<span>{hasNoStudySlots ? 'Learn Anyway' : `Learn ${noun}`}</span>
					{/if}
				</Button>
			</AlertDialog.Footer>
		{/if}
	</AlertDialog.Content>
</AlertDialog.Root>
