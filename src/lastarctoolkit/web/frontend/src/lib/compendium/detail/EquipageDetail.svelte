<script lang="ts">
	import { classifyShieldForWielder } from '#lib/characters/calculator.js';
	import { isShieldCategory } from '#lib/characters/equipSlots.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { EQUIPAGE_RESERVED_KEYS } from '#lib/constants.js';
	import {
		isMagickScrollCategory,
		isOrchestralScoreCategory,
		resolveScrollOrScoreTarget
	} from '#lib/shared/scrollLinks.js';
	import ShieldRulesDisplay from '#lib/shared/ShieldRulesDisplay.svelte';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveEquipageWeaponRange } from '#lib/shared/weaponRanges.js';
	import { ArrowUpRight01Icon, MagicWand01Icon, MusicNote01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import { expandCompendiumEntityLinks, type EquipageEntry } from '../types.js';
	import { formatKeyLabel, statPill } from './DetailPrimitives.svelte';

	interface Props {
		item: EquipageEntry;
	}

	let { item }: Props = $props();

	let isShield = $derived(isShieldCategory(item.category));
	let isMagickScroll = $derived(isMagickScrollCategory(item.category));
	let isOrchestralScore = $derived(isOrchestralScoreCategory(item.category));
	let shieldSize = $derived(typeof item.size === 'string' ? item.size : undefined);
	let effectiveBulk = $derived(
		item.bulk || (isShield ? classifyShieldForWielder({ size: shieldSize }).bulk_label : undefined)
	);

	let learnableTarget = $derived(
		resolveScrollOrScoreTarget({
			name: item.name,
			category: item.category,
			effect: typeof item.effect === 'string' ? item.effect : undefined,
			description: item.description,
			magicks: item.magicks,
			performances: item.performances
		})
	);

	let associatedMagickLinks = $derived.by(() => {
		const names: string[] = [];
		const seen: Record<string, true> = {};
		const pushName = (raw: string | undefined | null) => {
			const clean = (raw ?? '').trim();
			const key = clean.toLowerCase();
			if (!clean || seen[key]) return;
			seen[key] = true;
			names.push(clean);
		};
		for (const m of item.magicks ?? []) pushName(m);
		if (learnableTarget?.kind === 'magick') pushName(learnableTarget.name);
		return names.flatMap((name) => expandCompendiumEntityLinks('magick', name));
	});

	let associatedPerformanceLinks = $derived.by(() => {
		const names: string[] = [];
		const seen: Record<string, true> = {};
		const pushName = (raw: string | undefined | null) => {
			const clean = (raw ?? '').trim();
			const key = clean.toLowerCase();
			if (!clean || seen[key]) return;
			seen[key] = true;
			names.push(clean);
		};
		for (const p of item.performances ?? []) pushName(p);
		if (learnableTarget?.kind === 'performances') pushName(learnableTarget.name);
		return names.flatMap((name) => expandCompendiumEntityLinks('performances', name));
	});

	let weaponRange = $derived(
		resolveEquipageWeaponRange({
			name: item.name,
			category: item.category,
			size: shieldSize,
			description: item.description
		})
	);

	let craftingSkillInfo = $derived.by(() => {
		const mats = item.crafting_materials ?? [];
		const withMeta = mats.find((m) => m.craft_skill || m.craft_dc != null);
		if (!withMeta) return null;
		return {
			skill: withMeta.craft_skill ?? null,
			dc: withMeta.craft_dc ?? null
		};
	});

	let extraProps = $derived.by(() => {
		const pairs: [string, string][] = [];
		for (const [key, val] of Object.entries(item)) {
			if (EQUIPAGE_RESERVED_KEYS.has(key) || val == null || val === '') continue;
			pairs.push([
				formatKeyLabel(key),
				typeof val === 'object' ? JSON.stringify(val) : String(val)
			]);
		}
		return pairs;
	});
</script>

<section class="flex min-w-0 flex-wrap items-stretch justify-evenly gap-2">
	{@render statPill('Category', item.category, 'min-w-28 flex-1')}
	{@render statPill('Cost', item.cost ? `${item.cost} gil` : '—', 'min-w-28 flex-1')}
	{@render statPill('Availability', item.availability, 'min-w-28 flex-1')}
	{@render statPill('Bulk', effectiveBulk, 'min-w-28 flex-1')}
	{#each extraProps as [label, val] (label)}
		{@render statPill(label, val, 'min-w-28 flex-1')}
	{/each}
</section>

{#if weaponRange}
	<WeaponRangeDisplay profile={weaponRange} variant="table" />
{/if}

{#if isShield}
	<ShieldRulesDisplay size={shieldSize} variant="card" />
{/if}

{#if item.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="section-eyebrow section-eyebrow--muted">Description</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{item.description}
		</p>
	</section>
{/if}

{#if item.crafting || (item.crafting_materials && item.crafting_materials.length > 0)}
	<section class="flex min-w-0 flex-col gap-2.5 rounded-lg border border-border bg-muted/30 p-3.5">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h3 class="section-eyebrow section-eyebrow--muted">Crafting Requirements</h3>
			{#if craftingSkillInfo && (craftingSkillInfo.skill || craftingSkillInfo.dc != null)}
				<Badge variant="secondary" class="font-mono text-[11px]">
					{[
						craftingSkillInfo.skill,
						craftingSkillInfo.dc != null ? `DC ${craftingSkillInfo.dc}` : null
					]
						.filter(Boolean)
						.join(' · ')}
				</Badge>
			{/if}
		</div>

		{#if item.crafting_materials && item.crafting_materials.length > 0}
			<div class="flex flex-wrap gap-1.5">
				{#each item.crafting_materials as mat, idx (`mat-${mat.name}-${idx}`)}
					{#if mat.equipage_id != null}
						<CompendiumItemLink
							type="equipage"
							target={{
								id: mat.equipage_id,
								name: mat.equipage_name ?? mat.name,
								slug: mat.equipage_slug
							}}
							sourceId={mat.equipage_source_id}
							title={`View Crafting Material: ${mat.equipage_name ?? mat.name}`}
							class="group inline-flex max-w-full items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1 text-xs font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
						>
							<span class="truncate">{mat.name}</span>
							<Badge variant="secondary" class="h-4 px-1.5 py-0 font-mono text-[10px] tabular-nums">
								×{mat.quantity}
							</Badge>
							<HugeiconsIcon
								icon={ArrowUpRight01Icon}
								strokeWidth={2}
								class="size-3 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
							/>
						</CompendiumItemLink>
					{:else}
						<span
							class="inline-flex max-w-full items-center gap-1.5 rounded-md border border-border bg-card/70 px-2.5 py-1 text-xs text-foreground"
						>
							<span class="truncate">{mat.name}</span>
							<Badge variant="outline" class="h-4 px-1.5 py-0 font-mono text-[10px] tabular-nums">
								×{mat.quantity}
							</Badge>
						</span>
					{/if}
				{/each}
			</div>
		{/if}

		{#if item.crafting}
			<p class="font-mono text-xs text-wrap wrap-break-word text-muted-foreground">
				{item.crafting}
			</p>
		{/if}
	</section>
{/if}

{#if item.cursed_item}
	<div class="overflow-hidden rounded-lg border border-destructive/40 bg-destructive/10 p-3">
		<span class="text-xs font-bold tracking-wider text-destructive uppercase">Cursed Item</span>
		<p class="mt-1 text-sm text-wrap wrap-break-word text-foreground">{item.cursed_item}</p>
	</div>
{/if}

{#if associatedMagickLinks.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="section-eyebrow section-eyebrow--muted">
			{isMagickScroll ? 'Attached Magick Spell' : 'Associated Magick'}
		</h3>
		<div class="flex flex-wrap gap-2">
			{#each associatedMagickLinks as link, idx (`magick-${link.target}-${idx}`)}
				<CompendiumItemLink
					type="magick"
					target={link.target}
					sourceId={item.source_id}
					title={`View Magick Spell: ${link.label}`}
					class="group inline-flex max-w-full items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 text-sm font-semibold text-foreground transition-colors hover:border-primary hover:bg-primary/5 hover:text-primary"
				>
					<HugeiconsIcon
						icon={MagicWand01Icon}
						strokeWidth={2}
						class="size-4 shrink-0 text-primary"
					/>
					<span class="truncate">{link.label}</span>
					{#if isMagickScroll && learnableTarget?.school}
						<Badge variant="outline" class="shrink-0 text-[10px]">{learnableTarget.school}</Badge>
					{/if}
					<HugeiconsIcon
						icon={ArrowUpRight01Icon}
						strokeWidth={2}
						class="size-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
					/>
				</CompendiumItemLink>
			{/each}
		</div>
	</section>
{/if}

{#if associatedPerformanceLinks.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="section-eyebrow section-eyebrow--muted">
			{isOrchestralScore ? 'Attached Performance' : 'Associated Performance'}
		</h3>
		<div class="flex flex-wrap gap-2">
			{#each associatedPerformanceLinks as link, idx (`perf-${link.target}-${idx}`)}
				<CompendiumItemLink
					type="performances"
					target={link.target}
					sourceId={item.source_id}
					title={`View Performance: ${link.label}`}
					class="group inline-flex max-w-full items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 text-sm font-semibold text-foreground transition-colors hover:border-primary hover:bg-primary/5 hover:text-primary"
				>
					<HugeiconsIcon
						icon={MusicNote01Icon}
						strokeWidth={2}
						class="size-4 shrink-0 text-primary"
					/>
					<span class="truncate">{link.label}</span>
					<HugeiconsIcon
						icon={ArrowUpRight01Icon}
						strokeWidth={2}
						class="size-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
					/>
				</CompendiumItemLink>
			{/each}
		</div>
	</section>
{/if}
