<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { AlertCircleIcon, ArrowLeft01Icon, BookOpen01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import {
		fetchCompendiumItemDetail,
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
	}

	let { rawType, rawIdentifier }: Props = $props();

	let resolvedType = $derived<ElementType | null>(isElementType(rawType) ? rawType : null);
	let sourceIdParam = $derived(page.url.searchParams.get('source_id'));

	let detail = $state.raw<CompendiumItemDetailResponse | null>(null);
	let loading = $state(true);
	let errorMessage = $state<string | null>(null);
	let notFound = $state(false);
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

	$effect(() => {
		const targetType = resolvedType;
		const targetIdentifier = rawIdentifier?.trim() ?? '';
		const targetSourceId = sourceIdParam;

		if (!targetType || !targetIdentifier) {
			detail = null;
			loading = false;
			notFound = true;
			errorMessage = null;
			return;
		}

		const controller = new AbortController();
		loading = true;
		errorMessage = null;
		notFound = false;

		void fetchCompendiumItemDetail(targetType, targetIdentifier, {
			source_id: targetSourceId,
			signal: controller.signal
		})
			.then((res) => {
				if (controller.signal.aborted) return;
				detail = res;
				notFound = false;
			})
			.catch((err) => {
				if (err instanceof DOMException && err.name === 'AbortError') return;
				if (controller.signal.aborted) return;
				const status = (err as { status?: number })?.status;
				if (status === 404) {
					notFound = true;
					detail = null;
				} else {
					errorMessage = err instanceof Error ? err.message : 'Unable to load compendium entry.';
					detail = null;
				}
			})
			.finally(() => {
				if (!controller.signal.aborted) {
					loading = false;
				}
			});

		return () => {
			controller.abort();
		};
	});
</script>

<svelte:head>
	<title>{pageTitle}</title>
</svelte:head>

<div class="flex flex-1 flex-col justify-between">
	<main class="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-5 sm:px-6 sm:py-8">
		{#if loading}
			<Card.Root class="flex min-h-72 flex-col items-center justify-center gap-3 py-16">
				<Spinner class="size-8 text-primary" />
				<p class="text-sm text-muted-foreground">Loading compendium entry...</p>
			</Card.Root>
		{:else if notFound}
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
					{copied}
					onCopyLink={handleCopyLink}
				/>
			{/if}
		{/if}
	</main>

	<footer class="border-t border-border print:hidden">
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
