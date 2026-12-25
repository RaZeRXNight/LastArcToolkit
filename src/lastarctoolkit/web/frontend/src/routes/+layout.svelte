<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { serverStatus } from '#lib/api/status.svelte.js';
	import favicon from '#lib/assets/favicon.svg';
	import AuthSheet from '#lib/auth/AuthSheet.svelte';
	import NavMenu from '#lib/components/NavMenu.svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { CloudOffIcon, HardDriveIcon, RefreshIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { LayoutProps } from './$types';
	import './layout.css';

	let { children }: LayoutProps = $props();

	let isEncountersRoute = $derived(page.url.pathname.startsWith('/encounters'));
	let showOfflineBanner = $derived(serverStatus.offline && !page.error);

	async function handleRetryConnection() {
		const online = await serverStatus.checkConnection();
		if (online) {
			await refreshAll();
		}
	}
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div
	class="flex min-h-dvh w-full min-w-0 scroll-pt-20 flex-col overflow-x-clip bg-background text-foreground"
>
	<NavMenu fullWidth={isEncountersRoute} />

	{#if showOfflineBanner}
		<div
			role="status"
			aria-live="polite"
			class="border-b border-amber-500/35 bg-amber-500/10 text-amber-900 dark:text-amber-200"
		>
			<div
				class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs sm:px-6"
			>
				<div class="flex items-center gap-2">
					<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} class="size-4 shrink-0" />
					<span>
						<strong>Server offline</strong> — rulebook lookups and cloud sync are unavailable. Your locally
						stored characters remain accessible.
					</span>
				</div>
				<div class="flex items-center gap-2">
					<Button variant="outline" size="xs" href={resolve('/characters')}>
						<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
						<span>
							Local Characters{characterVault.localCount > 0
								? ` (${characterVault.localCount})`
								: ''}
						</span>
					</Button>
					<Button
						variant="outline"
						size="xs"
						disabled={serverStatus.checking}
						onclick={() => void handleRetryConnection()}
					>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>{serverStatus.checking ? 'Checking...' : 'Retry'}</span>
					</Button>
				</div>
			</div>
		</div>
	{/if}

	{@render children()}
</div>

<AuthSheet />
