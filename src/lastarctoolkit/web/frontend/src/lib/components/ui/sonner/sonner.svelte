<script lang="ts">
	import {
		Alert02Icon,
		CheckmarkCircle02Icon,
		InformationCircleIcon,
		Loading03Icon,
		MultiplicationSignCircleIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { Toaster as Sonner, type ToasterProps as SonnerProps } from 'svelte-sonner';

	let {
		position = 'bottom-center',
		closeButton = true,
		visibleToasts = 4,
		toastOptions,
		mobileOffset = { bottom: '4.75rem' },
		...restProps
	}: SonnerProps = $props();

	let currentTheme = $state<'light' | 'dark'>('dark');

	$effect(() => {
		if (typeof document === 'undefined') return;
		const root = document.documentElement;
		const syncTheme = () => {
			currentTheme = root.classList.contains('dark') ? 'dark' : 'light';
		};
		syncTheme();
		const observer = new MutationObserver(syncTheme);
		observer.observe(root, { attributes: true, attributeFilter: ['class'] });
		return () => observer.disconnect();
	});
</script>

<Sonner
	theme={currentTheme}
	{position}
	{closeButton}
	{visibleToasts}
	{mobileOffset}
	class="toaster group"
	style="--normal-bg: var(--card); --normal-text: var(--card-foreground); --normal-border: var(--border); --border-radius: 0.75rem;"
	toastOptions={{
		...toastOptions,
		classes: {
			toast:
				'cn-toast !rounded-xl !border !border-border !bg-card !text-card-foreground !shadow-md !font-sans !px-4 !py-3 !gap-2.5',
			title: '!font-semibold !text-sm !leading-snug !text-current',
			description: '!text-xs !leading-relaxed !text-muted-foreground',
			success: '!border-primary/45 !bg-card !text-card-foreground',
			error: '!border-destructive/60 !bg-card !text-destructive',
			warning: '!border-amber-500/50 !bg-card !text-card-foreground',
			info: '!border-secondary/50 !bg-card !text-card-foreground',
			actionButton:
				'!rounded-full !bg-primary !text-primary-foreground !text-xs !font-semibold !px-3 !py-1',
			cancelButton:
				'!rounded-full !border !border-border !bg-muted !text-muted-foreground !text-xs !font-semibold !px-3 !py-1',
			closeButton:
				'!border !border-border !bg-card !text-muted-foreground hover:!text-foreground',
			...toastOptions?.classes
		}
	}}
	{...restProps}
>
	{#snippet loadingIcon()}
		<HugeiconsIcon icon={Loading03Icon} strokeWidth={2} class="size-4 animate-spin text-primary" />
	{/snippet}
	{#snippet successIcon()}
		<HugeiconsIcon
			icon={CheckmarkCircle02Icon}
			strokeWidth={2}
			class="size-4 text-primary"
		/>
	{/snippet}
	{#snippet errorIcon()}
		<HugeiconsIcon
			icon={MultiplicationSignCircleIcon}
			strokeWidth={2}
			class="size-4 text-destructive"
		/>
	{/snippet}
	{#snippet infoIcon()}
		<HugeiconsIcon
			icon={InformationCircleIcon}
			strokeWidth={2}
			class="size-4 text-secondary dark:text-accent"
		/>
	{/snippet}
	{#snippet warningIcon()}
		<HugeiconsIcon
			icon={Alert02Icon}
			strokeWidth={2}
			class="size-4 text-amber-600 dark:text-amber-400"
		/>
	{/snippet}
</Sonner>
