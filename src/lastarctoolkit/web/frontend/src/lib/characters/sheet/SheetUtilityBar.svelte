<script lang="ts">
	import type { ComputedCharacterSheet } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		BookOpen01Icon,
		CloudOffIcon,
		Download01Icon,
		HardDriveIcon,
		Moon02Icon,
		PencilEdit02Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		sheet: ComputedCharacterSheet;
		builderQueryString: string;
		canEdit: boolean;
		saving: boolean;
		syncLabel: string;
		isOffline: boolean;
		isCloudSynced: boolean;
		sourceScopeLabel: string | null;
		enabledSourceNames: string[];
		onExportJson: () => void;
		onTriggerFullRest: () => void;
	}

	let {
		sheet,
		builderQueryString,
		canEdit,
		saving,
		syncLabel,
		isOffline,
		isCloudSynced,
		sourceScopeLabel,
		enabledSourceNames,
		onExportJson,
		onTriggerFullRest
	}: Props = $props();
</script>

<div class="hidden border-b border-border bg-card/50 lg:block">
	<div
		class="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-2.5"
	>
		<!-- Left: Navigation & Status Pills -->
		<div class="flex min-w-0 flex-wrap items-center gap-2.5">
			<a
				href={resolve('/characters')}
				class="inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold text-secondary transition-colors hover:text-foreground hover:underline dark:text-accent"
			>
				<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4 shrink-0" />
				<span>All Characters</span>
			</a>

			<span
				class={cn(
					'inline-flex max-w-full items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium',
					isOffline
						? 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300'
						: isCloudSynced
							? 'border-teal-500/40 bg-teal-500/10 text-teal-800 dark:text-teal-300'
							: 'border-border bg-muted/50 text-muted-foreground'
				)}
			>
				<HugeiconsIcon
					icon={isOffline ? CloudOffIcon : HardDriveIcon}
					strokeWidth={2}
					class="size-3.5 shrink-0"
				/>
				<span class="truncate">{saving ? 'Saving changes...' : syncLabel}</span>
			</span>

			{#if sourceScopeLabel}
				<span
					title={enabledSourceNames.length > 0
						? `Enabled sources: ${enabledSourceNames.join(', ')}`
						: 'No source books enabled for this character'}
					class="inline-flex max-w-56 shrink-0 items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground"
				>
					<HugeiconsIcon
						icon={BookOpen01Icon}
						strokeWidth={2}
						class="size-3.5 shrink-0 text-secondary dark:text-accent"
					/>
					<span class="truncate tabular-nums">{sourceScopeLabel}</span>
				</span>
			{/if}

			{#if !canEdit}
				<Badge variant="outline" class="rounded-full text-[11px]">Party View (Read-Only)</Badge>
			{/if}
		</div>

		<!-- Right: Primary Sheet Actions -->
		<div class="flex shrink-0 flex-wrap items-center justify-end gap-2">
			<Button type="button" variant="outline" size="sm" onclick={onExportJson}>
				<HugeiconsIcon icon={Download01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Export JSON</span>
			</Button>

			{#if canEdit}
				<Button
					type="button"
					variant="secondary"
					size="sm"
					disabled={saving}
					onclick={onTriggerFullRest}
				>
					<HugeiconsIcon icon={Moon02Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Full Rest</span>
				</Button>

				{#if sheet.progression.can_level_up}
					<Button
						variant="default"
						size="sm"
						disabled={saving}
						class={cn(
							'bg-amber-500 font-semibold text-amber-950 hover:bg-amber-500/90',
							saving && 'pointer-events-none opacity-50'
						)}
						href={resolve(`/characters/builder?${builderQueryString}&level_up=1`)}
					>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Level Up (Lv {sheet.progression.eligible_level})</span>
					</Button>
				{/if}

				<Button
					variant={sheet.progression.can_level_up ? 'outline' : 'default'}
					size="sm"
					disabled={saving}
					class={cn(saving && 'pointer-events-none opacity-50')}
					href={resolve(`/characters/builder?${builderQueryString}`)}
				>
					<HugeiconsIcon icon={PencilEdit02Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Edit in Builder</span>
				</Button>
			{/if}
		</div>
	</div>
</div>
