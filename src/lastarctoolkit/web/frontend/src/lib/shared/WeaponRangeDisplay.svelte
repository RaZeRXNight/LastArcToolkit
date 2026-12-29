<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { cn } from '#lib/utils.js';
	import { Target02Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { WeaponRangeBand, WeaponRangeProfile } from './weaponRanges.js';

	interface Props {
		profile: WeaponRangeProfile;
		variant?: 'table' | 'compact';
		/** Optional base attack modifier to display effective range-adjusted rolls in tooltips. */
		baseAttackMod?: number | null;
		class?: string;
	}

	let { profile, variant = 'compact', baseAttackMod = null, class: className }: Props = $props();

	function formatMod(value: number): string {
		return value >= 0 ? `+${value}` : `${value}`;
	}

	function bandTitle(band: WeaponRangeBand): string {
		const base = `${band.label}: ${band.rangeText} squares (${band.penaltyLabel})`;
		if (baseAttackMod == null || !Number.isFinite(baseAttackMod)) {
			return base;
		}
		return `${base} · Effective Attack ${formatMod(baseAttackMod + band.penalty)}`;
	}

	let rangeHeading = $derived(
		profile.isThrown ? 'Thrown Range' : `Weapon Range (${profile.label})`
	);
</script>

{#if variant === 'table'}
	<section aria-label={rangeHeading} class={cn('flex min-w-0 flex-col gap-2', className)}>
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex items-center gap-1.5">
				<HugeiconsIcon
					icon={Target02Icon}
					strokeWidth={2}
					class="size-3.5 shrink-0 text-secondary dark:text-accent"
				/>
				<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
					Weapon Ranges
				</h3>
				<Badge variant="outline" class="px-1.5 py-0 font-mono text-[10px]">
					{profile.label}
				</Badge>
			</div>
			<span class="font-mono text-[11px] text-muted-foreground tabular-nums">
				Max {profile.maxRange} sq
			</span>
		</div>

		<div class="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
			{#each profile.bands as band (band.id)}
				<div
					title={bandTitle(band)}
					class="flex min-w-0 flex-col justify-between gap-1 rounded-lg border border-border bg-muted/40 px-2.5 py-2"
				>
					<div class="flex items-center justify-between gap-1">
						<span
							class="truncate text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							{band.label}
						</span>
						<span
							class={cn(
								'shrink-0 font-mono text-[10px] font-bold tabular-nums',
								band.penalty === 0
									? 'text-secondary dark:text-accent'
									: band.penalty <= -10
										? 'text-destructive'
										: 'text-muted-foreground'
							)}
						>
							{band.penalty === 0 ? '0' : band.penaltyLabel}
						</span>
					</div>
					<div class="flex items-baseline justify-between gap-1">
						<span class="font-mono text-sm font-bold text-foreground tabular-nums">
							{band.rangeText}
						</span>
						<span class="font-mono text-[10px] text-muted-foreground">sq</span>
					</div>
				</div>
			{/each}
		</div>
	</section>
{:else}
	<div
		aria-label={rangeHeading}
		class={cn(
			'flex flex-wrap items-center gap-1 rounded-lg border border-border/70 bg-muted/30 px-2 py-1 text-[11px]',
			className
		)}
	>
		<span
			class="inline-flex shrink-0 items-center gap-1 pe-0.5 font-semibold text-muted-foreground"
			title={`${rangeHeading} in squares`}
		>
			<HugeiconsIcon
				icon={Target02Icon}
				strokeWidth={2}
				class="size-3 shrink-0 text-secondary dark:text-accent"
			/>
			<span>{profile.isThrown ? 'Thrown' : profile.label}</span>
		</span>

		<div class="flex flex-wrap items-center gap-1 font-mono text-[10px] tabular-nums">
			{#each profile.bands as band (band.id)}
				<span
					title={bandTitle(band)}
					class={cn(
						'inline-flex items-center gap-1 rounded border px-1.5 py-0.5 leading-none',
						band.penalty === 0
							? 'border-secondary/35 bg-secondary/10 font-semibold text-foreground'
							: 'border-border/70 bg-background/70 text-muted-foreground'
					)}
				>
					<span>{band.shortLabel}</span>
					<strong class="font-semibold text-foreground">{band.rangeText}</strong>
					{#if band.penalty !== 0}
						<span class={cn(band.penalty <= -10 && 'text-destructive')}>
							({band.penaltyLabel})
						</span>
					{/if}
				</span>
			{/each}
		</div>
	</div>
{/if}
