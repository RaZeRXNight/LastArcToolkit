<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import { ArrowUpRight01Icon, Cancel01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import AeonDetail from './detail/AeonDetail.svelte';
	import ClassDetail from './detail/ClassDetail.svelte';
	import EquipageDetail from './detail/EquipageDetail.svelte';
	import MagickDetail from './detail/MagickDetail.svelte';
	import MonsterDetail from './detail/MonsterDetail.svelte';
	import PerformanceDetail from './detail/PerformanceDetail.svelte';
	import RaceDetail from './detail/RaceDetail.svelte';
	import SkillDetail from './detail/SkillDetail.svelte';
	import TalentDetail from './detail/TalentDetail.svelte';
	import TechnickDetail from './detail/TechnickDetail.svelte';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import { resolve } from '$app/paths';
	import CompendiumItemLink from './CompendiumItemLink.svelte';
	import {
		type AeonEntry,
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
		type SupplementalTalentTreeEntry,
		type TechnickEntry
	} from './types.js';

	interface Props {
		type: ElementType;
		entry: CompendiumEntry;
		sourceName?: string | null;
		showOpenPageLink?: boolean;
		openPageInNewTab?: boolean;
		padForSheetClose?: boolean;
		layout?: 'bounded' | 'sheet' | 'fill';
		class?: string;
		onClose?: () => void;
	}

	let {
		type,
		entry,
		sourceName,
		showOpenPageLink = true,
		openPageInNewTab = false,
		padForSheetClose = false,
		layout = 'bounded',
		class: className,
		onClose
	}: Props = $props();

	let categoryMeta = $derived(CATEGORY_MAP[type]);
</script>

<article
	class={cn(
		'compendium-detail-panel',
		layout === 'sheet'
			? 'compendium-detail-panel--sheet'
			: layout === 'fill'
				? 'compendium-detail-panel--fill'
				: 'compendium-detail-panel--bounded',
		className
	)}
>
	<!-- Top Banner / Title (Pinned) -->
	<header
		class={cn(
			'flex shrink-0 flex-wrap items-start justify-between gap-3',
			padForSheetClose && !onClose && 'pe-10'
		)}
	>
		<div class="flex min-w-40 flex-1 flex-col gap-2">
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
				{:else if type === 'aeons'}
					{@const a = entry as AeonEntry}
					<Badge variant={a.category === 'special_summon' ? 'secondary' : 'default'}>
						{a.category === 'special_summon' ? 'Special Summon' : 'Primal'}
					</Badge>
					{#if a.affinity}
						<Badge variant="outline">{a.affinity}</Badge>
					{/if}
					{#if a.idol_availability}
						<Badge variant="outline">{a.idol_availability}</Badge>
					{/if}
				{:else if type === 'classes'}
					{@const c = entry as ClassEntry}
					<Badge variant={c.class_tier === 'advanced' ? 'secondary' : 'outline'}>
						{c.class_tier === 'advanced' ? 'Advanced Class' : 'Base Class'}
					</Badge>
					{#if c.requirements?.min_level != null}
						<Badge variant="outline" class="font-mono">Lv. {c.requirements.min_level}+</Badge>
					{/if}
				{:else if type === 'talents'}
					{@const tr = entry as SupplementalTalentTreeEntry}
					<Badge variant="secondary">{tr.target_class}</Badge>
					<Badge variant="outline">
						{tr.target_class_tier === 'advanced'
							? 'Advanced Class'
							: tr.target_class_tier === 'general'
								? 'General'
								: 'Base Class'}
					</Badge>
					{#if tr.talents?.length}
						<Badge variant="outline" class="font-mono">
							{tr.talents.length}
							{tr.talents.length === 1 ? 'Talent' : 'Talents'}
						</Badge>
					{/if}
				{:else if type === 'magick'}
					{@const spell = entry as MagickEntry}
					{#if spell.school}
						<a
							href={resolve(`/compendium?type=magick&school=${encodeURIComponent(spell.school)}`)}
							title={`Filter by Magick School: ${spell.school}`}
							class="dossier-inline-link text-xs"
						>
							{spell.school}
						</a>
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
			{#if sourceName}
				<span class="text-xs text-muted-foreground">Source: {sourceName}</span>
			{/if}
		</div>

		<div class="flex shrink-0 items-center gap-1.5">
			{#if showOpenPageLink}
				<CompendiumItemLink
					as="button"
					variant="outline"
					size="xs"
					{type}
					target={entry}
					sourceId={entry.source_id}
					openInNewTab={openPageInNewTab}
					ariaLabel={`Open full page for ${entry.name}`}
				>
					<span>Open Page</span>
					<HugeiconsIcon icon={ArrowUpRight01Icon} strokeWidth={2} data-icon="inline-end" />
				</CompendiumItemLink>
			{/if}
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
		</div>
	</header>

	<Separator class="shrink-0" />

	<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 pe-3">
		<div class="flex min-w-0 flex-col gap-6">
			{#if type === 'monsters'}
				<MonsterDetail monster={entry as MonsterEntry} />
			{:else if type === 'aeons'}
				<AeonDetail aeon={entry as AeonEntry} />
			{:else if type === 'classes'}
				<ClassDetail cls={entry as ClassEntry} />
			{:else if type === 'talents'}
				<TalentDetail tree={entry as SupplementalTalentTreeEntry} />
			{:else if type === 'races'}
				<RaceDetail race={entry as RaceEntry} />
			{:else if type === 'equipage'}
				<EquipageDetail item={entry as EquipageEntry} />
			{:else if type === 'magick'}
				<MagickDetail spell={entry as MagickEntry} />
			{:else if type === 'performances'}
				<PerformanceDetail perf={entry as PerformanceEntry} />
			{:else if type === 'skills'}
				<SkillDetail skill={entry as SkillEntry} />
			{:else if type === 'technicks'}
				<TechnickDetail tech={entry as TechnickEntry} />
			{:else}
				{@const simple = entry as NamedDescription}
				{#if simple.description}
					<p
						class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
					>
						{simple.description}
					</p>
				{/if}
			{/if}
		</div>
	</ScrollArea.Root>
</article>
