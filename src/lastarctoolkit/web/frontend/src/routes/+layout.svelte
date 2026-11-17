<script lang="ts">
	import favicon from '#lib/assets/favicon.svg';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { BookOpen01Icon, Moon02Icon, Sun03Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import type { LayoutProps } from './$types';
	import './layout.css';

	let { children }: LayoutProps = $props();

	let isDark = $state(true);

	function applyTheme(dark: boolean) {
		isDark = dark;
		if (typeof document !== 'undefined') {
			document.documentElement.classList.toggle('dark', dark);
			document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
		}
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem('theme', dark ? 'dark' : 'light');
		}
	}

	onMount(() => {
		const savedTheme = localStorage.getItem('theme');
		const prefersDark = savedTheme ? savedTheme === 'dark' : true;
		applyTheme(prefersDark);
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="min-h-dvh w-full scroll-pt-20 bg-background text-foreground">
	<header
		class="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80"
	>
		<div
			class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6"
		>
			<div class="flex items-center gap-3">
				<div
					class="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-xs"
				>
					<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-5" />
				</div>
				<div class="flex flex-col">
					<div class="flex items-center gap-2">
						<span class="text-base font-bold tracking-tight">Last Arc Nexus</span>
						<Badge variant="secondary">Compendium</Badge>
					</div>
					<span class="hidden text-xs text-muted-foreground sm:inline">
						Rules, Bestiary, Classes, Magick & Equipment Reference
					</span>
				</div>
			</div>

			<div class="flex items-center gap-2">
				<Button
					variant="ghost"
					size="icon-sm"
					onclick={() => applyTheme(!isDark)}
					aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
					title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
				>
					<HugeiconsIcon icon={isDark ? Sun03Icon : Moon02Icon} strokeWidth={2} />
				</Button>
			</div>
		</div>
	</header>

	{@render children()}
</div>
