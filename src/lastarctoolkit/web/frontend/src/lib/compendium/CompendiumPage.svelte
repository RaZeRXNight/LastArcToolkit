<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { CATEGORY_MAP, PAGE_SIZE } from '#lib/constants.js';
	import { afterNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		BookOpen01Icon,
		CloudOffIcon,
		HardDriveIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount, untrack } from 'svelte';
	import CompendiumCardGrid from './CompendiumCardGrid.svelte';
	import CompendiumCategoryRail from './CompendiumCategoryRail.svelte';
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
		areSourceSelectionsEqual,
		buildCompendiumSearchParams,
		collapseAllSourcesSelection,
		CompendiumNavigationGuard,
		DEFAULT_SAVED_SOURCES_PREFERENCE,
		getQueryFetchSignature,
		loadSavedSourcesPreference,
		parseCompendiumUrlParams,
		pruneSavedSourcesPreference,
		pruneStaleSourceIds,
		resolveEffectiveSourceIds,
		resolveFetchSourceSelection,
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
	const SCROLL_LOAD_THRESHOLD = 0.9;
	const SCROLL_LOAD_DEBOUNCE_MS = 180;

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
	let nextOffset = $state((bootData?.parsedState.offset ?? 0) + (bootData?.entries.length ?? 0));
	let hasMore = $state(
		Boolean(bootData && !bootData.errorMessage && bootData.entries.length >= PAGE_SIZE)
	);
	let loading = $state(!bootData);
	let loadingMore = $state(false);
	let initialized = $state(Boolean(bootData));
	let errorMessage = $state<string | null>(bootData?.errorMessage ?? null);
	let scrollResetKey = $state(0);

	let tableViewport = $state<HTMLElement | null>(null);
	let cardViewport = $state<HTMLElement | null>(null);
	let activeViewport = $derived(viewMode === 'table' ? tableViewport : cardViewport);

	let selectedKey = $state<string | null>(null);
	let detailSheetOpen = $state(false);
	let mobileRailOpen = $state(false);

	let activeCategory = $derived(CATEGORY_MAP[activeType]);

	let activeSourceIds = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));
	let isSourceFiltered = $derived(
		selectedSourceIds !== null && (books.length === 0 || activeSourceIds.length < books.length)
	);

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

	let mobileFacetCount = $derived(activeFilterList.length + (isSourceFiltered ? 1 : 0));

	let selectedEntry = $derived.by(() => {
		if (!selectedKey) return null;
		return entries.find((item) => getEntryKey(activeType, item) === selectedKey) ?? null;
	});

	let selectedSourceName = $derived.by(() => {
		if (!selectedEntry?.source_id) return null;
		return books.find((b) => b.uuid === selectedEntry.source_id)?.name ?? null;
	});

	let noSourcesEnabled = $derived(selectedSourceIds !== null && selectedSourceIds.length === 0);
	let isOfflineErrorState = $derived(
		Boolean(errorMessage && (isOfflineError(errorMessage) || serverStatus.offline))
	);

	let abortController: AbortController | null = null;
	let loadMoreController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let loadMoreTimer: ReturnType<typeof setTimeout> | null = null;
	let isMounted = true;
	let queryRevision = 0;
	let lastFetchedSignature: string | null =
		bootData && !bootData.errorMessage ? bootData.fetchSignature : null;
	let inFlightSignature: string | null = null;
	const navigationGuard = new CompendiumNavigationGuard();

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

	function clearLoadMoreTimer() {
		if (loadMoreTimer) {
			clearTimeout(loadMoreTimer);
			loadMoreTimer = null;
		}
	}

	function cancelPendingLoadMore() {
		clearLoadMoreTimer();
		loadMoreController?.abort();
		loadMoreController = null;
		loadingMore = false;
	}

	function cancelPendingFetch() {
		queryRevision += 1;
		abortController?.abort();
		abortController = null;
		inFlightSignature = null;
		cancelPendingLoadMore();
	}

	function hasReachedLoadThreshold(el: HTMLElement): boolean {
		const maxScroll = el.scrollHeight - el.clientHeight;
		if (maxScroll <= 0) return true;
		return el.scrollTop / maxScroll >= SCROLL_LOAD_THRESHOLD;
	}

	function buildTargetRoute(state: CompendiumQueryState): '/compendium' | `/compendium?${string}` {
		const params = buildCompendiumSearchParams(state, savedSourcesPreference);
		const qs = params.toString();
		return qs ? `/compendium?${qs}` : '/compendium';
	}

	function navigateToState(
		nextState: CompendiumQueryState,
		options: { replace?: boolean; inputRevision?: number } = {}
	) {
		if (!isMounted || typeof window === 'undefined') return;
		if (window.location.pathname !== resolve('/compendium')) return;
		cancelPendingDebounce();
		const route = buildTargetRoute(nextState);
		const target = resolve(route);
		const currentLocation = `${window.location.pathname}${window.location.search}`;
		if (target === currentLocation) {
			const nextSignature = getQueryFetchSignature(nextState);
			if (lastFetchedSignature !== nextSignature && inFlightSignature !== nextSignature) {
				void loadEntries(nextState);
			}
			return;
		}

		const navToken = navigationGuard.beginSelfNavigation(target, options.inputRevision);
		void goto(resolve(route), { replace: options.replace ?? false, reset: false }).catch((err) => {
			navigationGuard.cancelSelfNavigation(navToken);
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
			detailSheetOpen = false;
			return;
		}
		const match = findPreferredEntry(list, itemName, itemId);
		selectedKey = match ? getEntryKey(type, match) : null;
		detailSheetOpen = Boolean(match);
	}

	async function loadEntries(state: CompendiumQueryState, options: { bypassCache?: boolean } = {}) {
		cancelPendingFetch();

		const resolvedSources = resolveFetchSourceSelection(state.sourceIds, books);
		const sourcesChanged = !areSourceSelectionsEqual(resolvedSources.sourceIds, state.sourceIds);
		const effectiveState: CompendiumQueryState = sourcesChanged
			? { ...state, sourceIds: resolvedSources.sourceIds }
			: state;

		if (sourcesChanged && areSourceSelectionsEqual(selectedSourceIds, state.sourceIds)) {
			selectedSourceIds = resolvedSources.sourceIds;
		}

		// Explicitly 0 sources enabled: skip API call and display empty source state
		if (resolvedSources.skipFetch) {
			entries = [];
			nextOffset = effectiveState.offset;
			hasMore = false;
			selectedKey = null;
			detailSheetOpen = false;
			errorMessage = null;
			loading = false;
			initialized = true;
			scrollResetKey += 1;
			lastFetchedSignature = getQueryFetchSignature(effectiveState);
			return;
		}

		const controller = new AbortController();
		abortController = controller;
		const startRevision = queryRevision;
		const signature = getQueryFetchSignature(effectiveState);
		inFlightSignature = signature;

		loading = true;
		scrollResetKey += 1;

		try {
			const response = await fetchCompendium(
				{
					type: effectiveState.type,
					query: effectiveState.query,
					source_id: resolvedSources.querySourceIds,
					filters: effectiveState.filters,
					sort_by: effectiveState.sortBy,
					sort_order: effectiveState.sortOrder,
					limit: PAGE_SIZE,
					offset: effectiveState.offset
				},
				{ signal: controller.signal, bypassCache: options.bypassCache }
			);

			if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;

			errorMessage = null;
			entries = response.results;
			nextOffset = effectiveState.offset + response.results.length;
			hasMore = response.results.length >= PAGE_SIZE;
			lastFetchedSignature = signature;

			if (effectiveState.itemName || effectiveState.itemId) {
				let match = findPreferredEntry(
					response.results,
					effectiveState.itemName,
					effectiveState.itemId
				);
				if (!match && effectiveState.itemName && !effectiveState.query.trim()) {
					const fallbackResponse = await fetchCompendium(
						{
							type: effectiveState.type,
							query: effectiveState.itemName,
							source_id: resolvedSources.querySourceIds,
							filters: effectiveState.filters,
							sort_by: effectiveState.sortBy,
							sort_order: effectiveState.sortOrder,
							limit: PAGE_SIZE,
							offset: 0
						},
						controller.signal
					);
					if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;
					match = findPreferredEntry(
						fallbackResponse.results,
						effectiveState.itemName,
						effectiveState.itemId
					);
					if (match) {
						searchQuery = effectiveState.itemName;
						entries = fallbackResponse.results;
						nextOffset = fallbackResponse.results.length;
						hasMore = fallbackResponse.results.length >= PAGE_SIZE;
						const nextState: CompendiumQueryState = {
							...effectiveState,
							query: effectiveState.itemName,
							offset: 0,
							itemName: match.name,
							itemId: match.id != null ? String(match.id) : effectiveState.itemId
						};
						lastFetchedSignature = getQueryFetchSignature(nextState);
						navigateToState(nextState, { replace: true });
					}
				}
				selectedKey = match ? getEntryKey(effectiveState.type, match) : null;
				detailSheetOpen = Boolean(match);
			} else {
				selectedKey = null;
				detailSheetOpen = false;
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

	async function loadMoreEntries(options: { bypassCache?: boolean } = {}) {
		const resolvedSources = resolveFetchSourceSelection(selectedSourceIds, books);
		if (resolvedSources.skipFetch || !hasMore || loading || loadingMore || !isMounted) return;
		clearLoadMoreTimer();

		const controller = new AbortController();
		loadMoreController = controller;
		const startRevision = queryRevision;
		const requestOffset = nextOffset;
		const requestType = activeType;

		loadingMore = true;

		try {
			const response = await fetchCompendium(
				{
					type: requestType,
					query: searchQuery,
					source_id: resolvedSources.querySourceIds,
					filters,
					sort_by: sortBy,
					sort_order: sortOrder,
					limit: PAGE_SIZE,
					offset: requestOffset
				},
				{ signal: controller.signal, bypassCache: options.bypassCache }
			);

			if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;

			errorMessage = null;
			const existingKeys: Record<string, true> = Object.create(null);
			for (const item of entries) {
				existingKeys[getEntryKey(requestType, item)] = true;
			}
			const fresh = response.results.filter(
				(item) => !existingKeys[getEntryKey(requestType, item)]
			);
			entries = fresh.length > 0 ? [...entries, ...fresh] : entries;
			nextOffset = requestOffset + response.results.length;
			hasMore = response.results.length >= PAGE_SIZE && fresh.length > 0;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (startRevision !== queryRevision || !isMounted) return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load more compendium entries.';
		} finally {
			if (loadMoreController === controller) {
				loadMoreController = null;
				loadingMore = false;
			}
		}
	}

	function scheduleLoadMore() {
		if (!hasMore || loading || loadingMore || loadMoreTimer !== null || noSourcesEnabled) return;
		loadMoreTimer = setTimeout(() => {
			loadMoreTimer = null;
			void loadMoreEntries();
		}, SCROLL_LOAD_DEBOUNCE_MS);
	}

	function loadMoreNow() {
		clearLoadMoreTimer();
		void loadMoreEntries();
	}

	function scheduleDebouncedNavigate() {
		cancelPendingDebounce();
		const scheduledEditRevision = navigationGuard.inputEditRevision;
		debounceTimer = setTimeout(() => {
			debounceTimer = null;
			navigateToState(
				{
					...currentQueryState(),
					offset: 0,
					itemName: null,
					itemId: null
				},
				{ replace: true, inputRevision: scheduledEditRevision }
			);
		}, 250);
	}

	function selectCategory(nextType: ElementType) {
		navigationGuard.markInputEdit();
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
		detailSheetOpen = true;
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
		detailSheetOpen = false;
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
		navigationGuard.markInputEdit();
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
		navigationGuard.markInputEdit();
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
		navigationGuard.markInputEdit();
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

	function syncFromCurrentUrl(navType?: string | null) {
		if (!isMounted || typeof window === 'undefined') return;
		if (window.location.pathname !== resolve('/compendium')) return;

		const currentLocation = `${window.location.pathname}${window.location.search}`;
		const isStaleSelfNav = navigationGuard.isStaleSelfNavigation(navType, currentLocation);

		savedSourcesPreference = loadSavedSourcesPreference();
		const preloaded = initialData;
		if (preloaded && preloaded.books.length > 0 && books.length === 0) {
			books = preloaded.books;
		}
		if (books.length > 0) {
			const savedResult = pruneSavedSourcesPreference(savedSourcesPreference, books);
			if (savedResult.changed) {
				savedSourcesPreference = savedResult.preference;
				saveSourcesPreference(savedResult.preference);
			}
		}

		const params = new URLSearchParams(window.location.search);
		const parsed = parseCompendiumUrlParams(params, savedSourcesPreference);
		const nextState: CompendiumQueryState =
			books.length > 0
				? {
						...parsed.state,
						sourceIds: pruneStaleSourceIds(parsed.state.sourceIds, books)
					}
				: parsed.state;
		const nextSignature = getQueryFetchSignature(nextState);

		if (isStaleSelfNav) {
			// An older self-initiated goto completed after newer local keystrokes or filter edits.
			// Keep pending debounce and live input state intact.
			if (
				nextState.type === activeType &&
				preloaded &&
				preloaded.fetchSignature === nextSignature &&
				!preloaded.errorMessage
			) {
				cancelPendingFetch();
				errorMessage = null;
				entries = preloaded.entries;
				nextOffset = nextState.offset + preloaded.entries.length;
				hasMore = preloaded.entries.length >= PAGE_SIZE;
				scrollResetKey += 1;
				lastFetchedSignature = nextSignature;
				loading = false;
				initialized = true;
			}
			return;
		}

		cancelPendingDebounce();

		const typeChanged = activeType !== nextState.type;
		if (typeChanged) {
			entries = [];
			nextOffset = nextState.offset;
			hasMore = false;
			selectedKey = null;
			detailSheetOpen = false;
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
		if (canonicalTarget !== currentLocation) {
			const canonicalToken = navigationGuard.beginSelfNavigation(canonicalTarget);
			void goto(resolve(canonicalRoute), { replace: true, reset: false }).catch(() => {
				navigationGuard.cancelSelfNavigation(canonicalToken);
				// Non-fatal: continue loading with parsed state
			});
		}

		if (inFlightSignature === nextSignature) {
			return;
		}
		if (initialized && lastFetchedSignature === nextSignature) {
			applySelectionFromEntries(entries, nextState.type, nextState.itemName, nextState.itemId);
			return;
		}
		if (preloaded && preloaded.fetchSignature === nextSignature) {
			cancelPendingFetch();
			if (preloaded.errorMessage) {
				errorMessage = preloaded.errorMessage;
				loading = false;
				initialized = true;
				hasMore = false;
				return;
			}
			errorMessage = null;
			entries = preloaded.entries;
			nextOffset = nextState.offset + preloaded.entries.length;
			hasMore = preloaded.entries.length >= PAGE_SIZE;
			scrollResetKey += 1;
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
				detailSheetOpen = false;
			}
			return;
		}

		void loadEntries(nextState);
	}

	function pruneStaleSavedSources(loadedBooks: CompendiumBook[]) {
		if (loadedBooks.length === 0) return;

		const savedResult = pruneSavedSourcesPreference(savedSourcesPreference, loadedBooks);
		if (savedResult.changed) {
			savedSourcesPreference = savedResult.preference;
			saveSourcesPreference(savedResult.preference);
		}

		if (selectedSourceIds !== null && selectedSourceIds.length > 0) {
			const validCurrent = pruneStaleSourceIds(selectedSourceIds, loadedBooks);
			if (!areSourceSelectionsEqual(validCurrent, selectedSourceIds)) {
				selectedSourceIds = validCurrent;
				navigateToState({ ...currentQueryState(), sourceIds: validCurrent }, { replace: true });
			}
		}
	}

	afterNavigate((navigation) => {
		syncFromCurrentUrl(navigation.type);
	});

	$effect(() => {
		const el = activeViewport;
		if (!el) return;
		const handleScroll = () => {
			if (!hasMore || loading || loadingMore) return;
			if (hasReachedLoadThreshold(el)) {
				scheduleLoadMore();
			}
		};
		const handleWindowScroll = () => {
			if (!hasMore || loading || loadingMore) return;
			if (el.scrollHeight > el.clientHeight + 8) return;
			const doc = document.documentElement;
			const maxWinScroll = doc.scrollHeight - window.innerHeight;
			if (maxWinScroll <= 0 || window.scrollY / maxWinScroll >= SCROLL_LOAD_THRESHOLD) {
				scheduleLoadMore();
			}
		};
		el.addEventListener('scroll', handleScroll, { passive: true });
		window.addEventListener('scroll', handleWindowScroll, { passive: true });
		return () => {
			el.removeEventListener('scroll', handleScroll);
			window.removeEventListener('scroll', handleWindowScroll);
		};
	});

	$effect(() => {
		const el = activeViewport;
		const currentCount = entries.length;
		const canLoadMore = hasMore;
		const busy = loading || loadingMore;
		if (!el || !canLoadMore || busy || currentCount === 0) return;
		const rafId = requestAnimationFrame(() => {
			if (el.clientHeight > 0 && el.scrollHeight <= el.clientHeight + 8) {
				const doc = document.documentElement;
				if (doc.scrollHeight <= window.innerHeight + 8) {
					scheduleLoadMore();
				}
			}
		});
		return () => cancelAnimationFrame(rafId);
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
			navigationGuard.reset();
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

{#snippet endlessScrollFooter()}
	{#if entries.length > 0 && !noSourcesEnabled}
		<div
			class="flex flex-wrap items-center justify-center gap-2 border-t border-border/60 px-3 py-3 text-xs text-muted-foreground"
		>
			{#if loadingMore}
				<Spinner class="size-4 text-primary" />
				<span>Loading more {activeCategory.label.toLowerCase()}...</span>
			{:else if hasMore}
				<span>
					Showing {entries.length}
					{activeCategory.label.toLowerCase()}{offset > 0 ? ` (starting from #${offset + 1})` : ''}
				</span>
				<Button type="button" variant="outline" size="xs" onclick={loadMoreNow}>Load more</Button>
			{:else}
				<span>
					Showing all {entries.length}
					{activeCategory.label.toLowerCase()}{offset > 0 ? ` (from #${offset + 1})` : ''}
				</span>
			{/if}
			{#if offset > 0}
				<Button
					type="button"
					variant="ghost"
					size="xs"
					disabled={loading}
					onclick={() =>
						navigateToState(
							{ ...currentQueryState(), offset: 0, itemName: null, itemId: null },
							{ replace: false }
						)}
				>
					Start from #1
				</Button>
			{/if}
		</div>
	{/if}
{/snippet}

<main
	class="mx-auto flex w-full max-w-7xl min-w-0 flex-col gap-4 px-3 py-4 sm:gap-5 sm:px-6 sm:py-5 lg:h-[calc(100dvh-var(--nav-height))] lg:flex-row lg:items-stretch lg:gap-6 lg:overflow-hidden"
>
	<!-- Desktop Split Left Rail (fits viewport without scrolling main window) -->
	<CompendiumCategoryRail
		{activeType}
		{activeCategory}
		{books}
		{selectedSourceIds}
		{savedSourcesPreference}
		{filters}
		activeFilterCount={activeFilterList.length}
		idPrefix="desktop-rail"
		onSelectCategory={(type) => selectCategory(type)}
		onSourcesChange={handleSourcesChange}
		onToggleRememberSources={handleToggleRememberSources}
		onSaveSourcesAsDefault={handleSaveSourcesAsDefault}
		onRestoreSavedSources={handleRestoreSavedSources}
		onUpdateFilter={updateFilter}
		onClearAllFilters={clearAllFilters}
		class="hidden lg:flex lg:h-full lg:w-60 lg:shrink-0 xl:w-64"
	/>

	<div class="flex min-w-0 flex-1 flex-col gap-4 sm:gap-5 lg:h-full lg:min-h-0">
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
			showCategoryTabs={false}
			facetsInRail
			{mobileFacetCount}
			onOpenMobileRail={() => (mobileRailOpen = true)}
			onViewModeChange={(mode) => {
				userSelectedViewMode = true;
				viewMode = mode;
			}}
			onSelectCategory={(type) => selectCategory(type)}
			onSearchInput={(value) => {
				navigationGuard.markInputEdit();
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
				<HugeiconsIcon
					icon={isOfflineErrorState ? CloudOffIcon : AlertCircleIcon}
					strokeWidth={2}
				/>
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
							disabled={loading || loadingMore}
							onclick={() =>
								entries.length > 0
									? void loadMoreEntries({ bypassCache: true })
									: void loadEntries(currentQueryState(), { bypassCache: true })}
						>
							Retry
						</Button>
					</div>
				</Alert.Description>
			</Alert.Root>
		{/if}

		<!-- Primary Full-Width Results Browser (Entry Details open in Slide-Over Sheet) -->
		<section
			aria-label={`${activeCategory.label} Results`}
			class="flex w-full min-w-0 flex-col gap-4 lg:min-h-0 lg:flex-1"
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
					bind:viewportRef={tableViewport}
					{activeType}
					{entries}
					{selectedKey}
					{sortBy}
					{sortOrder}
					{loading}
					preserveScroll
					{scrollResetKey}
					offline={isOfflineErrorState}
					class="lg:h-full lg:max-h-none lg:min-h-0 lg:flex-1"
					footer={endlessScrollFooter}
					onToggleSortColumn={toggleSortColumn}
					onSelectEntry={handleSelectEntry}
					onRetry={() => void loadEntries(currentQueryState(), { bypassCache: true })}
				/>
			{:else}
				<CompendiumCardGrid
					bind:viewportRef={cardViewport}
					{activeType}
					{entries}
					{selectedKey}
					{loading}
					preserveScroll
					{scrollResetKey}
					class="lg:h-full lg:max-h-none lg:min-h-0 lg:flex-1"
					footer={endlessScrollFooter}
					onSelectEntry={handleSelectEntry}
				/>
			{/if}
		</section>
	</div>
</main>

<!-- Mobile / Tablet Left Slide-Over Categories & Facets Drawer -->
<Sheet.Root bind:open={mobileRailOpen}>
	<Sheet.Content side="left" class="w-full max-w-xs overflow-hidden p-4 pt-12 sm:max-w-sm">
		<Sheet.Header class="sr-only">
			<Sheet.Title>Browse Compendium &amp; Filters</Sheet.Title>
			<Sheet.Description>
				Switch rulebook categories, filter by source books, and refine {activeCategory.label.toLowerCase()}
				facets.
			</Sheet.Description>
		</Sheet.Header>
		<CompendiumCategoryRail
			{activeType}
			{activeCategory}
			{books}
			{selectedSourceIds}
			{savedSourcesPreference}
			{filters}
			activeFilterCount={activeFilterList.length}
			idPrefix="mobile-rail"
			onSelectCategory={(type) => {
				mobileRailOpen = false;
				selectCategory(type);
			}}
			onSourcesChange={handleSourcesChange}
			onToggleRememberSources={handleToggleRememberSources}
			onSaveSourcesAsDefault={handleSaveSourcesAsDefault}
			onRestoreSavedSources={handleRestoreSavedSources}
			onUpdateFilter={updateFilter}
			onClearAllFilters={clearAllFilters}
			class="h-full min-h-0"
		/>
	</Sheet.Content>
</Sheet.Root>

<!-- Slide-Over Detail Sheet (Desktop & Mobile) -->
<Sheet.Root
	open={detailSheetOpen && Boolean(selectedEntry)}
	onOpenChange={(open) => {
		detailSheetOpen = open;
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
