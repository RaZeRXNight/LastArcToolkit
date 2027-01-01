<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveMonsterAttackWeaponRange } from '#lib/shared/weaponRanges.js';
	import { formatCommaSpacing, formatMonsterAttack, type MonsterEntry } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';
	import MonsterLootSection from './MonsterLootSection.svelte';

	interface Props {
		monster: MonsterEntry;
	}

	let { monster }: Props = $props();

	let h = $derived(monster.header ?? {});
	let def = $derived(monster.defence ?? {});
	let off = $derived(monster.offence ?? {});
	let stats = $derived(monster.statistics ?? {});
	let hasItems = $derived(
		Boolean(
			monster.items &&
			((monster.items.equipped?.length ?? 0) > 0 ||
				(monster.items.loot?.length ?? 0) > 0 ||
				(monster.items.steal?.length ?? 0) > 0)
		)
	);
</script>

{#if h.description}
	<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground italic">
		{h.description}
	</p>
{/if}

<!-- Header / Vitals -->
<section class="flex min-w-0 flex-col gap-3">
	<h3 class="section-eyebrow section-eyebrow--muted">Vitals &amp; Senses</h3>
	<div class="flex flex-wrap items-stretch justify-evenly gap-2">
		{@render statPill('Hit Points (HP)', h.hp, 'min-w-28 flex-1')}
		{@render statPill('Magic Points (MP)', h.mp, 'min-w-28 flex-1')}
		{@render statPill('Initiative', h.init, 'min-w-28 flex-1')}
		{@render statPill(
			'Speed',
			h.speed ? formatCommaSpacing(h.speed) : undefined,
			'min-w-28 flex-1'
		)}
		{@render statPill('Alignment', h.alignment, 'min-w-28 flex-1')}
		{@render statPill('Experience (XP)', h.xp, 'min-w-28 flex-1')}
		{@render statPill(
			'Senses',
			h.senses ? formatCommaSpacing(h.senses) : undefined,
			'min-w-44 flex-1'
		)}
		{@render statPill(
			'Behavior',
			h.behavior ? formatCommaSpacing(h.behavior) : undefined,
			'min-w-36 flex-1'
		)}
	</div>
</section>

<!-- Languages -->
{#if h.languages}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="section-eyebrow section-eyebrow--muted">Languages</h3>
		<div class="overflow-hidden rounded-lg border border-border bg-muted/40 px-3 py-2">
			<p class="text-sm font-medium text-wrap wrap-break-word text-foreground">
				{formatCommaSpacing(h.languages)}
			</p>
		</div>
	</section>
{/if}

<!-- Defences -->
{#if Object.keys(def).length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Defence</h3>
		<div class="flex flex-wrap items-stretch justify-evenly gap-2">
			{@render statPill('Reflex', def.ref, 'min-w-28 flex-1')}
			{@render statPill('Fortitude', def.fort, 'min-w-28 flex-1')}
			{@render statPill('Will', def.will, 'min-w-28 flex-1')}
			{@render statPill('Damage Reduction', def.dr, 'min-w-28 flex-1')}
			{@render statPill('Threshold', def.threshold, 'min-w-28 flex-1')}
			{@render statPill('Fast Healing', def.fast_healing, 'min-w-28 flex-1')}
			{@render statPill('Block', def.block, 'min-w-28 flex-1')}
			{@render statPill('Parry', def.parry, 'min-w-28 flex-1')}
			{@render statPill('Dodge', def.dodge, 'min-w-28 flex-1')}
		</div>
		{#if (def.immunity && def.immunity.length > 0) || (def.resistance && def.resistance.length > 0) || (def.weakness && def.weakness.length > 0)}
			<div class="flex flex-wrap items-stretch justify-evenly gap-2">
				{#if def.immunity && def.immunity.length > 0}
					{@render statPill(
						'Immunities',
						formatCommaSpacing(def.immunity.join(', ')),
						'min-w-40 flex-1'
					)}
				{/if}
				{#if def.resistance && def.resistance.length > 0}
					{@render statPill(
						'Resistances',
						formatCommaSpacing(def.resistance.join(', ')),
						'min-w-40 flex-1'
					)}
				{/if}
				{#if def.weakness && def.weakness.length > 0}
					{@render statPill(
						'Weaknesses',
						formatCommaSpacing(def.weakness.join(', ')),
						'min-w-40 flex-1'
					)}
				{/if}
			</div>
		{/if}
	</section>
{/if}

<!-- Offence -->
{#if (off.attacks && off.attacks.length > 0) || off.space || off.reach || (off.spells && off.spells.length > 0) || (off.high_arcana && off.high_arcana.length > 0) || (off.performances && off.performances.length > 0)}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Offence</h3>
		{#if off.space || off.reach}
			<div class="flex flex-wrap items-stretch justify-evenly gap-2">
				{@render statPill('Space', off.space, 'min-w-28 flex-1')}
				{@render statPill('Reach', off.reach, 'min-w-28 flex-1')}
			</div>
		{/if}
		{#if off.attacks && off.attacks.length > 0}
			<div class="flex min-w-0 flex-col gap-2">
				<span class="text-xs font-medium text-muted-foreground">Attacks</span>
				<ul class="flex min-w-0 flex-col gap-1.5">
					{#each off.attacks as attack, index (`${formatMonsterAttack(attack)}-${index}`)}
						{@const attackRange = resolveMonsterAttackWeaponRange(attack, { monsterSize: h.size })}
						<li
							class="flex min-w-0 flex-col gap-1.5 overflow-hidden rounded-lg border border-border bg-muted/40 px-3 py-2 text-sm text-wrap wrap-break-word"
						>
							{#if typeof attack === 'string'}
								<span>{attack}</span>
							{:else}
								<div class="flex flex-wrap items-center gap-x-2 gap-y-1">
									{#if attack.type}
										<Badge variant="outline" class="shrink-0">{attack.type}</Badge>
									{/if}
									{#if attack.name}
										<span class="font-medium text-wrap wrap-break-word text-foreground">
											{attack.name}
										</span>
									{/if}
									{#if attack.bonus}
										<span class="font-mono font-semibold text-foreground">{attack.bonus}</span>
									{/if}
									{#if attack.damage}
										<span class="font-mono text-wrap wrap-break-word text-muted-foreground">
											({attack.damage})
										</span>
									{/if}
									{#if attack.notes}
										<span class="text-xs text-wrap wrap-break-word text-muted-foreground italic">
											{attack.notes}
										</span>
									{/if}
								</div>
							{/if}
							{#if attackRange}
								<WeaponRangeDisplay profile={attackRange} variant="compact" />
							{/if}
						</li>
					{/each}
				</ul>
			</div>
		{/if}
		{#if off.spells && off.spells.length > 0}
			<div class="flex min-w-0 flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">
					Known Spells{off.spell_check ? ` (${off.spell_check})` : ''}
				</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each off.spells as spellName (spellName)}
						{@render entityLink('magick', spellName, undefined, monster.source_id)}
					{/each}
				</div>
			</div>
		{/if}
		{#if off.high_arcana && off.high_arcana.length > 0}
			<div class="flex min-w-0 flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">High Arcana</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each off.high_arcana as arcanaName (arcanaName)}
						{@render entityLink('high_arcana', arcanaName, undefined, monster.source_id)}
					{/each}
				</div>
			</div>
		{/if}
		{#if off.performances && off.performances.length > 0}
			<div class="flex min-w-0 flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">
					Performances{off.performance_check ? ` (${off.performance_check})` : ''}
				</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each off.performances as perfName (perfName)}
						{@render entityLink('performances', perfName, undefined, monster.source_id)}
					{/each}
				</div>
			</div>
		{/if}
	</section>
{/if}

<!-- Statistics & Attributes -->
{#if Object.keys(stats).length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Statistics</h3>
		{#if stats.attributes && Object.keys(stats.attributes).length > 0}
			<div class="flex flex-wrap items-stretch justify-evenly gap-2">
				{#each Object.entries(stats.attributes) as [attrKey, attrVal] (attrKey)}
					<div
						class="flex min-w-16 flex-1 flex-col items-center overflow-hidden rounded-lg border border-border bg-muted/40 p-2 text-center"
					>
						<span class="text-[10px] font-bold text-muted-foreground uppercase">{attrKey}</span>
						<span class="font-mono text-sm font-semibold text-wrap wrap-break-word text-foreground">
							{attrVal}
						</span>
					</div>
				{/each}
			</div>
		{/if}

		{#if stats.skills && Object.keys(stats.skills).length > 0}
			<div class="flex min-w-0 flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">Skills</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each Object.entries(stats.skills) as [skillName, mod] (skillName)}
						{@render entityLink('skills', skillName, mod, monster.source_id)}
					{/each}
				</div>
			</div>
		{/if}

		{#if stats.technicks && stats.technicks.length > 0}
			<div class="flex min-w-0 flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">Technicks</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each stats.technicks as techName (techName)}
						{@render entityLink('technicks', techName, undefined, monster.source_id)}
					{/each}
				</div>
			</div>
		{/if}

		{#if stats.talents && stats.talents.length > 0}
			{@render statPill('Talents', formatCommaSpacing(stats.talents.join(', ')))}
		{/if}

		{#if stats.class_features && stats.class_features.length > 0}
			{@render statPill('Class Features', formatCommaSpacing(stats.class_features.join(', ')))}
		{/if}
	</section>
{/if}

<!-- Special Abilities -->
{#if monster.abilities && monster.abilities.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Special Abilities</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each monster.abilities as ability (ability.name)}
				<Card.Root class="min-w-0 py-3">
					<Card.Header class="px-4 py-0">
						<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
							{ability.name}
						</Card.Title>
					</Card.Header>
					{#if ability.description}
						<Card.Content class="px-4 pt-1 pb-0">
							<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground">
								{ability.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

<!-- Items: Equipped, Loot & Steal -->
{#if hasItems}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Items &amp; Loot</h3>
		<MonsterLootSection items={monster.items} variant="compact" />
	</section>
{/if}
