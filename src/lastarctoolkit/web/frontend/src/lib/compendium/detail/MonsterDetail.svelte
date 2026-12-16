<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { formatMonsterAttack, type MonsterEntry } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		monster: MonsterEntry;
	}

	let { monster }: Props = $props();

	let h = $derived(monster.header ?? {});
	let def = $derived(monster.defence ?? {});
	let off = $derived(monster.offence ?? {});
	let stats = $derived(monster.statistics ?? {});
</script>

{#if h.description}
	<p class="text-sm leading-relaxed text-muted-foreground italic">{h.description}</p>
{/if}

<!-- Header / Vitals -->
<section class="flex flex-col gap-3">
	<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
		Vitals & Senses
	</h3>
	<div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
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
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Defence</h3>
		<div class="grid grid-cols-1 gap-2 sm:grid-cols-4">
			{@render statPill('Reflex', def.ref)}
			{@render statPill('Fortitude', def.fort)}
			{@render statPill('Will', def.will)}
			{@render statPill('Damage Reduction', def.dr)}
			{@render statPill('Threshold', def.threshold)}
			{@render statPill('Fast Healing', def.fast_healing)}
			{@render statPill('Block', def.block)}
			{@render statPill('Parry', def.parry)}
			{@render statPill('Dodge', def.dodge)}
		</div>
		{#if (def.immunity && def.immunity.length > 0) || (def.resistance && def.resistance.length > 0) || (def.weakness && def.weakness.length > 0)}
			<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
				{#if def.immunity && def.immunity.length > 0}
					{@render statPill('Immunities', def.immunity.join(', '))}
				{/if}
				{#if def.resistance && def.resistance.length > 0}
					{@render statPill('Resistances', def.resistance.join(', '))}
				{/if}
				{#if def.weakness && def.weakness.length > 0}
					{@render statPill('Weaknesses', def.weakness.join(', '))}
				{/if}
			</div>
		{/if}
	</section>
{/if}

<!-- Offence -->
{#if (off.attacks && off.attacks.length > 0) || off.space || off.reach || (off.spells && off.spells.length > 0) || (off.high_arcana && off.high_arcana.length > 0) || (off.performances && off.performances.length > 0)}
	<section class="flex flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Offence</h3>
		{#if off.space || off.reach}
			<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
				{@render statPill('Space', off.space)}
				{@render statPill('Reach', off.reach)}
			</div>
		{/if}
		{#if off.attacks && off.attacks.length > 0}
			<div class="flex flex-col gap-2">
				<span class="text-xs font-medium text-muted-foreground">Attacks</span>
				<ul class="flex flex-col gap-1.5">
					{#each off.attacks as attack, index (`${formatMonsterAttack(attack)}-${index}`)}
						<li class="rounded-lg border border-border bg-muted/40 px-3 py-2 text-sm">
							{#if typeof attack === 'string'}
								{attack}
							{:else}
								<div class="flex flex-wrap items-center gap-x-2 gap-y-1">
									{#if attack.type}
										<Badge variant="outline" class="shrink-0">{attack.type}</Badge>
									{/if}
									{#if attack.name}
										<span class="font-medium text-foreground">{attack.name}</span>
									{/if}
									{#if attack.bonus}
										<span class="font-mono font-semibold text-foreground">{attack.bonus}</span>
									{/if}
									{#if attack.damage}
										<span class="font-mono text-muted-foreground">({attack.damage})</span>
									{/if}
									{#if attack.notes}
										<span class="text-xs text-muted-foreground italic">{attack.notes}</span>
									{/if}
								</div>
							{/if}
						</li>
					{/each}
				</ul>
			</div>
		{/if}
		{#if off.spells && off.spells.length > 0}
			<div class="flex flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">
					Known Spells{off.spell_check ? ` (${off.spell_check})` : ''}
				</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each off.spells as spellName (spellName)}
						{@render entityLink('magick', spellName)}
					{/each}
				</div>
			</div>
		{/if}
		{#if off.high_arcana && off.high_arcana.length > 0}
			<div class="flex flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">High Arcana</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each off.high_arcana as arcanaName (arcanaName)}
						{@render entityLink('high_arcana', arcanaName)}
					{/each}
				</div>
			</div>
		{/if}
		{#if off.performances && off.performances.length > 0}
			<div class="flex flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">
					Performances{off.performance_check ? ` (${off.performance_check})` : ''}
				</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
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
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Statistics</h3>
		{#if stats.attributes && Object.keys(stats.attributes).length > 0}
			<div class="grid grid-cols-4 gap-2 sm:grid-cols-8">
				{#each Object.entries(stats.attributes) as [attrKey, attrVal] (attrKey)}
					<div
						class="flex flex-col items-center rounded-lg border border-border bg-muted/40 p-2 text-center"
					>
						<span class="text-[10px] font-bold text-muted-foreground uppercase">{attrKey}</span>
						<span class="font-mono text-sm font-semibold text-foreground">{attrVal}</span>
					</div>
				{/each}
			</div>
		{/if}

		{#if stats.skills && Object.keys(stats.skills).length > 0}
			<div class="flex flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">Skills</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each Object.entries(stats.skills) as [skillName, mod] (skillName)}
						{@render entityLink('skills', skillName, mod)}
					{/each}
				</div>
			</div>
		{/if}

		{#if stats.technicks && stats.technicks.length > 0}
			<div class="flex flex-col gap-1.5">
				<span class="text-xs font-medium text-muted-foreground">Technicks</span>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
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
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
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
							<p class="text-sm leading-relaxed text-muted-foreground">{ability.description}</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}
