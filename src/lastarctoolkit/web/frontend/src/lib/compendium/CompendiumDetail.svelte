<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import { Cancel01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import ClassDetail from './detail/ClassDetail.svelte';
	import EquipageDetail from './detail/EquipageDetail.svelte';
	import MagickDetail from './detail/MagickDetail.svelte';
	import MonsterDetail from './detail/MonsterDetail.svelte';
	import PerformanceDetail from './detail/PerformanceDetail.svelte';
	import RaceDetail from './detail/RaceDetail.svelte';
	import SkillDetail from './detail/SkillDetail.svelte';
	import TechnickDetail from './detail/TechnickDetail.svelte';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import {
		type ClassEntry,
		type CompendiumEntry,
		type ElementType,
		type EquipageEntry,
		type MagickEntry,
		type MonsterEntry,
		type NamedDescription,
		type PerformanceEntry,
		type RaceEntry,
		type SkillEntry,
		type TechnickEntry
	} from './types.js';

	interface Props {
		type: ElementType;
		entry: CompendiumEntry;
		class?: string;
		onNavigate?: (targetType: ElementType, name: string) => void;
		onFilter?: (key: string, value: string) => void;
		onClose?: () => void;
	}

	let { type, entry, class: className, onNavigate, onFilter, onClose }: Props = $props();

	let categoryMeta = $derived(CATEGORY_MAP[type]);
</script>

<article
	class={cn('flex h-[calc(100dvh-23rem)] max-h-152 min-h-80 min-w-0 flex-col gap-4', className)}
>
	<!-- Top Banner / Title (Pinned) -->
	<header class="flex shrink-0 items-start justify-between gap-4">
		<div class="flex min-w-0 flex-col gap-2">
			<div class="flex flex-wrap items-center gap-2">
				<Badge variant="default">{categoryMeta.singular}</Badge>
				{#if type === 'monsters'}
					{@const m = entry as MonsterEntry}
					{#if m.header?.cr}
						<Badge variant="secondary">CR {m.header.cr}</Badge>
					{/if}
					{#if m.header?.level}
						<Badge variant="outline">Level {m.header.level}</Badge>
					{/if}
					{#if m.header?.size}
						<Badge variant="outline">{m.header.size}</Badge>
					{/if}
					{#if m.header?.type}
						<Badge variant="outline" class="capitalize">{m.header.type}</Badge>
					{/if}
				{:else if type === 'magick'}
					{@const spell = entry as MagickEntry}
					{#if spell.school}
						{#if onFilter}
							<Button
								variant="outline"
								size="xs"
								onclick={() => onFilter('school', spell.school!)}
								title={`Filter by Magick School: ${spell.school}`}
							>
								<span>{spell.school}</span>
							</Button>
						{:else}
							<Badge variant="outline">{spell.school}</Badge>
						{/if}
					{/if}
					{#if spell.mp_cost !== undefined}
						<Badge variant="secondary">{spell.mp_cost} MP</Badge>
					{/if}
				{:else if type === 'equipage'}
					{@const eq = entry as EquipageEntry}
					{#if eq.category}
						<Badge variant="secondary">{eq.category}</Badge>
					{/if}
					{#if eq.availability}
						<Badge variant="outline">{eq.availability}</Badge>
					{/if}
				{:else if type === 'skills'}
					{@const sk = entry as SkillEntry}
					{#if sk.attribute}
						<Badge variant="secondary">{sk.attribute}</Badge>
					{/if}
					<Badge variant={sk.trained_only ? 'default' : 'outline'}>
						{sk.trained_only ? 'Trained Only' : 'Untrained OK'}
					</Badge>
					{#if sk.armour_check_penalty}
						<Badge variant="destructive">Armour Check Penalty</Badge>
					{/if}
				{/if}
			</div>
			<h2 class="text-2xl font-bold tracking-tight wrap-break-word text-foreground">
				{entry.name}
			</h2>
		</div>

		{#if onClose}
			<Button
				variant="ghost"
				size="icon-sm"
				onclick={onClose}
				aria-label="Close detail panel"
				class="shrink-0"
			>
				<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
			</Button>
		{/if}
	</header>

	<Separator class="shrink-0" />

	<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 pe-3">
		<div class="flex min-w-0 flex-col gap-6">
			{#if type === 'monsters'}
				<MonsterDetail monster={entry as MonsterEntry} {onNavigate} />
			{:else if type === 'classes'}
				<ClassDetail cls={entry as ClassEntry} {onNavigate} />
			{:else if type === 'races'}
				<RaceDetail race={entry as RaceEntry} {onNavigate} />
			{:else if type === 'equipage'}
				<EquipageDetail item={entry as EquipageEntry} {onNavigate} />
			{:else if type === 'magick'}
				<MagickDetail spell={entry as MagickEntry} />
			{:else if type === 'performances'}
				<PerformanceDetail perf={entry as PerformanceEntry} />
			{:else if type === 'skills'}
				<SkillDetail skill={entry as SkillEntry} {onNavigate} />
			{:else if type === 'technicks'}
				<TechnickDetail tech={entry as TechnickEntry} />
			{:else}
				{@const simple = entry as NamedDescription}
				{#if simple.description}
					<p class="text-sm leading-relaxed whitespace-pre-line text-foreground/90">
						{simple.description}
					</p>
				{/if}
			{/if}
		</div>
	</ScrollArea.Root>
</article>
