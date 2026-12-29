<script lang="ts">
	import { Button, type ButtonSize, type ButtonVariant } from '#lib/components/ui/button/index.js';
	import { resolve } from '$app/paths';
	import type { Snippet } from 'svelte';
	import type { HTMLAnchorAttributes } from 'svelte/elements';
	import {
		getCompendiumItemSegment,
		isNameBasedCompendiumTarget,
		normalizeCompendiumReferenceName,
		type CompendiumItemTarget,
		type ElementType
	} from './types.js';

	interface Props {
		type: ElementType;
		target: CompendiumItemTarget;
		sourceId?: string | null;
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
		sourceId = null,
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
	let encodedSegment = $derived(encodeURIComponent(segment));
	let itemHref = $derived.by(() => {
		const trimmedSourceId = sourceId?.trim();
		if (trimmedSourceId && isNameBasedCompendiumTarget(resolvedTarget, segment)) {
			return resolve(`/compendium/[type]/[item]?source_id=${encodeURIComponent(trimmedSourceId)}`, {
				type,
				item: encodedSegment
			});
		}
		return resolve('/compendium/[type]/[item]', {
			type,
			item: encodedSegment
		});
	});
</script>

{#if as === 'button'}
	<Button
		{variant}
		{size}
		href={itemHref}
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
		href={itemHref}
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
