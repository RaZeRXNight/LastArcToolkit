<script lang="ts">
	import {
		OVERSIZED_STR_ONE_HANDED_THRESHOLD,
		SHIELD_NON_PROFICIENT_CHECK_PENALTY,
		SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY,
		SHIELD_PROFICIENT_CUMULATIVE_PENALTY,
		classifyShieldForWielder
	} from '#lib/characters/calculator.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { cn } from '#lib/utils.js';
	import { Shield01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		size?: string | null;
		wielderSize?: string | null;
		wielderStr?: number;
		variant?: 'card' | 'compact';
		class?: string;
	}

	let {
		size = null,
		wielderSize = 'Medium',
		wielderStr = 10,
		variant = 'card',
		class: className
	}: Props = $props();

	let classification = $derived(classifyShieldForWielder({ size }, wielderSize, wielderStr));

	let skillRuleText = $derived.by(() => {
		if (classification.is_light) {
			return classification.must_use_light_skill ? 'Light Weapon' : 'Light Weapon or 1-Handed';
		}
		if (classification.is_heavy) {
			return `2-Handed (or 1-Handed with ${OVERSIZED_STR_ONE_HANDED_THRESHOLD}+ Str)`;
		}
		return '1-Handed';
	});
</script>

{#if variant === 'card'}
	<section aria-label="Shield Rules" class={cn('flex min-w-0 flex-col gap-2', className)}>
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex items-center gap-1.5">
				<HugeiconsIcon
					icon={Shield01Icon}
					strokeWidth={2}
					class="size-3.5 shrink-0 text-secondary dark:text-accent"
				/>
				<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
					Shield Rules
				</h3>
				<Badge variant="outline" class="px-1.5 py-0 font-mono text-[10px]">
					{classification.size_label}
				</Badge>
			</div>
			<span class="font-mono text-[11px] text-muted-foreground tabular-nums">
				{classification.bulk_label} (vs {wielderSize || 'Medium'})
			</span>
		</div>

		<div class="grid grid-cols-1 gap-1.5 sm:grid-cols-3">
			<div class="flex flex-col gap-0.5 rounded-lg border border-border bg-muted/40 px-2.5 py-2">
				<span class="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
					Weapon Skill
				</span>
				<span class="font-mono text-xs font-semibold text-foreground">{skillRuleText}</span>
			</div>
			<div class="flex flex-col gap-0.5 rounded-lg border border-border bg-muted/40 px-2.5 py-2">
				<span class="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
					Block Reaction
				</span>
				<span class="font-mono text-xs font-semibold text-foreground">
					Opposed roll vs Ref ({SHIELD_PROFICIENT_CUMULATIVE_PENALTY}/prior block)
				</span>
			</div>
			<div class="flex flex-col gap-0.5 rounded-lg border border-border bg-muted/40 px-2.5 py-2">
				<span class="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
					Not Proficient
				</span>
				<span class="font-mono text-xs font-semibold text-destructive">
					{SHIELD_NON_PROFICIENT_CHECK_PENALTY} check · {SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY}/prior
					block
				</span>
			</div>
		</div>

		<p class="text-xs leading-relaxed text-muted-foreground">
			As a Reaction, roll an opposed weapon skill check against attacks, abilities, spells, or area
			effects targeting your Ref Defence. Beating the opposing check negates the hit; repeated
			blocks before your next turn incur a cumulative penalty.
		</p>
	</section>
{:else}
	<div
		aria-label="Shield Size Classification"
		class={cn(
			'flex flex-wrap items-center gap-1 rounded-lg border border-border/70 bg-muted/30 px-2 py-1 font-mono text-[10px] text-muted-foreground',
			className
		)}
	>
		<HugeiconsIcon
			icon={Shield01Icon}
			strokeWidth={2}
			class="size-3 shrink-0 text-secondary dark:text-accent"
		/>
		<strong class="text-foreground">{classification.size_label}</strong>
		<span>·</span>
		<span>{skillRuleText}</span>
		<span>·</span>
		<span>{classification.bulk_label}</span>
	</div>
{/if}
