<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import {
		AlertCircleIcon,
		ArrowRight01Icon,
		BookOpen01Icon,
		CloudOffIcon,
		HardDriveIcon,
		Home01Icon,
		RefreshIcon,
		SparklesIcon,
		Sword01Icon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';

	let retrying = $state(false);
	let retryNotice = $state<string | null>(null);

	let status = $derived(page.status);
	let errorMessage = $derived(page.error?.message ?? 'An unexpected error occurred.');

	let isOffline = $derived(
		Boolean(
			page.error?.offline ||
			serverStatus.offline ||
			status === 502 ||
			status === 503 ||
			status === 504 ||
			(status >= 500 && isOfflineError(errorMessage))
		)
	);

	let isNotFound = $derived(status === 404 && !isOffline);

	let heading = $derived(
		isOffline ? 'Server Currently Offline' : isNotFound ? 'Page Not Found' : 'Something Went Wrong'
	);

	let subtitle = $derived(
		isOffline
			? 'Unable to reach the Last Arc API server. Rulebook lookups and cloud sync are temporarily unavailable, but your locally stored characters remain accessible in your browser vault.'
			: isNotFound
				? 'The page or compendium entry you requested could not be found.'
				: 'An unexpected error interrupted this page. You can retry or jump directly into your local workspaces below.'
	);

	async function handleRetry() {
		retrying = true;
		retryNotice = null;
		try {
			const online = await serverStatus.checkConnection();
			if (online || !isOffline) {
				await refreshAll();
			} else {
				retryNotice = 'Still unable to reach the server. Local browser vault access remains ready.';
			}
		} catch {
			retryNotice = 'Retry failed. Please check that the Last Arc backend server is running.';
		} finally {
			retrying = false;
		}
	}

	onMount(() => {
		void characterVault.init();
	});
</script>

<svelte:head>
	<title>{heading} — Last Arc Toolkit</title>
</svelte:head>

<main class="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-6 px-4 py-10 sm:px-6">
	<Card.Root class="border-border/80">
		<Card.Header class="gap-3 pb-4">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex items-center gap-2.5">
					<div
						class="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary"
					>
						<HugeiconsIcon
							icon={isOffline ? CloudOffIcon : AlertCircleIcon}
							strokeWidth={2}
							class="size-5"
						/>
					</div>
					<div class="flex flex-col">
						<Card.Title class="font-serif text-2xl font-bold tracking-tight">
							{heading}
						</Card.Title>
						<span class="font-mono text-xs text-muted-foreground">
							{isOffline ? 'Offline / Local Vault Mode' : `HTTP ${status}`}
						</span>
					</div>
				</div>

				<Badge variant={isOffline ? 'secondary' : 'outline'} class="font-mono">
					{isOffline ? 'Server Unreachable' : `Status ${status}`}
				</Badge>
			</div>

			<Card.Description class="text-sm leading-relaxed">
				{subtitle}
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-5">
			{#if !isOffline && errorMessage}
				<div
					class="rounded-xl border border-border/70 bg-muted/40 px-3.5 py-2.5 font-mono text-xs text-muted-foreground"
				>
					{errorMessage}
				</div>
			{/if}

			{#if retryNotice}
				<div
					class="rounded-xl border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-800 dark:text-amber-200"
				>
					{retryNotice}
				</div>
			{/if}

			<div class="flex flex-wrap items-center gap-2">
				<Button variant="default" size="sm" disabled={retrying} onclick={() => void handleRetry()}>
					{#if retrying}
						<Spinner data-icon="inline-start" />
					{:else}
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
					{/if}
					<span>{isOffline ? 'Retry Connection' : 'Try Again'}</span>
				</Button>

				<Button variant="outline" size="sm" href={resolve('/characters')}>
					<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
					<span>
						Local Characters{characterVault.localCount > 0 ? ` (${characterVault.localCount})` : ''}
					</span>
				</Button>

				<Button variant="ghost" size="sm" href={resolve('/')}>
					<HugeiconsIcon icon={Home01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Home</span>
				</Button>
			</div>

			{#if characterVault.visibleEnvelopes.length > 0}
				<Separator />

				<section aria-label="Locally Stored Characters" class="flex flex-col gap-3">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<div class="flex items-center gap-2">
							<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} class="size-4 text-primary" />
							<h2 class="font-serif text-base font-bold">
								Available Locally in Your Browser Vault
							</h2>
							<Badge variant="secondary" class="font-mono text-[11px]">
								{characterVault.visibleEnvelopes.length}
								{characterVault.visibleEnvelopes.length === 1 ? 'Hero' : 'Heroes'}
							</Badge>
						</div>
						<a
							href={resolve('/characters')}
							class="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
						>
							<span>Manage All</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} class="size-3.5" />
						</a>
					</div>

					<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
						{#each characterVault.visibleEnvelopes.slice(0, 6) as env (env.localId)}
							{@const char = env.record}
							<a
								href={resolve(
									env.cloudId
										? `/characters/sheet?id=${encodeURIComponent(env.cloudId)}&local_id=${encodeURIComponent(env.localId)}`
										: `/characters/sheet?local_id=${encodeURIComponent(env.localId)}`
								)}
								class="group flex items-center justify-between gap-3 rounded-xl border border-border/70 bg-muted/25 px-3.5 py-2.5 transition-colors hover:border-primary/50 hover:bg-muted/50"
							>
								<div class="flex min-w-0 flex-col gap-0.5">
									<span class="truncate font-serif text-sm font-bold group-hover:text-primary">
										{char.name}
									</span>
									<span class="truncate text-xs text-muted-foreground">
										Lv {char.level}{char.race_name ? ` · ${char.race_name}` : ''}{char.class_name
											? ` ${char.class_name}`
											: ''}
									</span>
								</div>
								<Badge variant="outline" class="shrink-0 font-mono text-[10px]">Sheet</Badge>
							</a>
						{/each}
					</div>
				</section>
			{/if}

			<Separator />

			<!-- Quick Workspace Links -->
			<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
				<a
					href={resolve('/characters')}
					class="flex items-center gap-2.5 rounded-xl border border-border/70 px-3 py-2.5 transition-colors hover:bg-muted/50"
				>
					<HugeiconsIcon icon={UserIcon} strokeWidth={2} class="size-4 shrink-0 text-primary" />
					<div class="flex min-w-0 flex-col">
						<span class="text-sm font-semibold">Characters</span>
						<span class="truncate text-xs text-muted-foreground">Local vault &amp; sheets</span>
					</div>
				</a>

				<a
					href={resolve('/compendium')}
					class="flex items-center gap-2.5 rounded-xl border border-border/70 px-3 py-2.5 transition-colors hover:bg-muted/50"
				>
					<HugeiconsIcon
						icon={BookOpen01Icon}
						strokeWidth={2}
						class="size-4 shrink-0 text-primary"
					/>
					<div class="flex min-w-0 flex-col">
						<span class="text-sm font-semibold">Compendium</span>
						<span class="truncate text-xs text-muted-foreground">Rules &amp; stat tables</span>
					</div>
				</a>

				<a
					href={resolve('/encounters')}
					class="flex items-center gap-2.5 rounded-xl border border-border/70 px-3 py-2.5 transition-colors hover:bg-muted/50"
				>
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 shrink-0 text-primary" />
					<div class="flex min-w-0 flex-col">
						<span class="text-sm font-semibold">Encounters</span>
						<span class="truncate text-xs text-muted-foreground">APL &amp; combat tracker</span>
					</div>
				</a>
			</div>

			{#if characterVault.visibleEnvelopes.length === 0}
				<div class="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-muted/30 p-3">
					<span class="text-xs text-muted-foreground">
						Need to start or restore a character offline? Import a <code>.lastarc.json</code> backup or
						open the Character Roster.
					</span>
					<Button variant="outline" size="xs" href={resolve('/characters/builder')}>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Character Builder</span>
					</Button>
				</div>
			{/if}
		</Card.Content>
	</Card.Root>
</main>
