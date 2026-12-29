<script lang="ts">
	import { summarizeEquipmentItem, type EquipSlotConflict } from '#lib/characters/equipSlots.js';
	import * as AlertDialog from '#lib/components/ui/alert-dialog/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { cn } from '#lib/utils.js';
	import {
		CheckmarkCircle02Icon,
		CircleIcon,
		RefreshIcon,
		Shield01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		open: boolean;
		session: number;
		conflict: EquipSlotConflict | null;
		wielderSize?: string | null;
		wielderStr?: number;
		onConfirmReplace: (replaceIndices: number[]) => void;
	}

	let {
		open = $bindable(false),
		session,
		conflict,
		wielderSize = 'Medium',
		wielderStr = 10,
		onConfirmReplace
	}: Props = $props();

	let selectionState = $state<{ session: number; choiceId: string } | null>(null);

	let selectedChoice = $derived.by(() => {
		if (!conflict || conflict.choices.length === 0) return null;
		if (selectionState?.session === session) {
			const matched = conflict.choices.find((c) => c.id === selectionState?.choiceId);
			if (matched) return matched;
		}
		return conflict.choices[0];
	});

	let targetSummary = $derived(
		conflict ? summarizeEquipmentItem(conflict.targetItem, wielderSize, wielderStr) : ''
	);

	function handleConfirm() {
		if (!selectedChoice) return;
		onConfirmReplace(selectedChoice.replaceIndices);
	}
</script>

<AlertDialog.Root bind:open>
	<AlertDialog.Content
		class="w-[calc(100%-2rem)] max-w-md min-w-0 grid-cols-[minmax(0,1fr)] gap-4 overflow-hidden rounded-2xl border border-border bg-card p-5 text-card-foreground shadow-lg sm:w-full sm:max-w-md sm:p-6"
	>
		{#if conflict}
			<AlertDialog.Header
				class="min-w-0 place-items-start gap-2 text-left sm:place-items-start sm:text-left"
			>
				<div class="flex min-w-0 items-center gap-2.5">
					<div
						class="flex size-9 shrink-0 items-center justify-center rounded-xl border border-secondary/40 bg-secondary/15 text-secondary dark:text-accent"
					>
						<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-5" />
					</div>
					<AlertDialog.Title class="min-w-0 font-serif text-xl font-bold break-words">
						Replace {conflict.slotGroupLabel}?
					</AlertDialog.Title>
				</div>
				<AlertDialog.Description
					class="min-w-0 text-sm leading-relaxed break-words text-muted-foreground"
				>
					{conflict.reason}
				</AlertDialog.Description>
			</AlertDialog.Header>

			<!-- New Item Preview -->
			<div
				class="flex min-w-0 flex-col gap-1 rounded-xl border border-primary/35 bg-primary/10 p-3"
			>
				<div class="flex min-w-0 flex-wrap items-center justify-between gap-1.5">
					<span class="text-[10px] font-bold tracking-wider text-primary uppercase">
						Equipping New Item
					</span>
					<Badge variant="outline" class="shrink-0 text-[10px]">
						{conflict.targetItem.category}
					</Badge>
				</div>
				<span class="min-w-0 font-serif text-sm font-bold break-words text-foreground">
					{conflict.targetItem.name}
				</span>
				{#if targetSummary}
					<span class="min-w-0 font-mono text-[11px] break-words text-muted-foreground">
						{targetSummary}
					</span>
				{/if}
			</div>

			<!-- Occupied Slot Choices -->
			<div class="flex min-w-0 flex-col gap-2">
				<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
					{conflict.choices.length > 1
						? 'Select Slot to Replace'
						: 'Currently Equipped Slot to Replace'}
				</span>

				<div
					role={conflict.choices.length > 1 ? 'radiogroup' : undefined}
					aria-label="Equipment slot to replace"
					class="flex min-w-0 flex-col gap-2"
				>
					{#each conflict.choices as choice (choice.id)}
						{@const isSelected = selectedChoice?.id === choice.id}
						<button
							type="button"
							role={conflict.choices.length > 1 ? 'radio' : undefined}
							aria-checked={conflict.choices.length > 1 ? isSelected : undefined}
							onclick={() => {
								selectionState = { session, choiceId: choice.id };
							}}
							class={cn(
								'flex min-w-0 items-start gap-2.5 rounded-xl border p-3 text-left transition-all duration-150',
								isSelected
									? 'border-primary bg-primary/10 ring-1 ring-primary/40'
									: 'border-border/80 bg-muted/20 hover:border-primary/50 hover:bg-muted/35'
							)}
						>
							{#if conflict.choices.length > 1}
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
									<span class="min-w-0 font-serif text-sm font-bold break-words text-foreground">
										{choice.items.map((it) => it.name).join(' + ')}
									</span>
									<Badge
										variant={isSelected ? 'default' : 'secondary'}
										class="shrink-0 text-[10px]"
									>
										{choice.slotLabel}
									</Badge>
								</div>
								{#if choice.summary}
									<span class="min-w-0 font-mono text-[11px] break-words text-muted-foreground">
										{choice.summary}
									</span>
								{/if}
							</div>
						</button>
					{/each}
				</div>
			</div>

			<AlertDialog.Footer class="min-w-0 pt-1">
				<AlertDialog.Cancel>Cancel</AlertDialog.Cancel>
				<Button type="button" variant="default" disabled={!selectedChoice} onclick={handleConfirm}>
					<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Replace &amp; Equip</span>
				</Button>
			</AlertDialog.Footer>
		{/if}
	</AlertDialog.Content>
</AlertDialog.Root>
