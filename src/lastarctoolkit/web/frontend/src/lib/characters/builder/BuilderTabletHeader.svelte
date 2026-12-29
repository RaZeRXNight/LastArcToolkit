<script lang="ts">
	import type {
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import type { CharacterSyncStatus } from '#lib/storage/types.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		BookOpen01Icon,
		SparklesIcon,
		Tick02Icon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import BuilderSummarySidebar from './BuilderSummarySidebar.svelte';

	interface Props {
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		activeSourcesCount: number;
		totalSourcesCount: number;
		syncStatus: CharacterSyncStatus | 'unsaved';
		saving: boolean;
		loading: boolean;
		onApplyLevelUp: () => void;
		onOpenSourcesBackup: () => void;
		onFinishAndOpenSheet: () => void;
	}

	let {
		build,
		sheet,
		selectedRace,
		selectedClass,
		activeSourcesCount,
		totalSourcesCount,
		syncStatus,
		saving,
		loading,
		onApplyLevelUp,
		onOpenSourcesBackup,
		onFinishAndOpenSheet
	}: Props = $props();

	let summarySheetOpen = $state(false);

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

<!-- Dedicated Tablet Command Bar (768px–1023px / md to <lg) -->
<div class="builder-tablet-header">
	<div class="flex min-w-0 items-center gap-2">
		<Button
			variant="ghost"
			size="icon-sm"
			href={resolve('/characters')}
			aria-label="Back to Characters Vault"
			title="Back to Characters Vault"
			class="shrink-0"
		>
			<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4" />
		</Button>

		<Input
			type="text"
			placeholder="Character Name..."
			class="h-9 w-40 bg-background font-serif text-sm font-bold"
			bind:value={build.name}
			aria-label="Character Name"
		/>

		<Badge variant="default" class="shrink-0 font-mono text-[11px]">Lv {sheet.level}</Badge>

		{#if sheet.progression.can_level_up}
			<button type="button" onclick={onApplyLevelUp} class="level-up-pill px-2 py-1">
				<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
				<span>Lv {sheet.progression.eligible_level}</span>
			</button>
		{/if}
	</div>

	<div class="flex shrink-0 items-center gap-1.5">
		<Button
			type="button"
			variant="outline"
			size="sm"
			onclick={() => (summarySheetOpen = true)}
			aria-label="Open Live Character Summary"
			class="gap-1.5 font-mono text-xs tabular-nums"
		>
			<HugeiconsIcon icon={UserIcon} strokeWidth={2} class="size-3.5 text-primary" />
			<span>HP {sheet.stats.max_hp} · MP {sheet.stats.max_mp}</span>
		</Button>

		<button
			type="button"
			onclick={onOpenSourcesBackup}
			aria-label={`Source books (${activeSourcesCount} of ${totalSourcesCount} enabled) and storage status (${syncLabel})`}
			title={`Sources (${activeSourcesCount}/${totalSourcesCount}) · ${syncLabel}`}
			class="relative inline-flex h-9 items-center gap-1.5 rounded-lg border border-border/80 bg-background/70 px-2.5 text-xs font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
		>
			<span class={cn('size-2 shrink-0 rounded-full', syncDotClass)}></span>
			<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-3.5" />
			{#if totalSourcesCount > 0}
				<span class="font-mono text-[11px] font-semibold text-foreground">
					{activeSourcesCount}
				</span>
			{/if}
		</button>

		<Button
			type="button"
			variant="default"
			size="sm"
			disabled={saving || loading}
			onclick={onFinishAndOpenSheet}
		>
			{#if saving}
				<Spinner data-icon="inline-start" />
			{:else}
				<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
			{/if}
			<span>Open Sheet</span>
		</Button>
	</div>
</div>

<!-- Tablet Right-Side Live Summary Slide-Over Sheet -->
<Sheet.Root bind:open={summarySheetOpen}>
	<Sheet.Content side="right" class="flex w-full flex-col gap-0 overflow-hidden p-0 sm:max-w-sm">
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
		<div class="sheet-body-scroll px-5 py-4">
			<BuilderSummarySidebar {build} {sheet} {selectedRace} {selectedClass} embedded={true} />
		</div>
	</Sheet.Content>
</Sheet.Root>
