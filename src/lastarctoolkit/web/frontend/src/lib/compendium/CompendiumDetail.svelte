<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { ArrowRight01Icon, Cancel01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import {
		CATEGORY_MAP,
		type ClassEntry,
		type CompendiumEntry,
		type DCEffect,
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
		onNavigate?: (targetType: ElementType, name: string) => void;
		onClose?: () => void;
	}

	let { type, entry, onNavigate, onClose }: Props = $props();

	let categoryMeta = $derived(CATEGORY_MAP[type]);

	const EQUIPAGE_RESERVED_KEYS = new Set([
		'name',
		'category',
		'cost',
		'availability',
		'description',
		'crafting',
		'cursed_item',
		'bulk',
		'magicks'
	]);

	function formatKeyLabel(rawKey: string): string {
		return rawKey
			.replace(/_/g, ' ')
			.replace(/\b\w/g, (char) => char.toUpperCase());
	}

	function getEquipageExtraProps(item: EquipageEntry): [string, string][] {
		const pairs: [string, string][] = [];
		for (const [key, val] of Object.entries(item)) {
			if (EQUIPAGE_RESERVED_KEYS.has(key) || val == null || val === '') continue;
			pairs.push([formatKeyLabel(key), typeof val === 'object' ? JSON.stringify(val) : String(val)]);
		}
		return pairs;
	}
</script>

{#snippet statPill(label: string, value: string | number | undefined | null)}
	{#if value !== undefined && value !== null && String(value).trim() !== ''}
		<div class="bg-muted/40 border-border flex min-w-0 flex-col gap-0.5 rounded-lg border px-3 py-2">
			<span class="text-muted-foreground text-[11px] font-semibold tracking-wider uppercase">
				{label}
			</span>
			<span class="text-foreground text-sm font-medium break-words">{value}</span>
		</div>
	{/if}
{/snippet}

{#snippet entityLink(targetType: ElementType, name: string, suffix?: string)}
	<Button
		variant="outline"
		size="xs"
		onclick={() => onNavigate?.(targetType, name)}
		title={`View ${CATEGORY_MAP[targetType].singular}: ${name}`}
	>
		<span>{name}{suffix ? ` (${suffix})` : ''}</span>
		<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
	</Button>
{/snippet}

{#snippet dcEffectsTable(effects: DCEffect[] | undefined)}
	{#if effects && effects.length > 0}
		<div class="flex flex-col gap-2">
			<h4 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
				Check DC Effects
			</h4>
			<div class="border-border overflow-x-auto rounded-lg border">
				<Table.Root>
					<Table.Header>
						<Table.Row class="bg-muted/40">
							<Table.Head class="w-24 text-start font-semibold">DC</Table.Head>
							<Table.Head class="text-start font-semibold">Effect</Table.Head>
						</Table.Row>
					</Table.Header>
					<Table.Body>
						{#each effects as effect (`${effect.dc}-${effect.description}`)}
							<Table.Row>
								<Table.Cell class="align-top font-mono font-semibold">
									<Badge variant="secondary">DC {effect.dc}</Badge>
								</Table.Cell>
								<Table.Cell class="text-sm whitespace-normal">{effect.description}</Table.Cell>
							</Table.Row>
						{/each}
					</Table.Body>
				</Table.Root>
			</div>
		</div>
	{/if}
{/snippet}

<article class="flex min-w-0 flex-col gap-6">
	<!-- Top Banner / Title -->
	<header class="flex items-start justify-between gap-4">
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
						{@render entityLink('magick_schools', spell.school)}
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
			<h2 class="text-foreground text-2xl font-bold tracking-tight break-words">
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

	<Separator />

	<!-- MONSTER STAT BLOCK -->
	{#if type === 'monsters'}
		{@const monster = entry as MonsterEntry}
		{@const h = monster.header ?? {}}
		{@const def = monster.defence ?? {}}
		{@const off = monster.offence ?? {}}
		{@const stats = monster.statistics ?? {}}

		{#if h.description}
			<p class="text-muted-foreground text-sm leading-relaxed italic">{h.description}</p>
		{/if}

		<!-- Header / Vitals -->
		<section class="flex flex-col gap-3">
			<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
				Vitals & Senses
			</h3>
			<div class="grid grid-cols-2 gap-2 sm:grid-cols-3">
				{@render statPill('Hit Points (HP)', h.hp)}
				{@render statPill('Magic Points (MP)', h.mp)}
				{@render statPill('Initiative', h.init)}
				{@render statPill('Speed', h.speed)}
				{@render statPill('Alignment', h.alignment)}
				{@render statPill('Experience (XP)', h.xp)}
				{@render statPill('Senses', h.senses)}
				{@render statPill('Languages', h.languages)}
				{@render statPill('Behavior', h.behavior)}
			</div>
		</section>

		<!-- Defences -->
		{#if Object.keys(def).length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Defence
				</h3>
				<div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
					{@render statPill('Reflex', def.ref)}
					{@render statPill('Fortitude', def.fort)}
					{@render statPill('Will', def.will)}
					{@render statPill('Damage Reduction', def.dr)}
				</div>
				{#if (def.immunity && def.immunity.length > 0) || (def.weakness && def.weakness.length > 0)}
					<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
						{#if def.immunity && def.immunity.length > 0}
							{@render statPill('Immunities', def.immunity.join(', '))}
						{/if}
						{#if def.weakness && def.weakness.length > 0}
							{@render statPill('Weaknesses', def.weakness.join(', '))}
						{/if}
					</div>
				{/if}
			</section>
		{/if}

		<!-- Offence -->
		{#if (off.attacks && off.attacks.length > 0) || off.space || off.reach || (off.spells && off.spells.length > 0) || (off.performances && off.performances.length > 0)}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Offence
				</h3>
				{#if off.space || off.reach}
					<div class="grid grid-cols-2 gap-2">
						{@render statPill('Space', off.space)}
						{@render statPill('Reach', off.reach)}
					</div>
				{/if}
				{#if off.attacks && off.attacks.length > 0}
					<div class="flex flex-col gap-2">
						<span class="text-muted-foreground text-xs font-medium">Attacks</span>
						<ul class="flex flex-col gap-1.5">
							{#each off.attacks as attack (attack)}
								<li class="bg-muted/40 border-border rounded-lg border px-3 py-2 text-sm">
									{attack}
								</li>
							{/each}
						</ul>
					</div>
				{/if}
				{#if off.spells && off.spells.length > 0}
					<div class="flex flex-col gap-2">
						<span class="text-muted-foreground text-xs font-medium">Known Spells</span>
						<div class="flex flex-wrap gap-1.5">
							{#each off.spells as spellName (spellName)}
								{@render entityLink('magick', spellName)}
							{/each}
						</div>
					</div>
				{/if}
				{#if off.performances && off.performances.length > 0}
					<div class="flex flex-col gap-2">
						<span class="text-muted-foreground text-xs font-medium">Performances</span>
						<div class="flex flex-wrap gap-1.5">
							{#each off.performances as perfName (perfName)}
								{@render entityLink('performances', perfName)}
							{/each}
						</div>
					</div>
				{/if}
			</section>
		{/if}

		<!-- Statistics & Attributes -->
		{#if Object.keys(stats).length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Statistics
				</h3>
				{#if stats.attributes && Object.keys(stats.attributes).length > 0}
					<div class="grid grid-cols-4 gap-2 sm:grid-cols-8">
						{#each Object.entries(stats.attributes) as [attrKey, attrVal] (attrKey)}
							<div
								class="bg-muted/40 border-border flex flex-col items-center rounded-lg border p-2 text-center"
							>
								<span class="text-muted-foreground text-[10px] font-bold uppercase">{attrKey}</span>
								<span class="text-foreground font-mono text-sm font-semibold">{attrVal}</span>
							</div>
						{/each}
					</div>
				{/if}

				{#if stats.skills && Object.keys(stats.skills).length > 0}
					<div class="flex flex-col gap-2">
						<span class="text-muted-foreground text-xs font-medium">Skills</span>
						<div class="flex flex-wrap gap-1.5">
							{#each Object.entries(stats.skills) as [skillName, mod] (skillName)}
								{@render entityLink('skills', skillName, mod)}
							{/each}
						</div>
					</div>
				{/if}

				{#if stats.technicks && stats.technicks.length > 0}
					<div class="flex flex-col gap-2">
						<span class="text-muted-foreground text-xs font-medium">Technicks</span>
						<div class="flex flex-wrap gap-1.5">
							{#each stats.technicks as techName (techName)}
								{@render entityLink('technicks', techName)}
							{/each}
						</div>
					</div>
				{/if}

				{#if stats.talents && stats.talents.length > 0}
					{@render statPill('Talents', stats.talents.join(', '))}
				{/if}

				{#if stats.class_features && stats.class_features.length > 0}
					{@render statPill('Class Features', stats.class_features.join(', '))}
				{/if}
			</section>
		{/if}

		<!-- Special Abilities -->
		{#if monster.abilities && monster.abilities.length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Special Abilities
				</h3>
				<div class="flex flex-col gap-2.5">
					{#each monster.abilities as ability (ability.name)}
						<Card.Root class="py-3">
							<Card.Header class="px-4 py-0">
								<Card.Title class="text-sm font-semibold">{ability.name}</Card.Title>
							</Card.Header>
							{#if ability.description}
								<Card.Content class="px-4 pt-1 pb-0">
									<p class="text-muted-foreground text-sm leading-relaxed">{ability.description}</p>
								</Card.Content>
							{/if}
						</Card.Root>
					{/each}
				</div>
			</section>
		{/if}

	<!-- BASE CLASS SHEET -->
	{:else if type === 'classes'}
		{@const cls = entry as ClassEntry}
		{#if cls.description}
			<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">{cls.description}</p>
		{/if}

		<section class="flex flex-col gap-3">
			<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
				Class Statistics
			</h3>
			<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
				{@render statPill('Hit Points', cls.hit_points)}
				{@render statPill('Mana Points', cls.mana_points)}
				{@render statPill('Initiative', cls.initiative)}
				{@render statPill('Defence Bonuses', cls.defence_bonuses)}
				{@render statPill('Starting Gold', cls.starting_gold)}
				{@render statPill('Trained Skills', cls.class_skills?.trained)}
			</div>
		</section>

		{#if cls.class_skills?.skills && cls.class_skills.skills.length > 0}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Class Skills
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each cls.class_skills.skills as skillName (skillName)}
						{@render entityLink('skills', skillName)}
					{/each}
				</div>
			</section>
		{/if}

		{#if (cls.starting_technicks && cls.starting_technicks.length > 0) || (cls.bonus_technicks && cls.bonus_technicks.length > 0)}
			<section class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				{#if cls.starting_technicks && cls.starting_technicks.length > 0}
					<div class="flex flex-col gap-2">
						<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
							Starting Technicks
						</h3>
						<div class="flex flex-wrap gap-1.5">
							{#each cls.starting_technicks as tech (tech)}
								{@render entityLink('technicks', tech)}
							{/each}
						</div>
					</div>
				{/if}
				{#if cls.bonus_technicks && cls.bonus_technicks.length > 0}
					<div class="flex flex-col gap-2">
						<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
							Bonus Technicks
						</h3>
						<div class="flex flex-wrap gap-1.5">
							{#each cls.bonus_technicks as tech (tech)}
								{@render entityLink('technicks', tech)}
							{/each}
						</div>
					</div>
				{/if}
			</section>
		{/if}

		{#if cls.progression && cls.progression.length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Level Progression
				</h3>
				<div class="border-border overflow-x-auto rounded-lg border">
					<Table.Root>
						<Table.Header>
							<Table.Row class="bg-muted/40">
								<Table.Head class="w-20 text-start font-semibold">Level</Table.Head>
								<Table.Head class="text-start font-semibold">Features</Table.Head>
							</Table.Row>
						</Table.Header>
						<Table.Body>
							{#each cls.progression as row (row.level)}
								<Table.Row>
									<Table.Cell class="font-mono font-semibold">Lv. {row.level}</Table.Cell>
									<Table.Cell class="text-sm whitespace-normal">
										{row.features.length > 0 ? row.features.join(', ') : '—'}
									</Table.Cell>
								</Table.Row>
							{/each}
						</Table.Body>
					</Table.Root>
				</div>
			</section>
		{/if}

		{#if cls.talent_trees && cls.talent_trees.length > 0}
			<section class="flex flex-col gap-4">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Talent Trees
				</h3>
				{#each cls.talent_trees as tree (tree.name)}
					<Card.Root class="py-4">
						<Card.Header class="px-4 py-0">
							<Card.Title class="text-base font-bold">{tree.name}</Card.Title>
							{#if tree.description}
								<Card.Description>{tree.description}</Card.Description>
							{/if}
						</Card.Header>
						<Card.Content class="flex flex-col gap-2.5 px-4 pt-3 pb-0">
							{#each tree.talents as talent (talent.name)}
								<div class="bg-muted/30 border-border flex flex-col gap-1 rounded-lg border p-3">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<span class="text-sm font-semibold">{talent.name}</span>
										{#if talent.prerequisites && talent.prerequisites.length > 0}
											<Badge variant="outline">
												Requires: {talent.prerequisites.join(', ')}
											</Badge>
										{/if}
									</div>
									{#if talent.description}
										<p class="text-muted-foreground text-sm leading-relaxed">
											{talent.description}
										</p>
									{/if}
								</div>
							{/each}
						</Card.Content>
					</Card.Root>
				{/each}
			</section>
		{/if}

	<!-- RACE SHEET -->
	{:else if type === 'races'}
		{@const race = entry as RaceEntry}
		{#if race.metadata && Object.keys(race.metadata).length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Racial Characteristics
				</h3>
				<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
					{#each Object.entries(race.metadata) as [metaKey, metaVal] (metaKey)}
						{@render statPill(formatKeyLabel(metaKey), metaVal)}
					{/each}
				</div>
			</section>
		{/if}

		{#if race.traits && race.traits.length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Racial Traits
				</h3>
				<div class="flex flex-col gap-2.5">
					{#each race.traits as trait (trait.name)}
						<Card.Root class="py-3">
							<Card.Header class="px-4 py-0">
								<Card.Title class="text-sm font-semibold">{trait.name}</Card.Title>
							</Card.Header>
							{#if trait.description}
								<Card.Content class="px-4 pt-1 pb-0">
									<p class="text-muted-foreground text-sm leading-relaxed">{trait.description}</p>
								</Card.Content>
							{/if}
						</Card.Root>
					{/each}
				</div>
			</section>
		{/if}

		{#if race.technicks && race.technicks.length > 0}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Racial Technicks
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each race.technicks as techName (techName)}
						{@render entityLink('technicks', techName)}
					{/each}
				</div>
			</section>
		{/if}

	<!-- EQUIPAGE ITEM -->
	{:else if type === 'equipage'}
		{@const item = entry as EquipageEntry}
		{@const extraProps = getEquipageExtraProps(item)}

		<section class="grid grid-cols-2 gap-2 sm:grid-cols-3">
			{@render statPill('Category', item.category)}
			{@render statPill('Cost', item.cost ? `${item.cost} gil` : '—')}
			{@render statPill('Availability', item.availability)}
			{@render statPill('Bulk', item.bulk)}
			{#each extraProps as [label, val] (label)}
				{@render statPill(label, val)}
			{/each}
		</section>

		{#if item.description}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Description
				</h3>
				<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
					{item.description}
				</p>
			</section>
		{/if}

		{#if item.crafting}
			{@render statPill('Crafting Requirements', item.crafting)}
		{/if}

		{#if item.cursed_item}
			<div class="border-destructive/40 bg-destructive/10 rounded-lg border p-3">
				<span class="text-destructive text-xs font-bold tracking-wider uppercase">Cursed Item</span>
				<p class="text-foreground mt-1 text-sm">{item.cursed_item}</p>
			</div>
		{/if}

		{#if item.magicks && item.magicks.length > 0}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Associated Magick
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each item.magicks as spellName (spellName)}
						{@render entityLink('magick', spellName)}
					{/each}
				</div>
			</section>
		{/if}

	<!-- MAGICK SPELL -->
	{:else if type === 'magick'}
		{@const spell = entry as MagickEntry}
		<section class="grid grid-cols-2 gap-2 sm:grid-cols-4">
			{@render statPill('School', spell.school)}
			{@render statPill('MP Cost', spell.mp_cost)}
			{@render statPill('Casting Time', spell.time)}
			{@render statPill('Target', spell.target)}
		</section>

		{#if spell.check}
			{@render statPill('Spell Check', spell.check)}
		{/if}

		{#if spell.description}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Effect Overview
				</h3>
				<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
					{spell.description}
				</p>
			</section>
		{/if}

		{@render dcEffectsTable(spell.dc_effects)}

		{#if spell.special}
			{@render statPill('Special', spell.special)}
		{/if}

	<!-- PERFORMANCE -->
	{:else if type === 'performances'}
		{@const perf = entry as PerformanceEntry}
		{#if perf.check}
			{@render statPill('Perform Check', perf.check)}
		{/if}

		{#if perf.description}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Performance Effect
				</h3>
				<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
					{perf.description}
				</p>
			</section>
		{/if}

		{@render dcEffectsTable(perf.dc_effects)}

		{#if perf.special}
			{@render statPill('Special', perf.special)}
		{/if}

	<!-- SKILL -->
	{:else if type === 'skills'}
		{@const skill = entry as SkillEntry}
		<section class="grid grid-cols-2 gap-2 sm:grid-cols-4">
			{@render statPill('Key Attribute', skill.attribute)}
			{@render statPill('Trained Only', skill.trained_only ? 'Yes' : 'No')}
			{@render statPill('Armour Check Penalty', skill.armour_check_penalty ? 'Applies' : 'None')}
			{@render statPill('Action Time', skill.time)}
		</section>

		{#if skill.retry}
			{@render statPill('Retry', skill.retry)}
		{/if}

		{#if skill.description}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Overview
				</h3>
				<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
					{skill.description}
				</p>
			</section>
		{/if}

		{#if skill.actions && skill.actions.length > 0}
			<section class="flex flex-col gap-3">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Skill Actions
				</h3>
				<div class="flex flex-col gap-2.5">
					{#each skill.actions as action (action.name)}
						<Card.Root class="py-3">
							<Card.Header class="px-4 py-0">
								<div class="flex flex-wrap items-center justify-between gap-2">
									<Card.Title class="text-sm font-semibold">{action.name}</Card.Title>
									{#if action.trained_only}
										<Badge variant="secondary">Trained Only</Badge>
									{/if}
								</div>
							</Card.Header>
							{#if action.description}
								<Card.Content class="px-4 pt-1 pb-0">
									<p class="text-muted-foreground text-sm leading-relaxed">{action.description}</p>
								</Card.Content>
							{/if}
						</Card.Root>
					{/each}
				</div>
			</section>
		{/if}

		{#if skill.additional}
			{@render statPill('Additional Rules', skill.additional)}
		{/if}

		{#if skill.classes && skill.classes.length > 0}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Class Skill For
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each skill.classes as className (className)}
						{@render entityLink('classes', className)}
					{/each}
				</div>
			</section>
		{/if}

	<!-- TECHNICK -->
	{:else if type === 'technicks'}
		{@const tech = entry as TechnickEntry}
		{#if tech.prerequisites && tech.prerequisites.length > 0}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Prerequisites
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each tech.prerequisites as prereq (prereq)}
						<Badge variant="outline">{prereq}</Badge>
					{/each}
				</div>
			</section>
		{/if}

		{#if tech.description}
			<section class="flex flex-col gap-2">
				<h3 class="text-muted-foreground text-xs font-semibold tracking-wider uppercase">
					Benefit
				</h3>
				<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
					{tech.description}
				</p>
			</section>
		{/if}

		{#if tech.special}
			{@render statPill('Special', tech.special)}
		{/if}

	<!-- MAGICK SCHOOLS & HIGH ARCANA -->
	{:else}
		{@const simple = entry as NamedDescription}
		{#if simple.description}
			<p class="text-foreground/90 text-sm leading-relaxed whitespace-pre-line">
				{simple.description}
			</p>
		{/if}
	{/if}
</article>
