<script lang="ts">
	import { MAX_BUILDER_LEVEL } from '#lib/characters/calculator.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { cn } from '#lib/utils.js';
	import { Cancel01Icon, MinusSignIcon, PlusSignIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		className: string;
		level: number;
		totalLevel: number;
		maxLevel?: number;
		maxClassLevel?: number;
		canRemove?: boolean;
		compact?: boolean;
		onAdjustLevel: (delta: number) => void;
		onRemove: () => void;
	}

	let {
		className,
		level,
		totalLevel,
		maxLevel = MAX_BUILDER_LEVEL,
		maxClassLevel = MAX_BUILDER_LEVEL,
		canRemove = true,
		compact = false,
		onAdjustLevel,
		onRemove
	}: Props = $props();

	let btnSizeClass = $derived(
		compact ? 'size-8 rounded-full sm:size-7' : 'size-10 rounded-full sm:size-8'
	);
</script>

<div class="flex shrink-0 items-center gap-1.5">
	<Button
		type="button"
		variant="outline"
		size="icon"
		class={btnSizeClass}
		disabled={level <= 1}
		onclick={() => onAdjustLevel(-1)}
		aria-label={`Decrease ${className} level`}
	>
		<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
	</Button>

	<span
		class={cn(
			'text-center font-mono font-bold text-foreground tabular-nums',
			compact ? 'min-w-10 text-xs' : 'min-w-11 text-sm'
		)}
	>
		Lv {level}
	</span>

	<Button
		type="button"
		variant="outline"
		size="icon"
		class={btnSizeClass}
		disabled={totalLevel >= maxLevel || level >= maxClassLevel}
		onclick={() => onAdjustLevel(1)}
		aria-label={`Increase ${className} level`}
	>
		<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
	</Button>

	{#if canRemove}
		<Button
			type="button"
			variant="ghost"
			size="icon"
			class={cn(
				'text-muted-foreground hover:text-destructive',
				compact ? 'size-8 sm:size-7' : 'size-10 sm:size-8'
			)}
			onclick={onRemove}
			aria-label={`Remove ${className}`}
			title={`Remove ${className}`}
		>
			<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
		</Button>
	{/if}
</div>
