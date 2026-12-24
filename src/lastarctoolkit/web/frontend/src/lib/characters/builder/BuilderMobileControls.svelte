<script lang="ts">
	import type {
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import type { CharacterSyncStatus } from '#lib/storage/types.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowDown01Icon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUp01Icon,
		BookOpen01Icon,
		Tick02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import BuilderStepRail, { BUILDER_STEPS } from './BuilderStepRail.svelte';
	import BuilderSummarySidebar from './BuilderSummarySidebar.svelte';

	interface Props {
		currentStep: number;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		activeSourcesCount: number;
		totalSourcesCount: number;
		syncStatus: CharacterSyncStatus | 'unsaved';
		saving: boolean;
		onSelectStep: (step: number) => void;
		onOpenSourcesBackup: () => void;
		onFinishAndOpenSheet: () => void;
	}

	let {
		currentStep,
		build,
		sheet,
		selectedRace,
		selectedClass,
		activeSourcesCount,
		totalSourcesCount,
		syncStatus,
		saving,
		onSelectStep,
		onOpenSourcesBackup,
		onFinishAndOpenSheet
	}: Props = $props();

	let stepDrawerOpen = $state(false);
	let summaryDrawerOpen = $state(false);

	let activeStepDef = $derived(BUILDER_STEPS[currentStep - 1] ?? BUILDER_STEPS[0]);
	let nextStepDef = $derived(currentStep < 10 ? BUILDER_STEPS[currentStep] : null);

	let syncLabel = $derived(
		syncStatus === 'synced'
			? 'Synced'
			: syncStatus === 'cloud_conflict'
				? 'Conflict'
				: syncStatus === 'local_modified'
					? 'Unsynced'
					: 'Local'
	);

	let syncDotClass = $derived(
		syncStatus === 'synced'
			? 'bg-teal-400'
			: syncStatus === 'cloud_conflict'
				? 'bg-destructive'
				: syncStatus === 'local_modified'
					? 'bg-amber-400'
					: 'bg-teal-400'
	);
</script>

<!-- Sticky Mobile Builder Top Bar -->
<div
	class="sticky top-(--nav-height) z-20 -mx-4 flex items-center justify-between gap-2 border-b border-border/80 bg-background/95 px-4 py-2.5 backdrop-blur supports-[backdrop-filter]:bg-background/85 lg:hidden"
>
	<div class="flex min-w-0 items-center gap-2">
		<Button
			variant="outline"
			size="icon"
			href={resolve('/characters')}
			aria-label="Back to Characters Vault"
			class="size-10 shrink-0 rounded-full"
		>
			<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4" />
		</Button>

		<button
			type="button"
			onclick={() => (stepDrawerOpen = true)}
			aria-label="Choose builder step"
			class="flex min-h-10 min-w-0 items-center gap-1.5 rounded-full border border-primary/50 bg-card px-3.5 py-1.5 text-xs font-bold text-foreground transition-colors hover:bg-muted/60"
		>
			<span class="truncate font-mono">{currentStep}/10 · {activeStepDef.label}</span>
			<HugeiconsIcon icon={ArrowDown01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
		</button>
	</div>

	<div class="flex shrink-0 items-center gap-2">
		<button
			type="button"
			onclick={onOpenSourcesBackup}
			aria-label={`Storage status: ${syncLabel}. Open vault backup`}
			class="flex min-h-10 items-center gap-1.5 rounded-full border border-border/80 bg-card px-2.5 text-xs font-semibold text-foreground transition-colors hover:bg-muted/60 sm:px-3"
		>
			<span class={cn('size-2 shrink-0 rounded-full', syncDotClass)}></span>
			<span class="hidden min-[400px]:inline">{syncLabel}</span>
		</button>

		<button
			type="button"
			onclick={onOpenSourcesBackup}
			aria-label={`Source books (${activeSourcesCount} of ${totalSourcesCount} enabled)`}
			class="relative flex size-10 items-center justify-center rounded-full border border-border/80 bg-card text-foreground transition-colors hover:bg-muted/60"
		>
			<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-4" />
			{#if totalSourcesCount > 0}
				<span
					class={cn(
						'absolute -top-1 -right-1 flex min-w-5 items-center justify-center rounded-full px-1 font-mono text-[10px] font-bold',
						activeSourcesCount === 0
							? 'bg-destructive text-destructive-foreground'
							: 'bg-primary text-primary-foreground'
					)}
				>
					{activeSourcesCount}
				</span>
			{/if}
		</button>
	</div>
</div>

<!-- Fixed Mobile Bottom Action & Expandable Live Summary Bar -->
<div
	class="fixed inset-x-0 bottom-0 z-30 border-t border-border/80 bg-background/95 px-4 pt-2.5 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-lg backdrop-blur supports-[backdrop-filter]:bg-background/90 lg:hidden"
>
	<div class="mx-auto flex max-w-xl flex-col gap-2">
		<button
			type="button"
			onclick={() => (summaryDrawerOpen = true)}
			aria-label="Expand live character summary"
			class="flex min-h-10 w-full items-center justify-between gap-2 rounded-xl border border-border/80 bg-card px-3 py-1.5 text-left transition-colors hover:bg-muted/50"
		>
			<span class="truncate font-mono text-xs font-semibold text-foreground tabular-nums">
				{build.name.trim() || 'Unnamed Hero'} · Lv {sheet.level} · HP {sheet.stats.max_hp} · MP
				{sheet.stats.max_mp} · 1{sheet.stats.init_die}
			</span>
			<HugeiconsIcon
				icon={ArrowUp01Icon}
				strokeWidth={2}
				class="size-4 shrink-0 text-muted-foreground"
			/>
		</button>

		<div class="flex items-center gap-2">
			<Button
				type="button"
				variant="outline"
				class="min-h-11 px-4 font-semibold"
				disabled={currentStep <= 1}
				onclick={() => onSelectStep(Math.max(1, currentStep - 1))}
			>
				Back
			</Button>

			{#if nextStepDef}
				<Button
					type="button"
					variant="default"
					class="min-h-11 flex-1 justify-center gap-1.5 font-semibold"
					onclick={() => onSelectStep(nextStepDef.step)}
				>
					<span class="truncate">Next: {nextStepDef.title}</span>
					<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
				</Button>
			{:else}
				<Button
					type="button"
					variant="default"
					class="min-h-11 flex-1 justify-center gap-1.5 font-semibold"
					disabled={saving}
					onclick={onFinishAndOpenSheet}
				>
					{#if saving}
						<Spinner data-icon="inline-start" />
					{:else}
						<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
					{/if}
					<span>Open Character Sheet</span>
				</Button>
			{/if}
		</div>
	</div>
</div>

<!-- Mobile Step Selector Bottom Drawer -->
<Sheet.Root bind:open={stepDrawerOpen}>
	<Sheet.Content side="bottom" class="max-h-[82dvh] rounded-t-2xl p-0">
		<Sheet.Header class="border-b border-border/80 px-5 py-4">
			<Sheet.Title class="font-serif text-lg font-bold">Creation Steps</Sheet.Title>
			<Sheet.Description class="text-xs">
				Jump directly to any step — progress autosaves in your browser.
			</Sheet.Description>
		</Sheet.Header>
		<div class="overflow-y-auto px-4 py-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
			<BuilderStepRail
				{currentStep}
				{build}
				{sheet}
				{selectedRace}
				{selectedClass}
				embedded={true}
				onSelectStep={(step) => {
					onSelectStep(step);
					stepDrawerOpen = false;
				}}
			/>
		</div>
	</Sheet.Content>
</Sheet.Root>

<!-- Mobile Live Character Summary Bottom Drawer -->
<Sheet.Root bind:open={summaryDrawerOpen}>
	<Sheet.Content side="bottom" class="max-h-[85dvh] rounded-t-2xl p-0">
		<Sheet.Header class="border-b border-border/80 px-5 py-4">
			<div class="flex items-center justify-between gap-2 pr-6">
				<Sheet.Title class="font-serif text-lg font-bold">
					{build.name.trim() || 'Unnamed Hero'}
				</Sheet.Title>
				<Badge variant="default" class="font-mono">
					Lv {sheet.level} · Init 1{sheet.stats.init_die}
				</Badge>
			</div>
			<Sheet.Description class="text-xs">
				{selectedRace?.name ?? 'No Race'} · {sheet.class_summary ??
					selectedClass?.name ??
					'No Class'}
			</Sheet.Description>
		</Sheet.Header>
		<div class="overflow-y-auto px-5 py-4 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
			<BuilderSummarySidebar {build} {sheet} {selectedRace} {selectedClass} embedded={true} />
		</div>
	</Sheet.Content>
</Sheet.Root>
