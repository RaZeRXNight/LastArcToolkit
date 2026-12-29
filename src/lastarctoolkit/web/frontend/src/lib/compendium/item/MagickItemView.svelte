<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		BookOpen01Icon,
		CheckmarkCircle02Icon,
		Link01Icon,
		Search01Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import type {
		CompendiumNavEntry,
		HighArcanaCompatibilityItem,
		MagickEntry,
		MagickSiblingEntry
	} from '../types.js';

	interface Props {
		spell: MagickEntry;
		sourceName: string | null;
		siblings: MagickSiblingEntry[];
		compatibleHighArcana: HighArcanaCompatibilityItem[];
		previous: CompendiumNavEntry | null;
		next: CompendiumNavEntry | null;
		copied: boolean;
		onCopyLink: () => void;
	}

	let {
		spell,
		sourceName,
		siblings,
		compatibleHighArcana,
		previous,
		next,
		copied,
		onCopyLink
	}: Props = $props();

	let siblingFilter = $state('');
	let mobileRailOpen = $state(false);
	let showIncompatible = $state(false);

	$effect(() => {
		void spell;
		siblingFilter = '';
		showIncompatible = false;
	});

	let filteredSiblings = $derived.by(() => {
		const q = siblingFilter.trim().toLowerCase();
		if (!q) return siblings;
		return siblings.filter((s) => s.name.toLowerCase().includes(q));
	});

	let compatibleList = $derived(compatibleHighArcana.filter((item) => item.compatible));
	let incompatibleList = $derived(compatibleHighArcana.filter((item) => !item.compatible));

	let schoolLabel = $derived(spell.school || 'Magick');
</script>

{#snippet siblingIndexContent(isMobileDrawer: boolean)}
	<div class="flex flex-col gap-3">
		<div class="flex flex-col gap-0.5">
			<span class="font-mono text-xs tracking-wider text-secondary uppercase dark:text-accent">
				Magick Spells
			</span>
			<h2 class="font-serif text-lg font-bold text-foreground">{schoolLabel} Spells</h2>
		</div>

		<label class="relative flex items-center">
			<HugeiconsIcon
				icon={Search01Icon}
				strokeWidth={2}
				class="pointer-events-none absolute left-2.5 size-3.5 text-muted-foreground"
			/>
			<input
				type="search"
				bind:value={siblingFilter}
				placeholder={`Filter ${schoolLabel}...`}
				aria-label={`Filter ${schoolLabel} spells`}
				class="h-9 w-full rounded-md border border-border bg-card pr-3 pl-8 text-xs text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:ring-2 focus:ring-ring/40 focus:outline-none"
			/>
		</label>

		<nav
			aria-label={`${schoolLabel} sibling spells`}
			class={cn(
				'flex flex-col divide-y divide-border border-t border-b border-border',
				isMobileDrawer
					? 'max-h-[calc(100dvh-12rem)] overflow-y-auto'
					: 'max-h-[32rem] overflow-y-auto'
			)}
		>
			{#each filteredSiblings as sib (sib.id)}
				{@const isCurrent = spell.id != null ? sib.id === spell.id : sib.name === spell.name}
				<CompendiumItemLink
					type="magick"
					target={sib}
					ariaCurrent={isCurrent ? 'page' : undefined}
					onclick={() => {
						if (isMobileDrawer) mobileRailOpen = false;
					}}
					class={cn(
						'flex items-center justify-between gap-2 px-2.5 py-2.5 transition-colors',
						isCurrent
							? 'border-l-2 border-l-primary bg-muted/60 font-semibold text-foreground'
							: 'text-muted-foreground hover:bg-muted/30 hover:text-foreground'
					)}
				>
					<span class="truncate text-sm">{sib.name}</span>
					<span
						class={cn(
							'shrink-0 font-mono text-xs tabular-nums',
							isCurrent ? 'font-bold text-primary' : 'text-muted-foreground'
						)}
					>
						{sib.mp_cost} MP
					</span>
				</CompendiumItemLink>
			{:else}
				<p class="py-4 text-center text-xs text-muted-foreground">No matching spells.</p>
			{/each}
		</nav>
	</div>
{/snippet}

<!-- Mobile Top Controls: Back + School Index Drawer Trigger -->
<div class="mb-4 flex items-center justify-between gap-2 border-b border-border pb-3 lg:hidden">
	<a
		href={resolve(
			spell.school
				? `/compendium?type=magick&school=${encodeURIComponent(spell.school)}`
				: '/compendium?type=magick'
		)}
		class="inline-flex items-center gap-1 text-xs font-semibold text-secondary hover:text-primary dark:text-accent"
	>
		<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4" />
		<span>{schoolLabel}</span>
	</a>

	{#if siblings.length > 1}
		<Button variant="outline" size="xs" onclick={() => (mobileRailOpen = true)}>
			<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} data-icon="inline-start" />
			<span>Browse {schoolLabel} ({siblings.length})</span>
		</Button>
	{/if}
</div>

<div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:gap-8">
	<!-- Desktop Left Sibling Index Rail -->
	<aside
		class="hidden lg:sticky lg:top-20 lg:col-span-3 lg:flex lg:flex-col lg:border-r lg:border-border lg:pr-6"
	>
		{@render siblingIndexContent(false)}
	</aside>

	<!-- Main Codex Folio -->
	<article class="flex min-w-0 flex-col gap-6 lg:col-span-9">
		<!-- Breadcrumb + Header + Copy Link -->
		<header class="flex flex-col gap-3 border-b border-border pb-5">
			<nav
				aria-label="Breadcrumb"
				class="hidden flex-wrap items-center gap-1.5 font-mono text-xs text-muted-foreground lg:flex"
			>
				<a href={resolve('/compendium')} class="hover:text-foreground">Compendium</a>
				<span>/</span>
				<a href={resolve('/compendium?type=magick')} class="hover:text-foreground">Magick Spells</a>
				{#if spell.school}
					<span>/</span>
					<a
						href={resolve(`/compendium?type=magick&school=${encodeURIComponent(spell.school)}`)}
						class="hover:text-foreground"
					>
						{spell.school}
					</a>
				{/if}
				<span>/</span>
				<span class="text-foreground">{spell.name}</span>
			</nav>

			<div class="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
				<div class="flex min-w-0 flex-col gap-2">
					<div class="flex flex-wrap items-center gap-1.5">
						{#if spell.school}
							<Badge variant="default">{spell.school}</Badge>
						{/if}
						<Badge variant="secondary" class="font-mono tabular-nums">
							{spell.mp_cost ?? 0} MP
						</Badge>
						{#if sourceName}
							<span class="font-mono text-xs text-muted-foreground sm:pl-1">
								Source: {sourceName}
							</span>
						{/if}
					</div>
					<h1
						class="font-serif text-2xl leading-tight font-bold tracking-tight break-words text-foreground sm:text-3xl lg:text-4xl"
					>
						{spell.name}
					</h1>
				</div>

				<div class="flex shrink-0 items-center gap-2">
					<Button variant="outline" size="sm" onclick={onCopyLink} class="w-full sm:w-auto">
						<HugeiconsIcon
							icon={copied ? CheckmarkCircle02Icon : Link01Icon}
							strokeWidth={2}
							data-icon="inline-start"
						/>
						<span>{copied ? 'Copied!' : 'Copy Link'}</span>
					</Button>
				</div>
			</div>
		</header>

		<!-- 4-Column Casting Metadata Strip (2x2 on Mobile) -->
		<section
			aria-label="Casting Metadata"
			class="grid grid-cols-2 gap-4 rounded-md border border-border bg-card p-4 md:grid-cols-4"
		>
			<div class="flex flex-col gap-0.5">
				<span class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
					School
				</span>
				<span class="text-sm font-semibold text-secondary dark:text-accent">
					{spell.school || '—'}
				</span>
			</div>
			<div class="flex flex-col gap-0.5">
				<span class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
					MP Cost
				</span>
				<span class="font-mono text-sm font-bold text-primary tabular-nums">
					{spell.mp_cost ?? 0} MP
				</span>
			</div>
			<div class="flex flex-col gap-0.5">
				<span class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
					Casting Time
				</span>
				<span class="text-sm font-semibold text-foreground">{spell.time || '—'}</span>
			</div>
			<div class="flex flex-col gap-0.5">
				<span class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
					Target
				</span>
				<span class="text-xs leading-snug text-pretty text-foreground sm:text-sm">
					{spell.target || '—'}
				</span>
			</div>
		</section>

		<!-- Effect Overview & Spellcraft Check -->
		{#if spell.description || spell.check}
			<section class="flex flex-col gap-2">
				<h2 class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent">
					Effect Overview
				</h2>
				{#if spell.description}
					<p
						class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
					>
						{spell.description}
					</p>
				{/if}
				{#if spell.check}
					<p class="max-w-prose text-sm leading-relaxed text-pretty text-muted-foreground">
						{spell.check}
					</p>
				{/if}
			</section>
		{/if}

		<!-- Structured Spellcraft DC Tiers Hairline Table -->
		{#if spell.dc_effects && spell.dc_effects.length > 0}
			<section class="flex flex-col gap-2.5">
				<h2 class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent">
					Spellcraft DC Tiers
				</h2>
				<div class="divide-y divide-border overflow-hidden rounded-md border border-border bg-card">
					{#each spell.dc_effects as tier, idx (`${tier.dc}-${idx}`)}
						<div
							class="flex flex-col gap-1.5 px-4 py-3 sm:grid sm:grid-cols-12 sm:items-start sm:gap-4"
						>
							<div class="sm:col-span-2">
								<span
									class={cn(
										'font-mono text-sm font-bold tabular-nums',
										idx === spell.dc_effects.length - 1
											? 'text-primary'
											: 'text-secondary dark:text-accent'
									)}
								>
									DC {tier.dc}
								</span>
							</div>
							<div class="text-sm leading-relaxed text-foreground sm:col-span-10">
								{tier.description}
							</div>
						</div>
					{/each}
				</div>
			</section>
		{/if}

		<!-- Special Rules Callout -->
		{#if spell.special}
			<section class="flex flex-col gap-1.5 rounded-md border border-border bg-muted/40 p-4">
				<h2 class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent">
					Special Rules
				</h2>
				<p class="text-sm leading-relaxed text-pretty text-foreground/90">{spell.special}</p>
			</section>
		{/if}

		<!-- Compatible High Arcana Section -->
		{#if compatibleHighArcana.length > 0}
			<section class="flex flex-col gap-3 border-t border-border pt-5">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div class="flex items-center gap-2">
						<HugeiconsIcon
							icon={SparklesIcon}
							strokeWidth={2}
							class="size-4 text-secondary dark:text-accent"
						/>
						<h2
							class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent"
						>
							Compatible High Arcana ({compatibleList.length})
						</h2>
					</div>
					{#if incompatibleList.length > 0}
						<Button
							variant="ghost"
							size="xs"
							onclick={() => (showIncompatible = !showIncompatible)}
						>
							{showIncompatible
								? 'Hide incompatible'
								: `Show incompatible (${incompatibleList.length})`}
						</Button>
					{/if}
				</div>

				{#if compatibleList.length > 0}
					<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
						{#each compatibleList as arcana (arcana.name)}
							<CompendiumItemLink
								type="high_arcana"
								target={arcana}
								sourceId={spell.source_id}
								class="group flex flex-col justify-between gap-1.5 rounded-md border border-border bg-card p-3.5 transition-colors hover:border-primary"
							>
								<div class="flex items-center justify-between gap-2">
									<span
										class="font-serif text-sm font-bold text-foreground group-hover:text-primary"
									>
										{arcana.name}
									</span>
									<Badge variant="secondary" class="text-[10px]">Compatible</Badge>
								</div>
								{#if arcana.effect_summary}
									<p class="text-xs leading-relaxed text-muted-foreground">
										{arcana.effect_summary}
									</p>
								{/if}
								{#if arcana.note}
									<p class="font-mono text-[11px] text-secondary dark:text-accent">
										Note: {arcana.note}
									</p>
								{/if}
							</CompendiumItemLink>
						{/each}
					</div>
				{:else}
					<p class="text-sm text-muted-foreground">
						No standard High Arcana modifications apply to this spell.
					</p>
				{/if}

				{#if showIncompatible && incompatibleList.length > 0}
					<div class="grid grid-cols-1 gap-2 pt-1 sm:grid-cols-2">
						{#each incompatibleList as arcana (arcana.name)}
							<CompendiumItemLink
								type="high_arcana"
								target={arcana}
								sourceId={spell.source_id}
								class="flex flex-col gap-1 rounded-md border border-border/60 bg-muted/20 p-3 opacity-80 transition-opacity hover:opacity-100"
							>
								<div class="flex items-center justify-between gap-2">
									<span class="text-xs font-semibold text-muted-foreground">{arcana.name}</span>
									<Badge variant="outline" class="text-[10px]">Incompatible</Badge>
								</div>
								<p class="text-xs text-muted-foreground">{arcana.reason}</p>
							</CompendiumItemLink>
						{/each}
					</div>
				{/if}
			</section>
		{/if}

		<!-- Previous / Next Entry Footer Links -->
		{#if previous || next}
			<nav
				aria-label="Adjacent spells"
				class="flex flex-col gap-2 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between"
			>
				{#if previous}
					<CompendiumItemLink
						type="magick"
						target={previous}
						class="inline-flex min-h-10 items-center gap-1.5 py-1.5 text-sm font-semibold text-muted-foreground transition-colors hover:text-primary sm:min-h-0 sm:py-0"
					>
						<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4 shrink-0" />
						<span class="truncate">Previous: {previous.name}</span>
					</CompendiumItemLink>
				{:else}
					<span></span>
				{/if}
				{#if next}
					<CompendiumItemLink
						type="magick"
						target={next}
						class="inline-flex min-h-10 items-center justify-end gap-1.5 py-1.5 text-sm font-semibold text-muted-foreground transition-colors hover:text-primary sm:min-h-0 sm:py-0"
					>
						<span class="truncate">Next: {next.name}</span>
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} class="size-4 shrink-0" />
					</CompendiumItemLink>
				{/if}
			</nav>
		{/if}
	</article>
</div>

<!-- Mobile School Sibling Spells Drawer -->
<Sheet.Root bind:open={mobileRailOpen}>
	<Sheet.Content side="left" class="w-full max-w-xs p-5">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{schoolLabel} Spells</Sheet.Title>
			<Sheet.Description>Browse sibling spells in {schoolLabel}.</Sheet.Description>
		</Sheet.Header>
		{@render siblingIndexContent(true)}
	</Sheet.Content>
</Sheet.Root>
