<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { CATEGORY_MAP, PAGE_SIZE } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import { afterNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		BookOpen01Icon,
		CloudOffIcon,
		HardDriveIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount, untrack } from 'svelte';
	import CompendiumCardGrid from './CompendiumCardGrid.svelte';
	import CompendiumDetail from './CompendiumDetail.svelte';
	import CompendiumTable from './CompendiumTable.svelte';
	import CompendiumToolbar from './CompendiumToolbar.svelte';
	import {
		fetchCompendium,
		fetchCompendiumBooks,
		getEntryKey,
		type CompendiumBook,
		type CompendiumEntry,
		type ElementType
	} from './types.js';
	import {
		buildCompendiumSearchParams,
		collapseAllSourcesSelection,
		DEFAULT_SAVED_SOURCES_PREFERENCE,
		getQueryFetchSignature,
		loadSavedSourcesPreference,
		parseCompendiumUrlParams,
		resolveEffectiveSourceIds,
		saveSourcesPreference,
		type CompendiumQueryState,
		type SavedSourcesPreference
	} from './url-state.js';

	interface CompendiumInitialData {
		savedSourcesPreference: SavedSourcesPreference;
		parsedState: CompendiumQueryState;
		fetchSignature: string;
		books: CompendiumBook[];
		entries: CompendiumEntry[];
		errorMessage: string | null;
	}

	interface Props {
		initialData?: CompendiumInitialData;
	}

	let { initialData }: Props = $props();

	const bootData = untrack(() => initialData);

	let activeType = $state<ElementType>(bootData?.parsedState.type ?? 'monsters');
	let searchQuery = $state(bootData?.parsedState.query ?? '');
	let selectedSourceIds = $state<string[] | null>(bootData?.parsedState.sourceIds ?? null);
	let savedSourcesPreference = $state<SavedSourcesPreference>(
		bootData?.savedSourcesPreference ?? {
			...DEFAULT_SAVED_SOURCES_PREFERENCE
		}
	);
	let books = $state.raw<CompendiumBook[]>(bootData?.books ?? []);
	let filters = $state<Record<string, string>>(bootData ? { ...bootData.parsedState.filters } : {});
	let sortBy = $state(bootData?.parsedState.sortBy ?? 'name');
	let sortOrder = $state<'asc' | 'desc'>(bootData?.parsedState.sortOrder ?? 'asc');
	let offset = $state(bootData?.parsedState.offset ?? 0);
	let viewMode = $state<'table' | 'cards'>(
		typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches
			? 'cards'
			: 'table'
	);
	let userSelectedViewMode = false;
	let filtersOpen = $state(bootData ? Object.keys(bootData.parsedState.filters).length > 0 : false);

	// Use $state.raw for API payloads since they are replaced wholesale
	let entries = $state.raw<CompendiumEntry[]>(bootData?.entries ?? []);
	let loading = $state(!bootData);
	let initialized = $state(Boolean(bootData));
	let errorMessage = $state<string | null>(bootData?.errorMessage ?? null);

	let selectedKey = $state<string | null>(null);
	let mobileSheetOpen = $state(false);

	let activeCategory = $derived(CATEGORY_MAP[activeType]);

	let activeFilterList = $derived.by(() => {
		const list: { key: string; label: string; value: string; displayValue: string }[] = [];
		for (const def of activeCategory.filters) {
			const val = filters[def.key]?.trim();
			if (val) {
				const optLabel = def.options?.find((o) => o.value === val)?.label ?? val;
				list.push({ key: def.key, label: def.label, value: val, displayValue: optLabel });
			}
		}
		return list;
	});

	let selectedEntry = $derived.by(() => {
		if (!selectedKey) return null;
		return entries.find((item) => getEntryKey(activeType, item) === selectedKey) ?? null;
	});

	let selectedSourceName = $derived.by(() => {
		if (!selectedEntry?.source_id) return null;
		return books.find((b) => b.uuid === selectedEntry.source_id)?.name ?? null;
	});

	let noSourcesEnabled = $derived(selectedSourceIds !== null && selectedSourceIds.length === 0);
	let currentPage = $derived(Math.floor(offset / PAGE_SIZE) + 1);
	let isOfflineErrorState = $derived(
		Boolean(errorMessage && (isOfflineError(errorMessage) || serverStatus.offline))
	);

	let abortController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let isMounted = true;
	let queryRevision = 0;
	let lastFetchedSignature: string | null =
		bootData && !bootData.errorMessage ? bootData.fetchSignature : null;
	let inFlightSignature: string | null = null;

	function currentQueryState(): CompendiumQueryState {
		return {
			type: activeType,
			query: searchQuery,
			sourceIds: selectedSourceIds,
			filters: { ...filters },
			sortBy,
			sortOrder,
			offset,
			itemName: selectedEntry?.name ?? null,
			itemId: selectedEntry?.id != null ? String(selectedEntry.id) : null
		};
	}

	function cancelPendingDebounce() {
		if (debounceTimer) {
			clearTimeout(debounceTimer);
			debounceTimer = null;
		}
	}

	function cancelPendingFetch() {
		queryRevision += 1;
		abortController?.abort();
		abortController = null;
		inFlightSignature = null;
	}

	function buildTargetRoute(state: CompendiumQueryState): '/compendium' | `/compendium?${string}` {
		const params = buildCompendiumSearchParams(state, savedSourcesPreference);
		const qs = params.toString();
		return qs ? `/compendium?${qs}` : '/compendium';
	}

	function navigateToState(nextState: CompendiumQueryState, options: { replace?: boolean } = {}) {
		if (!isMounted || typeof window === 'undefined') return;
		if (window.location.pathname !== resolve('/compendium')) return;
		cancelPendingDebounce();
		const route = buildTargetRoute(nextState);
		const target = resolve(route);
		const currentLocation = `${window.location.pathname}${window.location.search}`;
		if (target === currentLocation) return;

		void goto(resolve(route), { replace: options.replace ?? false, reset: false }).catch((err) => {
			if (!isMounted) return;
			if (err instanceof DOMException && err.name === 'AbortError') return;
			errorMessage = err instanceof Error ? err.message : 'Unable to synchronize URL navigation.';
		});
	}

	function findPreferredEntry(
		list: CompendiumEntry[],
		itemName: string | null,
		itemId: string | null
	): CompendiumEntry | undefined {
		if (itemId) {
			const byId = list.find((r) => r.id != null && String(r.id) === itemId);
			if (byId) return byId;
		}
		if (itemName) {
			return list.find((r) => r.name.toLowerCase() === itemName.toLowerCase());
		}
		return undefined;
	}

	function applySelectionFromEntries(
		list: CompendiumEntry[],
		type: ElementType,
		itemName: string | null,
		itemId: string | null
	) {
		if (!itemName && !itemId) {
			selectedKey = null;
			mobileSheetOpen = false;
			return;
		}
		const match = findPreferredEntry(list, itemName, itemId);
		selectedKey = match ? getEntryKey(type, match) : null;
		if (typeof window !== 'undefined' && window.innerWidth < 1024) {
			mobileSheetOpen = Boolean(match);
		}
	}

	async function loadEntries(state: CompendiumQueryState, options: { bypassCache?: boolean } = {}) {
		cancelPendingFetch();

		// Explicitly 0 sources enabled: skip API call and display empty source state
		if (state.sourceIds !== null && state.sourceIds.length === 0) {
			entries = [];
			selectedKey = null;
			mobileSheetOpen = false;
			errorMessage = null;
			loading = false;
			initialized = true;
			lastFetchedSignature = getQueryFetchSignature(state);
			return;
		}

		const controller = new AbortController();
		abortController = controller;
		const startRevision = queryRevision;
		const signature = getQueryFetchSignature(state);
		inFlightSignature = signature;

		loading = true;

		try {
			const effectiveSourceIds =
				state.sourceIds === null ? undefined : resolveEffectiveSourceIds(state.sourceIds, books);

			const response = await fetchCompendium(
				{
					type: state.type,
					query: state.query,
					source_id: effectiveSourceIds,
					filters: state.filters,
					sort_by: state.sortBy,
					sort_order: state.sortOrder,
					limit: PAGE_SIZE,
					offset: state.offset
				},
				{ signal: controller.signal, bypassCache: options.bypassCache }
			);

			if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;

			errorMessage = null;
			entries = response.results;
			lastFetchedSignature = signature;

			if (state.itemName || state.itemId) {
				let match = findPreferredEntry(response.results, state.itemName, state.itemId);
				if (!match && state.itemName && !state.query.trim()) {
					const fallbackResponse = await fetchCompendium(
						{
							type: state.type,
							query: state.itemName,
							source_id: effectiveSourceIds,
							filters: state.filters,
							sort_by: state.sortBy,
							sort_order: state.sortOrder,
							limit: PAGE_SIZE,
							offset: 0
						},
						controller.signal
					);
					if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;
					match = findPreferredEntry(fallbackResponse.results, state.itemName, state.itemId);
					if (match) {
						searchQuery = state.itemName;
						entries = fallbackResponse.results;
						const nextState: CompendiumQueryState = {
							...state,
							query: state.itemName,
							offset: 0,
							itemName: match.name,
							itemId: match.id != null ? String(match.id) : state.itemId
						};
						lastFetchedSignature = getQueryFetchSignature(nextState);
						navigateToState(nextState, { replace: true });
					}
				}
				selectedKey = match ? getEntryKey(state.type, match) : null;
				if (typeof window !== 'undefined' && window.innerWidth < 1024) {
					mobileSheetOpen = Boolean(match);
				}
			} else {
				selectedKey = null;
				mobileSheetOpen = false;
			}
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (startRevision !== queryRevision || !isMounted) return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load compendium entries.';
		} finally {
			if (abortController === controller) {
				inFlightSignature = null;
				loading = false;
				initialized = true;
			}
		}
	}

	function scheduleDebouncedNavigate() {
		cancelPendingDebounce();
		debounceTimer = setTimeout(() => {
			debounceTimer = null;
			navigateToState(
				{
					...currentQueryState(),
					offset: 0,
					itemName: null,
					itemId: null
				},
				{ replace: false }
			);
		}, 250);
	}

	function selectCategory(nextType: ElementType) {
		const validSort = CATEGORY_MAP[nextType].sortFields.some((s) => s.value === sortBy)
			? sortBy
			: 'name';

		filtersOpen = false;
		navigateToState(
			{
				type: nextType,
				query: '',
				sourceIds: selectedSourceIds,
				filters: {},
				sortBy: validSort,
				sortOrder: 'asc',
				offset: 0,
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function handleSourcesChange(nextSourceIds: string[] | null) {
		const normalized =
			nextSourceIds === null ? null : collapseAllSourcesSelection(nextSourceIds, books);
		selectedSourceIds = normalized;

		if (savedSourcesPreference.remember) {
			const updatedPref: SavedSourcesPreference = {
				remember: true,
				sourceIds: normalized
			};
			savedSourcesPreference = updatedPref;
			saveSourcesPreference(updatedPref);
		}

		navigateToState(
			{
				...currentQueryState(),
				sourceIds: normalized,
				offset: 0,
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function handleToggleRememberSources(remember: boolean) {
		const updatedPref: SavedSourcesPreference = remember
			? { remember: true, sourceIds: selectedSourceIds }
			: { remember: false, sourceIds: null };
		savedSourcesPreference = updatedPref;
		saveSourcesPreference(updatedPref);

		// Keep URL canonical if `sources=all` marker is no longer needed or now needed
		navigateToState(currentQueryState(), { replace: true });
	}

	function handleSaveSourcesAsDefault() {
		const updatedPref: SavedSourcesPreference = {
			remember: true,
			sourceIds: selectedSourceIds
		};
		savedSourcesPreference = updatedPref;
		saveSourcesPreference(updatedPref);
		navigateToState(currentQueryState(), { replace: true });
	}

	function handleRestoreSavedSources() {
		const restored = savedSourcesPreference.sourceIds;
		navigateToState(
			{
				...currentQueryState(),
				sourceIds: restored,
				offset: 0,
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function handleSelectEntry(entry: CompendiumEntry) {
		selectedKey = getEntryKey(activeType, entry);
		if (typeof window !== 'undefined' && window.innerWidth < 1024) {
			mobileSheetOpen = true;
		}
		navigateToState(
			{
				...currentQueryState(),
				itemName: entry.name,
				itemId: entry.id != null ? String(entry.id) : null
			},
			{ replace: false }
		);
	}

	function clearSelection() {
		selectedKey = null;
		mobileSheetOpen = false;
		navigateToState(
			{
				...currentQueryState(),
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function updateFilter(key: string, value: string, immediate = false) {
		filters = { ...filters, [key]: value };
		if (immediate) {
			navigateToState(
				{
					...currentQueryState(),
					filters: { ...filters },
					offset: 0,
					itemName: null,
					itemId: null
				},
				{ replace: false }
			);
		} else {
			scheduleDebouncedNavigate();
		}
	}

	function clearSearch() {
		searchQuery = '';
		navigateToState(
			{
				...currentQueryState(),
				query: '',
				offset: 0,
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function clearAllFilters() {
		searchQuery = '';
		filters = {};
		selectedSourceIds = null;
		if (savedSourcesPreference.remember) {
			const updatedPref: SavedSourcesPreference = { remember: true, sourceIds: null };
			savedSourcesPreference = updatedPref;
			saveSourcesPreference(updatedPref);
		}
		navigateToState(
			{
				...currentQueryState(),
				query: '',
				sourceIds: null,
				filters: {},
				offset: 0,
				itemName: null,
				itemId: null
			},
			{ replace: false }
		);
	}

	function toggleSortColumn(field: string) {
		const supported = activeCategory.sortFields.some((s) => s.value === field);
		if (!supported) return;
		const nextOrder: 'asc' | 'desc' =
			sortBy === field ? (sortOrder === 'asc' ? 'desc' : 'asc') : 'asc';
		navigateToState(
			{
				...currentQueryState(),
				sortBy: field,
				sortOrder: nextOrder,
				offset: 0
			},
			{ replace: false }
		);
	}

	function syncFromCurrentUrl() {
		if (!isMounted || typeof window === 'undefined') return;
		if (window.location.pathname !== resolve('/compendium')) return;
		cancelPendingDebounce();

		savedSourcesPreference = loadSavedSourcesPreference();
		const params = new URLSearchParams(window.location.search);
		const parsed = parseCompendiumUrlParams(params, savedSourcesPreference);
		const nextState = parsed.state;

		const typeChanged = activeType !== nextState.type;
		if (typeChanged) {
			entries = [];
			selectedKey = null;
			mobileSheetOpen = false;
			lastFetchedSignature = null;
		}

		activeType = nextState.type;
		searchQuery = nextState.query;
		selectedSourceIds = nextState.sourceIds;
		filters = { ...nextState.filters };
		sortBy = nextState.sortBy;
		sortOrder = nextState.sortOrder;
		offset = nextState.offset;

		if (Object.keys(nextState.filters).length > 0) {
			filtersOpen = true;
		} else if (typeChanged) {
			filtersOpen = false;
		}

		// Canonicalize bare / partial URLs with replace: true so Back doesn't trap the user
		const canonicalRoute = buildTargetRoute(nextState);
		const canonicalTarget = resolve(canonicalRoute);
		const currentLocation = `${window.location.pathname}${window.location.search}`;
		if (canonicalTarget !== currentLocation) {
			void goto(resolve(canonicalRoute), { replace: true, reset: false }).catch(() => {
				// Non-fatal: continue loading with parsed state
			});
		}

		const nextSignature = getQueryFetchSignature(nextState);
		const preloaded = initialData;
		if (preloaded && preloaded.books.length > 0 && books.length === 0) {
			books = preloaded.books;
		}
		if (preloaded && preloaded.fetchSignature === nextSignature) {
			cancelPendingFetch();
			if (preloaded.errorMessage) {
				errorMessage = preloaded.errorMessage;
				loading = false;
				initialized = true;
				return;
			}
			errorMessage = null;
			entries = preloaded.entries;
			lastFetchedSignature = nextSignature;
			loading = false;
			initialized = true;
			if (nextState.itemName || nextState.itemId) {
				const match = findPreferredEntry(preloaded.entries, nextState.itemName, nextState.itemId);
				if (!match && nextState.itemName && !nextState.query.trim()) {
					void loadEntries(nextState);
					return;
				}
				applySelectionFromEntries(
					preloaded.entries,
					nextState.type,
					nextState.itemName,
					nextState.itemId
				);
			} else {
				selectedKey = null;
				mobileSheetOpen = false;
			}
			return;
		}

		if (inFlightSignature === nextSignature) {
			return;
		}
		if (initialized && lastFetchedSignature === nextSignature) {
			applySelectionFromEntries(entries, nextState.type, nextState.itemName, nextState.itemId);
			return;
		}

		void loadEntries(nextState);
	}

	function pruneStaleSavedSources(loadedBooks: CompendiumBook[]) {
		if (savedSourcesPreference.remember && savedSourcesPreference.sourceIds !== null) {
			const validSaved = collapseAllSourcesSelection(
				resolveEffectiveSourceIds(savedSourcesPreference.sourceIds, loadedBooks),
				loadedBooks
			);
			if (validSaved === null || validSaved.length !== savedSourcesPreference.sourceIds.length) {
				const cleanedPref: SavedSourcesPreference = {
					remember: true,
					sourceIds: validSaved
				};
				savedSourcesPreference = cleanedPref;
				saveSourcesPreference(cleanedPref);
			}
		}

		if (selectedSourceIds !== null && selectedSourceIds.length > 0) {
			const validCurrent = collapseAllSourcesSelection(
				resolveEffectiveSourceIds(selectedSourceIds, loadedBooks),
				loadedBooks
			);
			if (validCurrent === null || validCurrent.length !== selectedSourceIds.length) {
				selectedSourceIds = validCurrent;
				navigateToState({ ...currentQueryState(), sourceIds: validCurrent }, { replace: true });
			}
		}
	}

	afterNavigate(() => {
		syncFromCurrentUrl();
	});

	onMount(() => {
		isMounted = true;
		savedSourcesPreference = loadSavedSourcesPreference();

		const booksController = new AbortController();
		if (books.length > 0) {
			pruneStaleSavedSources(books);
		} else {
			void fetchCompendiumBooks(booksController.signal)
				.then((loadedBooks) => {
					if (!isMounted) return;
					books = loadedBooks;
					pruneStaleSavedSources(loadedBooks);
				})
				.catch(() => {
					// Non-fatal: compendium browsing still works without source book list
				});
		}

		const mediaQuery = window.matchMedia('(max-width: 767px)');
		if (!userSelectedViewMode) {
			viewMode = mediaQuery.matches ? 'cards' : 'table';
		}
		const handleMediaChange = (e: MediaQueryListEvent) => {
			if (!userSelectedViewMode) {
				viewMode = e.matches ? 'cards' : 'table';
			}
		};
		mediaQuery.addEventListener('change', handleMediaChange);

		return () => {
			isMounted = false;
			booksController.abort();
			cancelPendingDebounce();
			cancelPendingFetch();
			mediaQuery.removeEventListener('change', handleMediaChange);
		};
	});
</script>

<svelte:head>
	<title>{activeCategory.label} — Last Arc Toolkit Compendium</title>
</svelte:head>

<main
	class="mx-auto flex w-full max-w-7xl min-w-0 flex-col gap-4 px-3 py-4 sm:gap-5 sm:px-6 sm:py-6"
>
	<CompendiumToolbar
		{activeType}
		{activeCategory}
		entryCount={entries.length}
		{searchQuery}
		{books}
		{selectedSourceIds}
		{savedSourcesPreference}
		{filters}
		bind:filtersOpen
		{activeFilterList}
		{sortBy}
		{sortOrder}
		bind:viewMode
		onViewModeChange={(mode) => {
			userSelectedViewMode = true;
			viewMode = mode;
		}}
		onSelectCategory={(type) => selectCategory(type)}
		onSearchInput={(value) => {
			searchQuery = value;
			scheduleDebouncedNavigate();
		}}
		onSearchSubmit={() => {
			navigateToState(
				{
					...currentQueryState(),
					offset: 0,
					itemName: null,
					itemId: null
				},
				{ replace: false }
			);
		}}
		onSourcesChange={handleSourcesChange}
		onToggleRememberSources={handleToggleRememberSources}
		onSaveSourcesAsDefault={handleSaveSourcesAsDefault}
		onRestoreSavedSources={handleRestoreSavedSources}
		onSortByChange={(val) => {
			navigateToState(
				{
					...currentQueryState(),
					sortBy: val,
					offset: 0
				},
				{ replace: false }
			);
		}}
		onToggleSortOrder={() => {
			navigateToState(
				{
					...currentQueryState(),
					sortOrder: sortOrder === 'asc' ? 'desc' : 'asc',
					offset: 0
				},
				{ replace: false }
			);
		}}
		onUpdateFilter={updateFilter}
		onClearSearch={clearSearch}
		onClearAllFilters={clearAllFilters}
	/>

	<!-- Error State -->
	{#if errorMessage}
		<Alert.Root variant={isOfflineErrorState ? 'default' : 'destructive'}>
			<HugeiconsIcon icon={isOfflineErrorState ? CloudOffIcon : AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>
				{isOfflineErrorState ? 'Compendium server offline' : 'Failed to query compendium'}
			</Alert.Title>
			<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
				<span>{errorMessage}</span>
				<div class="flex flex-wrap items-center gap-2">
					{#if isOfflineErrorState}
						<Button variant="outline" size="xs" href={resolve('/characters')}>
							<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Local Characters</span>
						</Button>
					{/if}
					<Button
						variant="outline"
						size="xs"
						disabled={loading}
						onclick={() => void loadEntries(currentQueryState(), { bypassCache: true })}
					>
						Retry
					</Button>
				</div>
			</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Main Split Content Area: Browser List + Sticky Stat-Block Reader -->
	<div
		class={cn(
			'grid w-full min-w-0 grid-cols-1 items-start gap-5 lg:gap-6',
			selectedEntry && 'lg:grid-cols-[minmax(0,1fr)_28rem] xl:grid-cols-[minmax(0,1fr)_34rem]'
		)}
	>
		<!-- Left/Primary Column: Results Browser -->
		<section
			aria-label={`${activeCategory.label} Results`}
			class="flex w-full min-w-0 flex-col gap-4"
		>
			{#if initialized && !loading && noSourcesEnabled}
				<Card.Root class="py-12">
					<Empty.Root>
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No source books enabled</Empty.Title>
							<Empty.Description>
								All source books are currently toggled off. Enable one or more sources in the
								Sources menu to browse {activeCategory.label.toLowerCase()}.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<Button variant="outline" onclick={() => handleSourcesChange(null)}>
								<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} data-icon="inline-start" />
								Enable All Sources
							</Button>
						</Empty.Content>
					</Empty.Root>
				</Card.Root>
			{:else if initialized && !loading && !errorMessage && entries.length === 0}
				<Card.Root class="py-12">
					<Empty.Root>
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No {activeCategory.label.toLowerCase()} found</Empty.Title>
							<Empty.Description>
								No entries matched your current search or filter criteria. Try broadening your query
								or resetting active filters.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<Button variant="outline" onclick={clearAllFilters}>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								Reset Filters
							</Button>
						</Empty.Content>
					</Empty.Root>
				</Card.Root>
			{:else if viewMode === 'table'}
				<CompendiumTable
					{activeType}
					{entries}
					{selectedKey}
					{sortBy}
					{sortOrder}
					{loading}
					offline={isOfflineErrorState}
					onToggleSortColumn={toggleSortColumn}
					onSelectEntry={handleSelectEntry}
					onRetry={() => void loadEntries(currentQueryState(), { bypassCache: true })}
				/>
			{:else}
				<CompendiumCardGrid
					{activeType}
					{entries}
					{selectedKey}
					{loading}
					onSelectEntry={handleSelectEntry}
				/>
			{/if}

			<!-- Pagination Bar -->
			{#if entries.length > 0 || offset > 0}
				<div class="flex flex-wrap items-center justify-between gap-3 pt-1">
					<span class="text-xs text-muted-foreground">
						Page {currentPage} · Showing {entries.length > 0 ? offset + 1 : 0}–{offset +
							entries.length}
					</span>
					<div class="flex items-center gap-2">
						<Button
							variant="outline"
							size="sm"
							disabled={offset === 0 || loading}
							onclick={() => {
								navigateToState(
									{
										...currentQueryState(),
										offset: Math.max(0, offset - PAGE_SIZE),
										itemName: null,
										itemId: null
									},
									{ replace: false }
								);
							}}
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
							Previous
						</Button>
						<Button
							variant="outline"
							size="sm"
							disabled={entries.length < PAGE_SIZE || loading}
							onclick={() => {
								navigateToState(
									{
										...currentQueryState(),
										offset: offset + PAGE_SIZE,
										itemName: null,
										itemId: null
									},
									{ replace: false }
								);
							}}
						>
							Next
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
						</Button>
					</div>
				</div>
			{/if}
		</section>

		<!-- Right Column (Desktop Split-Pane Stat-Block Reader) -->
		{#if selectedEntry}
			<aside aria-label="Selected Entry Details" class="sticky top-20 hidden min-w-0 lg:block">
				<Card.Root class="overflow-hidden p-6">
					<CompendiumDetail
						type={activeType}
						entry={selectedEntry}
						sourceName={selectedSourceName}
						showOpenPageLink
						onClose={clearSelection}
					/>
				</Card.Root>
			</aside>
		{/if}
	</div>
</main>

<!-- Mobile / Tablet Slide-Over Detail Sheet -->
<Sheet.Root
	open={mobileSheetOpen}
	onOpenChange={(open) => {
		mobileSheetOpen = open;
		if (!open && selectedKey) {
			clearSelection();
		}
	}}
>
	<Sheet.Content side="right" class="w-full max-w-full overflow-hidden p-4 sm:max-w-xl sm:p-6">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{selectedEntry?.name ?? 'Compendium Entry'}</Sheet.Title>
			<Sheet.Description>
				Detailed rules and statistics for {selectedEntry?.name ?? 'the selected item'}.
			</Sheet.Description>
		</Sheet.Header>
		{#if selectedEntry}
			<CompendiumDetail
				type={activeType}
				entry={selectedEntry}
				sourceName={selectedSourceName}
				showOpenPageLink
				padForSheetClose
				class="h-[calc(100dvh-2.5rem)] max-h-none sm:h-[calc(100dvh-3rem)]"
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
