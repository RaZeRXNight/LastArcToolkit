<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import { refreshAll } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		ArrowLeft01Icon,
		BookOpen01Icon,
		CloudOffIcon,
		HardDriveIcon,
		RefreshIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onDestroy } from 'svelte';
	import {
		isElementType,
		type CompendiumItemDetailResponse,
		type ElementType,
		type MagickEntry,
		type MonsterEntry
	} from '../types.js';
	import BestiaryItemView from './BestiaryItemView.svelte';
	import EditorialDossierView from './EditorialDossierView.svelte';
	import MagickItemView from './MagickItemView.svelte';

	interface Props {
		rawType: string;
		rawIdentifier: string;
		detail?: CompendiumItemDetailResponse | null;
		notFound?: boolean;
		errorMessage?: string | null;
	}

	let {
		rawType,
		rawIdentifier,
		detail = null,
		notFound = false,
		errorMessage = null
	}: Props = $props();

	let resolvedType = $derived<ElementType | null>(isElementType(rawType) ? rawType : null);
	let effectiveNotFound = $derived(notFound || !resolvedType || !rawIdentifier?.trim());
	let isViewportFitHighArcana = $derived(
		resolvedType === 'high_arcana' && Boolean(detail) && !effectiveNotFound && !errorMessage
	);
	let isOffline = $derived(
		Boolean(errorMessage && (isOfflineError(errorMessage) || serverStatus.offline))
	);
	let retrying = $state(false);

	async function handleRetry() {
		retrying = true;
		try {
			await serverStatus.checkConnection();
			await refreshAll();
		} finally {
			retrying = false;
		}
	}

	let copied = $state(false);
	let copyTimer: ReturnType<typeof setTimeout> | null = null;

	let pageTitle = $derived.by(() => {
		if (detail?.item?.name && resolvedType) {
			return `${detail.item.name} — ${CATEGORY_MAP[resolvedType].label} | Last Arc Compendium`;
		}
		if (resolvedType) {
			return `${CATEGORY_MAP[resolvedType].label} | Last Arc Compendium`;
		}
		return 'Compendium Entry | Last Arc Toolkit';
	});

	function handleCopyLink() {
		if (typeof window === 'undefined' || !navigator.clipboard) return;
		void navigator.clipboard.writeText(window.location.href).then(() => {
			copied = true;
			if (copyTimer) clearTimeout(copyTimer);
			copyTimer = setTimeout(() => {
				copied = false;
				copyTimer = null;
			}, 2000);
		});
	}

	onDestroy(() => {
		if (copyTimer) {
			clearTimeout(copyTimer);
			copyTimer = null;
		}
	});
</script>

<svelte:head>
	<title>{pageTitle}</title>
</svelte:head>

<div
	class={isViewportFitHighArcana
		? 'flex flex-1 flex-col justify-between lg:h-[calc(100dvh-var(--nav-height))] lg:max-h-[calc(100dvh-var(--nav-height))] lg:flex-none lg:overflow-hidden'
		: 'flex flex-1 flex-col justify-between'}
>
	<main
		class={isViewportFitHighArcana
			? 'mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-4 sm:px-6 lg:min-h-0 lg:overflow-hidden lg:py-5'
			: 'mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-5 sm:px-6 sm:py-8'}
	>
		{#if effectiveNotFound}
			<Card.Root class="py-12">
				<Empty.Root>
					<Empty.Header>
						<Empty.Media variant="icon">
							<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} />
						</Empty.Media>
						<Empty.Title>Compendium entry not found</Empty.Title>
						<Empty.Description>
							We couldn’t find that rulebook entry. It may have been renamed, removed, or belong to
							a different category.
						</Empty.Description>
					</Empty.Header>
					<Empty.Content>
						<Button
							variant="outline"
							href={resolve(resolvedType ? `/compendium?type=${resolvedType}` : '/compendium')}
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>
								Back to {resolvedType ? CATEGORY_MAP[resolvedType].label : 'Compendium'}
							</span>
						</Button>
					</Empty.Content>
				</Empty.Root>
			</Card.Root>
		{:else if errorMessage && isOffline}
			<Card.Root class="py-12">
				<Empty.Root>
					<Empty.Header>
						<Empty.Media variant="icon">
							<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} />
						</Empty.Media>
						<Empty.Title>Server currently offline</Empty.Title>
						<Empty.Description>
							Unable to load this rulebook entry while the Last Arc API server is unreachable. Your
							locally stored characters remain available in the browser vault.
						</Empty.Description>
					</Empty.Header>
					<Empty.Content>
						<div class="flex flex-wrap items-center justify-center gap-2">
							<Button
								variant="default"
								size="sm"
								disabled={retrying}
								onclick={() => void handleRetry()}
							>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								<span>{retrying ? 'Retrying...' : 'Retry Connection'}</span>
							</Button>
							<Button variant="outline" size="sm" href={resolve('/characters')}>
								<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Local Characters</span>
							</Button>
							<Button
								variant="ghost"
								size="sm"
								href={resolve(resolvedType ? `/compendium?type=${resolvedType}` : '/compendium')}
							>
								<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Back to Compendium</span>
							</Button>
						</div>
					</Empty.Content>
				</Empty.Root>
			</Card.Root>
		{:else if errorMessage}
			<Alert.Root variant="destructive">
				<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
				<Alert.Title>Failed to load entry</Alert.Title>
				<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
					<span>{errorMessage}</span>
					<Button
						variant="outline"
						size="xs"
						href={resolve(resolvedType ? `/compendium?type=${resolvedType}` : '/compendium')}
					>
						Return to Compendium
					</Button>
				</Alert.Description>
			</Alert.Root>
		{:else if detail && resolvedType}
			{#if resolvedType === 'monsters'}
				<BestiaryItemView
					monster={detail.item as MonsterEntry}
					sourceName={detail.source?.name ?? null}
					previous={detail.previous}
					next={detail.next}
					related={detail.related}
					{copied}
					onCopyLink={handleCopyLink}
				/>
			{:else if resolvedType === 'magick'}
				<MagickItemView
					spell={detail.item as MagickEntry}
					sourceName={detail.source?.name ?? null}
					siblings={detail.siblings ?? []}
					compatibleHighArcana={detail.compatible_high_arcana ?? []}
					previous={detail.previous}
					next={detail.next}
					{copied}
					onCopyLink={handleCopyLink}
				/>
			{:else}
				<EditorialDossierView
					type={resolvedType}
					entry={detail.item}
					sourceName={detail.source?.name ?? null}
					previous={detail.previous}
					next={detail.next}
					related={detail.related}
					compatibleSpells={detail.compatible_spells ?? []}
					linkedEntry={detail.linked_entry ?? null}
					{copied}
					onCopyLink={handleCopyLink}
				/>
			{/if}
		{/if}
	</main>

	<footer class="shrink-0 border-t border-border print:hidden">
		<div
			class="mx-auto flex w-full max-w-7xl flex-col items-center justify-between gap-2 px-4 py-4 text-center sm:flex-row sm:px-6 sm:text-left"
		>
			<span class="text-xs text-muted-foreground">
				Last Arc Compendium{detail?.source?.name ? ` · ${detail.source.name}` : ''}
			</span>
			<span class="font-mono text-xs text-muted-foreground tabular-nums">
				Free Rules Lookup · No Account Required
			</span>
		</div>
	</footer>
</div>
