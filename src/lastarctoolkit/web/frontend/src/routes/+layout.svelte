<script lang="ts">
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import AuthSheet from '#lib/auth/AuthSheet.svelte';
	import NavMenu from '#lib/components/NavMenu.svelte';
	import type { LayoutProps } from './$types';
	import './layout.css';

	let { children }: LayoutProps = $props();

	let isEncountersRoute = $derived(page.url.pathname.startsWith('/encounters'));
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

{#if isEncountersRoute}
	{@render children()}
{:else}
	<div class="min-h-dvh w-full scroll-pt-20 bg-background text-foreground">
		<NavMenu />
		{@render children()}
	</div>
{/if}

<AuthSheet />
