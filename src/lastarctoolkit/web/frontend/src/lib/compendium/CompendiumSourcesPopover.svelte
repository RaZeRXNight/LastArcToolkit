<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Popover from '#lib/components/ui/popover/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Switch } from '#lib/components/ui/switch/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		BookOpen01Icon,
		BookmarkCheck01Icon,
		Tick02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { CompendiumBook } from './types.js';
	import {
		areSourceSelectionsEqual,
		collapseAllSourcesSelection,
		resolveEffectiveSourceIds,
		type SavedSourcesPreference
	} from './url-state.js';

	interface Props {
		books: CompendiumBook[];
		/** null = all sources, [] = none, string[] = specific book UUIDs */
		selectedSourceIds: string[] | null;
		savedPreference?: SavedSourcesPreference;
		class?: string;
		onSourcesChange: (nextSourceIds: string[] | null) => void;
		onToggleRemember?: (remember: boolean) => void;
		onSaveCurrentAsDefault?: () => void;
		onRestoreSavedDefault?: () => void;
	}

	let {
		books,
		selectedSourceIds,
		savedPreference = { remember: true, sourceIds: null },
		class: className,
		onSourcesChange,
		onToggleRemember,
		onSaveCurrentAsDefault,
		onRestoreSavedDefault
	}: Props = $props();

	let open = $state(false);

	let activeIds = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));
	let activeSet = $derived(new Set(activeIds));

	let isAllSelected = $derived(
		selectedSourceIds === null || (books.length > 0 && activeIds.length === books.length)
	);
	let isNoneSelected = $derived(selectedSourceIds !== null && activeIds.length === 0);

	let differsFromSaved = $derived.by(() => {
		if (!savedPreference.remember) return false;
		const normalizedCurrent =
			selectedSourceIds === null ? null : collapseAllSourcesSelection(activeIds, books);
		const normalizedSaved =
			savedPreference.sourceIds === null
				? null
				: collapseAllSourcesSelection(
						resolveEffectiveSourceIds(savedPreference.sourceIds, books),
						books
					);
		return !areSourceSelectionsEqual(normalizedCurrent, normalizedSaved);
	});

	let triggerSummary = $derived.by(() => {
		if (isAllSelected) return 'All Sources';
		if (isNoneSelected) return 'No Sources';
		if (activeIds.length === 1) {
			return books.find((b) => b.uuid === activeIds[0])?.name ?? '1 Source';
		}
		return `${activeIds.length} of ${books.length || activeIds.length}`;
	});

	function handleToggleBook(bookUuid: string) {
		const next = activeSet.has(bookUuid)
			? activeIds.filter((id) => id !== bookUuid)
			: [...activeIds, bookUuid];
		onSourcesChange(collapseAllSourcesSelection(next, books));
	}

	function handleOnlyBook(bookUuid: string) {
		onSourcesChange(collapseAllSourcesSelection([bookUuid], books));
	}

	function handleSelectAll() {
		onSourcesChange(null);
	}

	function handleClearAll() {
		onSourcesChange([]);
	}
</script>

<Popover.Root bind:open>
	<Popover.Trigger>
		{#snippet child({ props })}
			<Button
				{...props}
				variant={!isAllSelected ? 'secondary' : 'outline'}
				size="sm"
				aria-label={`Filter by source books: ${triggerSummary}`}
				title={triggerSummary}
				class={cn('max-w-full justify-between gap-1.5', className)}
			>
				<span class="flex min-w-0 items-center gap-1.5">
					<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} data-icon="inline-start" />
					<span class="truncate">{triggerSummary}</span>
				</span>
				<span class="flex shrink-0 items-center gap-1">
					{#if !isAllSelected && books.length > 1}
						<Badge
							variant={isNoneSelected ? 'destructive' : 'default'}
							class="h-4.5 px-1.5 py-0 text-[10px]"
						>
							{activeIds.length}/{books.length}
						</Badge>
					{/if}
					<HugeiconsIcon
						icon={ArrowDown01Icon}
						strokeWidth={2}
						data-icon="inline-end"
						class={cn('transition-transform duration-150', open && 'rotate-180')}
					/>
				</span>
			</Button>
		{/snippet}
	</Popover.Trigger>

	<Popover.Content align="start" class="w-[min(22rem,calc(100vw-1.5rem))] p-0">
		<div class="flex flex-col">
			<!-- Popover Header -->
			<div class="flex items-center justify-between gap-2 px-3.5 py-3">
				<div class="flex min-w-0 flex-col gap-0.5">
					<span class="text-sm leading-none font-semibold text-foreground">Source Books</span>
					<span class="text-xs text-muted-foreground">
						{activeIds.length} of {books.length} enabled
					</span>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					<Button
						type="button"
						variant="ghost"
						size="xs"
						disabled={isAllSelected}
						onclick={handleSelectAll}
					>
						All
					</Button>
					<Button
						type="button"
						variant="ghost"
						size="xs"
						disabled={isNoneSelected}
						onclick={handleClearAll}
					>
						None
					</Button>
				</div>
			</div>

			<Separator />

			<!-- Toggleable Source List -->
			<div
				role="group"
				aria-label="Toggle source books"
				class="flex max-h-60 flex-col gap-1 overflow-y-auto p-2"
			>
				{#if books.length === 0}
					<p class="px-2 py-4 text-center text-xs text-muted-foreground">
						No source books loaded yet.
					</p>
				{:else}
					{#each books as book (book.uuid)}
						{@const enabled = activeSet.has(book.uuid)}
						<div
							class={cn(
								'flex min-h-10 shrink-0 items-center justify-between gap-2 rounded-xl px-2 py-1.5 transition-colors hover:bg-muted/70',
								enabled && 'bg-muted/40'
							)}
						>
							<button
								type="button"
								role="checkbox"
								aria-checked={enabled}
								onclick={() => handleToggleBook(book.uuid)}
								class="flex min-w-0 flex-1 items-center gap-2.5 text-start outline-none focus-visible:underline"
							>
								<span
									aria-hidden="true"
									class={cn(
										'flex size-4.5 shrink-0 items-center justify-center rounded-md border transition-colors',
										enabled
											? 'border-primary bg-primary text-primary-foreground'
											: 'border-input bg-background text-transparent'
									)}
								>
									{#if enabled}
										<HugeiconsIcon icon={Tick02Icon} strokeWidth={2.5} class="size-3" />
									{/if}
								</span>
								<span
									class={cn(
										'min-w-0 flex-1 text-sm leading-snug break-words',
										enabled ? 'font-medium text-foreground' : 'text-muted-foreground'
									)}
								>
									{book.name}
								</span>
							</button>

							{#if books.length > 1}
								<Button
									type="button"
									variant="ghost"
									size="xs"
									onclick={() => handleOnlyBook(book.uuid)}
									aria-label={`Select only ${book.name}`}
									class="h-7 shrink-0 px-2 text-[11px] text-muted-foreground hover:text-foreground"
								>
									Only
								</Button>
							{/if}
						</div>
					{/each}
				{/if}
			</div>

			<!-- URL Override Banner (when viewing a shared link or history entry differing from browser default) -->
			{#if differsFromSaved && (onSaveCurrentAsDefault || onRestoreSavedDefault)}
				<Separator />
				<div class="flex flex-wrap items-center justify-between gap-2 bg-muted/40 px-3.5 py-2">
					<span class="text-xs text-muted-foreground">Differs from saved preset</span>
					<div class="flex items-center gap-1.5">
						{#if onSaveCurrentAsDefault}
							<Button type="button" variant="secondary" size="xs" onclick={onSaveCurrentAsDefault}>
								Save preset
							</Button>
						{/if}
						{#if onRestoreSavedDefault}
							<Button type="button" variant="ghost" size="xs" onclick={onRestoreSavedDefault}>
								Use saved
							</Button>
						{/if}
					</div>
				</div>
			{/if}

			<!-- Browser Persistence Toggle -->
			{#if onToggleRemember}
				<Separator />
				<div class="flex items-center justify-between gap-3 px-3.5 py-2.5">
					<label
						for="remember-compendium-sources"
						class="flex min-w-0 cursor-pointer items-center gap-2"
					>
						<HugeiconsIcon
							icon={BookmarkCheck01Icon}
							strokeWidth={2}
							class="size-4 shrink-0 text-muted-foreground"
						/>
						<span class="flex min-w-0 flex-col">
							<span class="text-xs font-medium text-foreground">Remember in browser</span>
							<span class="text-[11px] text-muted-foreground">
								Preset preferred sources automatically
							</span>
						</span>
					</label>
					<Switch
						id="remember-compendium-sources"
						checked={savedPreference.remember}
						onCheckedChange={(checked) => onToggleRemember(checked)}
						aria-label="Remember preferred sources in browser"
					/>
				</div>
			{/if}
		</div>
	</Popover.Content>
</Popover.Root>
