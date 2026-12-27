<script lang="ts">
	import { Button, type ButtonSize, type ButtonVariant } from '#lib/components/ui/button/index.js';
	import { resolve } from '$app/paths';
	import type { Snippet } from 'svelte';
	import type { HTMLAnchorAttributes } from 'svelte/elements';
	import {
		getCompendiumItemSegment,
		normalizeCompendiumReferenceName,
		type CompendiumItemTarget,
		type ElementType
	} from './types.js';

	interface Props {
		type: ElementType;
		target: CompendiumItemTarget;
		as?: 'link' | 'button';
		variant?: ButtonVariant;
		size?: ButtonSize;
		class?: string;
		title?: string;
		ariaLabel?: string;
		ariaCurrent?: HTMLAnchorAttributes['aria-current'];
		openInNewTab?: boolean;
		onclick?: (event: MouseEvent) => void;
		children: Snippet;
	}

	let {
		type,
		target,
		as = 'link',
		variant = 'outline',
		size = 'xs',
		class: className,
		title,
		ariaLabel,
		ariaCurrent,
		openInNewTab = false,
		onclick,
		children
	}: Props = $props();

	let resolvedTarget = $derived(
		typeof target === 'string' ? normalizeCompendiumReferenceName(type, target) : target
	);
	let segment = $derived(getCompendiumItemSegment(resolvedTarget));
</script>

{#if as === 'button'}
	<Button
		{variant}
		{size}
		href={resolve('/compendium/[type]/[item]', { type, item: segment })}
		target={openInNewTab ? '_blank' : undefined}
		rel={openInNewTab ? 'noopener noreferrer' : undefined}
		class={className}
		{title}
		aria-label={ariaLabel}
		aria-current={ariaCurrent}
		{onclick}
	>
		{@render children()}
	</Button>
{:else}
	<a
		href={resolve('/compendium/[type]/[item]', { type, item: segment })}
		target={openInNewTab ? '_blank' : undefined}
		rel={openInNewTab ? 'noopener noreferrer' : undefined}
		class={className}
		{title}
		aria-label={ariaLabel}
		aria-current={ariaCurrent}
		{onclick}
	>
		{@render children()}
	</a>
{/if}
