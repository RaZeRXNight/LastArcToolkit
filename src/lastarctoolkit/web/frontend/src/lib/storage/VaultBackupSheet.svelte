<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import type { CompendiumBook } from '#lib/compendium/types.js';
	import {
		collapseAllSourcesSelection,
		resolveEffectiveSourceIds,
		type SavedSourcesPreference
	} from '#lib/compendium/url-state.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { Switch } from '#lib/components/ui/switch/index.js';
	import ConfirmActionDialog from '#lib/shared/ConfirmActionDialog.svelte';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		BookmarkCheck01Icon,
		BookOpen01Icon,
		CloudIcon,
		CloudOffIcon,
		CloudUploadIcon,
		Delete02Icon,
		Download01Icon,
		FileExportIcon,
		HardDriveIcon,
		Login01Icon,
		RefreshIcon,
		Tick02Icon,
		Upload01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';

	interface Props {
		open: boolean;
		title?: string;
		description?: string;
		activeLocalId?: string | null;
		activeCharacterName?: string | null;
		campaignId?: string | null;
		showSources?: boolean;
		canEditSources?: boolean;
		books?: CompendiumBook[];
		selectedSourceIds?: string[] | null;
		sourceScopeLabel?: string | null;
		enabledSourceNames?: string[];
		savedSourcesPreference?: SavedSourcesPreference;
		campaignSourcesNote?: string | null;
		syncLabel?: string | null;
		isOffline?: boolean;
		isCloudSynced?: boolean;
		onSourcesChange?: (nextSourceIds: string[] | null) => void;
		onToggleRememberSources?: (remember: boolean) => void;
		onExportSingle?: () => void | Promise<void>;
		onVaultChanged?: () => void;
	}

	let {
		open = $bindable(false),
		title,
		description,
		activeLocalId = null,
		activeCharacterName = null,
		campaignId = null,
		showSources = false,
		canEditSources = true,
		books = [],
		selectedSourceIds = null,
		sourceScopeLabel = null,
		enabledSourceNames = [],
		savedSourcesPreference = { remember: true, sourceIds: null },
		campaignSourcesNote = null,
		syncLabel = null,
		isOffline = false,
		isCloudSynced = false,
		onSourcesChange,
		onToggleRememberSources,
		onExportSingle,
		onVaultChanged
	}: Props = $props();

	let isMobile = $state(false);
	let busy = $state(false);
	let importMode = $state<'merge' | 'replace'>('merge');
	let fileInputRef = $state<HTMLInputElement | null>(null);
	let replaceConfirmOpen = $state(false);
	let pendingReplaceImport = $state<{ filename: string; text: string } | null>(null);
	let clearOfflineConfirmOpen = $state(false);

	let activeSourceIds = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));
	let activeSourceLookup = $derived.by(() => {
		const map: Record<string, true> = Object.create(null);
		for (const id of activeSourceIds) {
			map[id] = true;
		}
		return map;
	});
	let isAllSources = $derived(
		selectedSourceIds === null || (books.length > 0 && activeSourceIds.length === books.length)
	);
	let isNoSources = $derived(selectedSourceIds !== null && activeSourceIds.length === 0);
	let canModifySources = $derived(Boolean(canEditSources && onSourcesChange));
	let effectiveTitle = $derived(
		title ?? (showSources ? 'Character Settings' : 'Local Vault & Cloud Backup')
	);
	let activeEnvelope = $derived(
		activeLocalId
			? (characterVault.visibleEnvelopes.find((e) => e.localId === activeLocalId) ?? null)
			: null
	);
	let canExportSingle = $derived(Boolean((activeLocalId && activeEnvelope) || onExportSingle));

	function formatTimestamp(iso: string | null): string {
		if (!iso) return 'Never';
		const ms = Date.parse(iso);
		if (Number.isNaN(ms)) return 'Recently';
		const diffSec = Math.max(0, Math.floor((Date.now() - ms) / 1000));
		if (diffSec < 60) return 'Just now';
		if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
		if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
		const days = Math.floor(diffSec / 86400);
		if (days < 14) return `${days} ${days === 1 ? 'day' : 'days'} ago`;
		return new Date(ms).toLocaleDateString();
	}

	function handleToggleBook(uuid: string) {
		if (!canModifySources || !onSourcesChange) return;
		const next = activeSourceLookup[uuid]
			? activeSourceIds.filter((id) => id !== uuid)
			: [...activeSourceIds, uuid];
		onSourcesChange(collapseAllSourcesSelection(next, books));
	}

	function handleOnlyBook(uuid: string) {
		if (!canModifySources || !onSourcesChange) return;
		onSourcesChange(collapseAllSourcesSelection([uuid], books));
	}

	async function handleExportVault() {
		busy = true;
		try {
			const res = await characterVault.exportVaultBackupFile();
			toast.success(
				`Downloaded ${res.filename} (${res.count} ${res.count === 1 ? 'hero' : 'heroes'}).`
			);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to export vault backup.');
		} finally {
			busy = false;
		}
	}

	async function handleExportSingle() {
		if (!canExportSingle) return;
		busy = true;
		try {
			if (activeLocalId && activeEnvelope) {
				const res = await characterVault.exportSingleCharacterFile(activeLocalId);
				toast.success(`Exported ${res.filename}.`);
			} else if (onExportSingle) {
				await onExportSingle();
			}
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to export character JSON.');
		} finally {
			busy = false;
		}
	}

	async function executeImport(text: string, mode: 'merge' | 'replace') {
		busy = true;
		try {
			const res = await characterVault.importBackupJson(text, mode);
			toast.success(
				res.kind === 'vault'
					? `Restored vault backup: ${res.addedCount} added, ${res.updatedCount} updated.`
					: `Imported character JSON: ${res.addedCount} added, ${res.updatedCount} updated.`
			);
			onVaultChanged?.();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to import backup file.');
		} finally {
			busy = false;
		}
	}

	async function handleImportFile(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;
		try {
			const text = await file.text();
			if (importMode === 'replace' && characterVault.localCount > 0) {
				pendingReplaceImport = { filename: file.name, text };
				replaceConfirmOpen = true;
				return;
			}
			await executeImport(text, importMode);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to read backup file.');
		} finally {
			input.value = '';
		}
	}

	async function handleConfirmReplaceImport() {
		const pending = pendingReplaceImport;
		if (!pending) return;
		await executeImport(pending.text, 'replace');
		replaceConfirmOpen = false;
		pendingReplaceImport = null;
	}

	async function handleBackupActiveHero() {
		if (!activeLocalId || !authState.isAuthenticated) return;
		busy = true;
		try {
			const updated = await characterVault.backupCharacterToCloud(activeLocalId, {
				campaignId: campaignId || null
			});
			toast.success(`Backed up "${updated.record.name}" to your cloud account.`);
			onVaultChanged?.();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Cloud backup failed.');
		} finally {
			busy = false;
		}
	}

	async function handleSyncAllCloud() {
		if (!authState.isAuthenticated) return;
		busy = true;
		try {
			const res = await characterVault.syncWithCloud({ pushLocalOnly: true });
			if (res.conflicts.length > 0) {
				toast.warning(
					`Synced (${res.pushed} pushed, ${res.pulled} pulled). ${res.conflicts.length} conflict(s) need your choice below.`
				);
			} else {
				toast.success(
					`Cloud sync complete: ${res.pushed} backed up, ${res.pulled} pulled from cloud.`
				);
			}
			onVaultChanged?.();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Cloud sync failed.');
		} finally {
			busy = false;
		}
	}

	async function handleResolveConflict(
		localId: string,
		choice: 'keep_local' | 'use_cloud' | 'keep_both'
	) {
		busy = true;
		try {
			await characterVault.resolveConflict(localId, choice);
			toast.success('Resolved sync conflict.');
			onVaultChanged?.();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to resolve conflict.');
		} finally {
			busy = false;
		}
	}

	async function handleClearOfflineCloudCopies() {
		busy = true;
		try {
			const removed = await characterVault.clearCachedCloudCopies({ includeLocalModified: true });
			clearOfflineConfirmOpen = false;
			toast.success(
				removed > 0
					? `Cleared ${removed} offline cloud ${removed === 1 ? 'copy' : 'copies'} from this browser.`
					: 'Cleared cached cloud session from this browser.'
			);
			onVaultChanged?.();
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to clear offline cloud copies.');
		} finally {
			busy = false;
		}
	}

	onMount(() => {
		const mq = window.matchMedia('(max-width: 767px)');
		isMobile = mq.matches;
		const handler = (e: MediaQueryListEvent) => {
			isMobile = e.matches;
		};
		mq.addEventListener('change', handler);
		return () => mq.removeEventListener('change', handler);
	});
</script>

<Sheet.Root bind:open>
	<Sheet.Content
		side={isMobile ? 'bottom' : 'right'}
		class={cn(
			'flex flex-col gap-0 overflow-hidden p-0',
			isMobile ? 'max-h-[88dvh] rounded-t-2xl' : 'w-full sm:max-w-md'
		)}
	>
		<Sheet.Header class="border-b border-border/80 px-5 py-4">
			<Sheet.Title class="font-serif text-lg font-bold">
				{effectiveTitle}
			</Sheet.Title>
			<Sheet.Description class="text-xs">
				{#if description}
					{description}
				{:else if showSources}
					Choose active source books for this character, export <code class="font-mono">.json</code>
					or <code class="font-mono">.lastarc.json</code> backups, or sync with an online account.
				{:else}
					Characters save automatically in this browser with zero login required. Download a
					<code class="font-mono">.lastarc.json</code> backup or sync with an online account anytime.
				{/if}
			</Sheet.Description>
		</Sheet.Header>

		<div class="vault-sheet-body">
			{#if syncLabel}
				<div
					class={cn(
						'flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium',
						isOffline
							? 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300'
							: isCloudSynced
								? 'border-teal-500/40 bg-teal-500/10 text-teal-800 dark:text-teal-300'
								: 'border-border bg-muted/40 text-muted-foreground'
					)}
				>
					<HugeiconsIcon
						icon={isOffline ? CloudOffIcon : HardDriveIcon}
						strokeWidth={2}
						class="size-4 shrink-0"
					/>
					<span class="min-w-0 flex-1 break-words">{syncLabel}</span>
				</div>
			{/if}

			{#if showSources}
				<section class="flex flex-col gap-3 rounded-2xl border border-border/80 bg-card/60 p-3.5">
					<div class="flex items-start justify-between gap-2">
						<div class="flex min-w-0 flex-col gap-0.5">
							<span class="flex items-center gap-1.5 text-sm font-bold text-foreground">
								<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-4 text-primary" />
								<span>Source Books</span>
							</span>
							<span class="font-mono text-[11px] text-muted-foreground">
								{#if books.length > 0}
									{activeSourceIds.length} of {books.length} enabled
								{:else}
									No source books loaded
								{/if}
							</span>
						</div>

						{#if canModifySources && onSourcesChange}
							<div class="flex shrink-0 items-center gap-1.5">
								<Button
									type="button"
									variant="outline"
									size="xs"
									class="h-7 px-2.5"
									disabled={isAllSources}
									onclick={() => onSourcesChange(null)}
								>
									All
								</Button>
								<Button
									type="button"
									variant="outline"
									size="xs"
									class="h-7 px-2.5"
									disabled={isNoSources}
									onclick={() => onSourcesChange([])}
								>
									None
								</Button>
							</div>
						{:else}
							<Badge variant="outline" class="shrink-0 text-[10px]">Read-Only</Badge>
						{/if}
					</div>

					{#if sourceScopeLabel || books.length > 0}
						<div
							class="flex flex-wrap items-center gap-1.5 rounded-xl border border-border/70 bg-muted/35 px-2.5 py-2"
						>
							<Badge
								variant={isNoSources || sourceScopeLabel === 'Sources: 0 books'
									? 'destructive'
									: sourceScopeLabel
										? 'secondary'
										: 'outline'}
								class="max-w-full font-mono text-[11px]"
							>
								<span class="min-w-0 break-words">{sourceScopeLabel ?? 'All Sources Enabled'}</span>
							</Badge>
							{#if enabledSourceNames.length > 0 && sourceScopeLabel}
								<span
									class="min-w-0 flex-1 text-[11px] leading-snug break-words text-muted-foreground"
								>
									Active: {enabledSourceNames.join(', ')}
								</span>
							{/if}
						</div>
					{/if}

					{#if campaignSourcesNote}
						<p class="rounded-lg bg-muted/50 px-2.5 py-1.5 text-[11px] text-muted-foreground">
							{campaignSourcesNote}
						</p>
					{/if}

					<div class="vault-sources-list">
						{#if books.length === 0}
							<p class="py-3 text-center text-xs text-muted-foreground">No source books loaded.</p>
						{:else}
							{#each books as book (book.uuid)}
								{@const enabled = Boolean(activeSourceLookup[book.uuid])}
								<div
									class={cn(
										'flex shrink-0 items-center justify-between gap-1.5 rounded-xl border border-transparent p-1 transition-colors',
										canModifySources && 'hover:bg-muted/60',
										enabled && 'border-border/60 bg-muted/35'
									)}
								>
									<button
										type="button"
										role="checkbox"
										aria-checked={enabled}
										disabled={!canModifySources}
										onclick={() => handleToggleBook(book.uuid)}
										class={cn(
											'flex min-h-9 min-w-0 flex-1 items-center gap-2.5 rounded-lg px-2 py-1.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/60',
											!canModifySources && 'cursor-default opacity-80'
										)}
									>
										<span
											aria-hidden="true"
											class={cn(
												'flex size-5 shrink-0 items-center justify-center rounded-md border transition-colors',
												enabled
													? 'border-primary bg-primary text-primary-foreground'
													: 'border-input bg-background text-transparent'
											)}
										>
											{#if enabled}
												<HugeiconsIcon icon={Tick02Icon} strokeWidth={2.5} class="size-3.5" />
											{/if}
										</span>
										<span
											class={cn(
												'min-w-0 flex-1 text-sm leading-snug break-words',
												enabled ? 'font-medium text-foreground' : 'text-muted-foreground'
											)}
										>
											{book.name}
										</span>
									</button>

									{#if canModifySources && books.length > 1}
										<Button
											type="button"
											variant="ghost"
											size="xs"
											onclick={() => handleOnlyBook(book.uuid)}
											aria-label={`Select only ${book.name}`}
											class="h-7 shrink-0 px-2.5 text-xs text-muted-foreground hover:text-foreground"
										>
											Only
										</Button>
									{/if}
								</div>
							{/each}
						{/if}
					</div>

					{#if canModifySources && onToggleRememberSources}
						<Separator />
						<div class="flex items-center justify-between gap-3 pt-0.5">
							<label
								for="vault-drawer-remember-sources"
								class="flex min-w-0 cursor-pointer items-center gap-2"
							>
								<HugeiconsIcon
									icon={BookmarkCheck01Icon}
									strokeWidth={2}
									class="size-4 shrink-0 text-muted-foreground"
								/>
								<span class="text-xs font-medium text-foreground">Remember in browser</span>
							</label>
							<Switch
								id="vault-drawer-remember-sources"
								checked={savedSourcesPreference.remember}
								onCheckedChange={(checked) => onToggleRememberSources(checked)}
								aria-label="Remember preferred sources in browser"
							/>
						</div>
					{/if}
				</section>
			{/if}

			<!-- Local Browser Vault & File Backups -->
			<section class="flex flex-col gap-3 rounded-2xl border border-border/80 bg-card/60 p-3.5">
				<div class="flex items-start justify-between gap-2">
					<div class="flex flex-col gap-0.5">
						<span class="flex items-center gap-1.5 text-sm font-bold text-foreground">
							<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} class="size-4 text-primary" />
							<span>Local Browser Vault</span>
						</span>
						<span class="font-mono text-[11px] text-muted-foreground">
							{characterVault.localCount}
							{characterVault.localCount === 1 ? 'hero' : 'heroes'} stored · Last file backup:
							{formatTimestamp(characterVault.meta.lastFileBackupAt)}
						</span>
					</div>
					<Badge
						variant={characterVault.storageBackend === 'memory' ? 'destructive' : 'outline'}
						class="font-mono text-[10px]"
					>
						{characterVault.storageBackend === 'indexeddb'
							? 'IndexedDB'
							: characterVault.storageBackend === 'localstorage'
								? 'localStorage'
								: 'Temp Memory'}
					</Badge>
				</div>

				{#if characterVault.storageBackend === 'memory'}
					<Alert.Root variant="destructive">
						<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
						<Alert.Title>Browser storage is restricted</Alert.Title>
						<Alert.Description class="text-xs">
							IndexedDB and localStorage are unavailable in this browser context. Characters will
							not survive a page refresh — download a <code class="font-mono">.lastarc.json</code>
							backup before closing this tab.
						</Alert.Description>
					</Alert.Root>
				{/if}

				<p class="text-[11px] leading-relaxed text-muted-foreground">
					Clearing browser site data can erase local heroes. Save a portable
					<code class="font-mono text-foreground">.lastarc.json</code> backup file or sign in for cloud
					backup.
				</p>

				<div class="flex flex-col gap-2">
					<Button
						type="button"
						variant="secondary"
						class="min-h-11 w-full justify-center gap-2"
						disabled={busy}
						onclick={() => void handleExportVault()}
					>
						<HugeiconsIcon icon={Download01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Download Vault Backup (.lastarc.json)</span>
					</Button>

					{#if canExportSingle}
						<Button
							type="button"
							variant="outline"
							class="min-h-11 w-full justify-center gap-2"
							disabled={busy}
							onclick={() => void handleExportSingle()}
						>
							<HugeiconsIcon icon={FileExportIcon} strokeWidth={2} data-icon="inline-start" />
							<span>
								Export {activeCharacterName?.trim() || activeEnvelope?.record.name || 'Character'} (.json)
							</span>
						</Button>
					{/if}

					<div class="flex items-center gap-2">
						<Button
							type="button"
							variant="outline"
							class="min-h-11 flex-1 justify-center gap-2"
							disabled={busy}
							onclick={() => fileInputRef?.click()}
						>
							<HugeiconsIcon icon={Upload01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Restore / Import JSON</span>
						</Button>

						<div class="flex items-center rounded-xl border border-border bg-background p-0.5">
							<button
								type="button"
								onclick={() => (importMode = 'merge')}
								class={cn(
									'rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition-colors',
									importMode === 'merge'
										? 'bg-primary text-primary-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Merge
							</button>
							<button
								type="button"
								onclick={() => (importMode = 'replace')}
								class={cn(
									'rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition-colors',
									importMode === 'replace'
										? 'bg-destructive text-destructive-foreground'
										: 'text-muted-foreground hover:text-foreground'
								)}
							>
								Replace
							</button>
						</div>
					</div>

					<input
						bind:this={fileInputRef}
						type="file"
						accept=".json,.lastarc.json,application/json"
						class="hidden"
						onchange={handleImportFile}
					/>
				</div>
			</section>

			<!-- Optional Account Cloud Backup -->
			<section class="flex flex-col gap-3 rounded-2xl border border-border/80 bg-card/60 p-3.5">
				<div class="flex items-center justify-between gap-2">
					<div class="flex flex-col gap-0.5">
						<span class="flex items-center gap-1.5 text-sm font-bold text-foreground">
							<HugeiconsIcon icon={CloudIcon} strokeWidth={2} class="size-4 text-primary" />
							<span>Account Cloud Backup</span>
						</span>
						<span class="font-mono text-[11px] text-muted-foreground">
							{#if authState.isAuthenticated}
								{characterVault.backedUpCount} of {characterVault.localCount} backed up · Last sync:
								{formatTimestamp(characterVault.meta.lastCloudSyncAt)}
							{:else}
								Optional · Sync across devices &amp; link to campaigns
							{/if}
						</span>
					</div>
					{#if authState.isAuthenticated && authState.user}
						<Badge variant="secondary" class="max-w-28 truncate text-[10px]">
							{authState.user.name}
						</Badge>
					{/if}
				</div>

				{#if authState.isAuthenticated}
					<div class="flex flex-wrap items-center gap-2">
						{#if activeLocalId && activeEnvelope}
							<Button
								type="button"
								variant="default"
								class="min-h-11 flex-1 justify-center gap-2"
								disabled={busy || characterVault.syncing}
								onclick={() => void handleBackupActiveHero()}
							>
								{#if busy}
									<Spinner data-icon="inline-start" />
								{:else}
									<HugeiconsIcon icon={CloudUploadIcon} strokeWidth={2} data-icon="inline-start" />
								{/if}
								<span>Back Up Hero</span>
							</Button>
						{/if}

						<Button
							type="button"
							variant={activeLocalId ? 'outline' : 'default'}
							class="min-h-11 flex-1 justify-center gap-2"
							disabled={busy || characterVault.syncing}
							onclick={() => void handleSyncAllCloud()}
						>
							{#if characterVault.syncing}
								<Spinner data-icon="inline-start" />
							{:else}
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							{/if}
							<span>Sync All to Cloud</span>
						</Button>
					</div>

					<Separator />

					<div class="flex items-center justify-between gap-3">
						<label for="vault-auto-cloud-backup" class="flex min-w-0 cursor-pointer flex-col">
							<span class="text-xs font-medium text-foreground">Auto-backup when signed in</span>
							<span class="text-[11px] text-muted-foreground">
								Automatically mirror saved heroes to your online account
							</span>
						</label>
						<Switch
							id="vault-auto-cloud-backup"
							checked={characterVault.meta.autoCloudBackup}
							onCheckedChange={(checked) => void characterVault.setAutoCloudBackup(checked)}
							aria-label="Auto-backup when signed in"
						/>
					</div>

					<div class="flex items-center justify-between gap-3">
						<label for="vault-clear-on-signout" class="flex min-w-0 cursor-pointer flex-col">
							<span class="text-xs font-medium text-foreground">
								Clear local copies on sign-out
							</span>
							<span class="text-[11px] text-muted-foreground">
								Remove synced cloud copies from this browser when you sign out (shared devices)
							</span>
						</label>
						<Switch
							id="vault-clear-on-signout"
							checked={characterVault.meta.clearCloudCopiesOnSignOut}
							onCheckedChange={(checked) =>
								void characterVault.setClearCloudCopiesOnSignOut(checked)}
							aria-label="Clear local copies of cloud characters on sign-out"
						/>
					</div>
				{:else}
					<Button
						type="button"
						variant="outline"
						class="min-h-11 w-full justify-center gap-2"
						onclick={() => {
							open = false;
							authState.openSheet('sign-in');
						}}
					>
						<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Sign In for Cloud Backup</span>
					</Button>

					{#if characterVault.cachedCloudCopyCount > 0 || characterVault.meta.lastAuthenticatedUserId !== null}
						<Separator />
						<div class="flex flex-col gap-2">
							<div class="flex items-center justify-between gap-3">
								<label
									for="vault-clear-on-signout-guest"
									class="flex min-w-0 cursor-pointer flex-col"
								>
									<span class="text-xs font-medium text-foreground">
										Clear local copies on sign-out
									</span>
									<span class="text-[11px] text-muted-foreground">
										Keep off to access cloud heroes while signed out or offline
									</span>
								</label>
								<Switch
									id="vault-clear-on-signout-guest"
									checked={characterVault.meta.clearCloudCopiesOnSignOut}
									onCheckedChange={(checked) =>
										void characterVault.setClearCloudCopiesOnSignOut(checked)}
									aria-label="Clear local copies of cloud characters on sign-out"
								/>
							</div>

							<Button
								type="button"
								variant="outline"
								class="min-h-10 w-full justify-center gap-2 text-destructive hover:text-destructive"
								disabled={busy}
								onclick={() => (clearOfflineConfirmOpen = true)}
							>
								<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} data-icon="inline-start" />
								<span>
									Clear Offline Cloud Copies ({characterVault.cachedCloudCopyCount})
								</span>
							</Button>
						</div>
					{/if}
				{/if}

				{#if authState.isAuthenticated && characterVault.conflicts.length > 0}
					<Separator />
					<div class="flex flex-col gap-2">
						<span class="text-xs font-bold text-destructive">
							Sync Conflicts ({characterVault.conflicts.length})
						</span>
						{#each characterVault.conflicts as conflict (conflict.localId)}
							<div
								class="flex flex-col gap-2 rounded-xl border border-destructive/40 bg-destructive/5 p-3 text-xs"
							>
								<div class="font-bold text-foreground">{conflict.local.record.name}</div>
								<div class="grid grid-cols-2 gap-2 font-mono text-[11px] text-muted-foreground">
									<div>
										Local: Lv {conflict.local.record.level} · {formatTimestamp(
											conflict.local.localUpdatedAt
										)}
									</div>
									<div>
										Cloud: Lv {conflict.cloud.level} · {formatTimestamp(conflict.cloud.updated_at)}
									</div>
								</div>
								<div class="flex flex-wrap gap-1.5">
									<Button
										type="button"
										size="xs"
										variant="default"
										disabled={busy}
										onclick={() => void handleResolveConflict(conflict.localId, 'keep_local')}
									>
										Keep Local
									</Button>
									<Button
										type="button"
										size="xs"
										variant="secondary"
										disabled={busy}
										onclick={() => void handleResolveConflict(conflict.localId, 'use_cloud')}
									>
										Use Cloud
									</Button>
									<Button
										type="button"
										size="xs"
										variant="outline"
										disabled={busy}
										onclick={() => void handleResolveConflict(conflict.localId, 'keep_both')}
									>
										Keep Both
									</Button>
								</div>
							</div>
						{/each}
					</div>
				{/if}
			</section>
		</div>
	</Sheet.Content>
</Sheet.Root>

<ConfirmActionDialog
	bind:open={replaceConfirmOpen}
	title="Replace local browser vault?"
	description={pendingReplaceImport
		? `Importing "${pendingReplaceImport.filename}" in Replace mode will permanently erase all ${characterVault.localCount} existing local ${characterVault.localCount === 1 ? 'hero' : 'heroes'} in this browser before restoring from the file.`
		: ''}
	details={pendingReplaceImport
		? [
				`File: ${pendingReplaceImport.filename}`,
				'This cannot be undone unless you already downloaded a backup or synced to your cloud account.'
			]
		: []}
	confirmLabel="Replace Local Vault"
	confirmingLabel="Restoring..."
	{busy}
	onConfirm={handleConfirmReplaceImport}
	onCancel={() => {
		pendingReplaceImport = null;
	}}
/>

<ConfirmActionDialog
	bind:open={clearOfflineConfirmOpen}
	title="Clear offline cloud copies?"
	description={`Remove ${characterVault.cachedCloudCopyCount} cached cloud ${characterVault.cachedCloudCopyCount === 1 ? 'character' : 'characters'} from this browser's local vault. Your heroes stay safe in your cloud account.`}
	details={[
		'Local-only heroes created without an account will not be affected.',
		'Any unsynced offline edits made to cached cloud copies on this device will be discarded.'
	]}
	confirmLabel="Clear Offline Copies"
	confirmingLabel="Clearing..."
	{busy}
	onConfirm={handleClearOfflineCloudCopies}
/>
