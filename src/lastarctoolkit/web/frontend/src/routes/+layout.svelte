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

<div
	class="flex min-h-dvh w-full min-w-0 scroll-pt-20 flex-col overflow-x-clip bg-background text-foreground"
>
	<NavMenu fullWidth={isEncountersRoute} />
	{@render children()}
</div>

<AuthSheet />
