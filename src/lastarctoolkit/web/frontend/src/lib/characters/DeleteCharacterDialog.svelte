<script lang="ts">
	import * as AlertDialog from '#lib/components/ui/alert-dialog/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { Switch } from '#lib/components/ui/switch/index.js';
	import {
		Alert02Icon,
		CheckmarkCircle02Icon,
		Delete02Icon,
		Download01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		open: boolean;
		session: number;
		characterName: string;
		characterLevel: number;
		storageScope: 'local' | 'local_cloud_copy' | 'cloud' | 'both';
		busy?: boolean;
		onBackupJson: () => Promise<string | null>;
		onConfirmDelete: (options: { backupFirst: boolean }) => Promise<void>;
	}

	let {
		open = $bindable(false),
		session,
		characterName,
		characterLevel,
		storageScope,
		busy = false,
		onBackupJson,
		onConfirmDelete
	}: Props = $props();

	let backupPref = $state<{ session: number; enabled: boolean } | null>(null);
	let backedUpState = $state<{ session: number; filename: string } | null>(null);
	let exporting = $state(false);

	let backupBeforeDelete = $derived(backupPref?.session === session ? backupPref.enabled : false);
	let backedUpFilename = $derived(
		backedUpState?.session === session ? backedUpState.filename : null
	);

	let scopeDescription = $derived.by(() => {
		if (storageScope === 'both') {
			return `This will permanently remove ${characterName} (Lv ${characterLevel}) from both your browser vault and your cloud account. This action cannot be undone.`;
		}
		if (storageScope === 'local_cloud_copy') {
			return `This will remove the offline local copy of ${characterName} (Lv ${characterLevel}) from this browser. Your cloud copy remains safely stored in your account until you sign in and delete it.`;
		}
		if (storageScope === 'cloud') {
			return `This will permanently remove ${characterName} (Lv ${characterLevel}) from your cloud account. This action cannot be undone.`;
		}
		return `This will permanently remove ${characterName} (Lv ${characterLevel}) from your browser vault. This action cannot be undone.`;
	});

	let needsBackupOnDelete = $derived(backupBeforeDelete && !backedUpFilename);

	async function handleBackupNow() {
		if (exporting || busy) return;
		const currentSession = session;
		exporting = true;
		try {
			const filename = await onBackupJson();
			if (filename) {
				backedUpState = { session: currentSession, filename };
			}
		} finally {
			exporting = false;
		}
	}
</script>

<AlertDialog.Root bind:open>
	<AlertDialog.Content
		class="w-[calc(100%-2rem)] max-w-md min-w-0 grid-cols-[minmax(0,1fr)] gap-4 overflow-hidden rounded-2xl border border-border bg-card p-5 text-card-foreground shadow-lg sm:w-full sm:max-w-md sm:p-6"
	>
		<AlertDialog.Header
			class="min-w-0 place-items-start gap-2 text-left sm:place-items-start sm:text-left"
		>
			<div class="flex min-w-0 items-center gap-2.5">
				<div
					class="flex size-9 shrink-0 items-center justify-center rounded-xl border border-destructive/30 bg-destructive/15 text-destructive"
				>
					<HugeiconsIcon icon={Alert02Icon} strokeWidth={2} class="size-5" />
				</div>
				<AlertDialog.Title class="min-w-0 font-serif text-xl font-bold break-words">
					Delete "{characterName}"?
				</AlertDialog.Title>
			</div>
			<AlertDialog.Description
				class="min-w-0 text-sm leading-relaxed break-words text-muted-foreground"
			>
				{scopeDescription}
			</AlertDialog.Description>
		</AlertDialog.Header>

		<!-- Optional JSON Backup Box -->
		<div class="flex min-w-0 flex-col gap-3 rounded-xl border border-border/80 bg-muted/25 p-3.5">
			<div class="flex min-w-0 items-start justify-between gap-3">
				<label
					for="delete-backup-json-switch"
					class="flex min-w-0 flex-1 cursor-pointer flex-col gap-0.5"
				>
					<span class="text-sm font-semibold break-words text-foreground">
						Back up character as JSON before deleting
					</span>
					<span class="text-xs leading-snug break-words text-muted-foreground">
						Downloads a <code class="font-mono text-[11px]">.lastarc-character.json</code> file you can
						re-import anytime.
					</span>
				</label>
				<Switch
					id="delete-backup-json-switch"
					checked={backupBeforeDelete}
					onCheckedChange={(checked) => {
						backupPref = { session, enabled: checked };
					}}
					disabled={busy || exporting}
				/>
			</div>

			<div
				class="flex min-w-0 flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2.5"
			>
				{#if backedUpFilename}
					<Badge
						variant="secondary"
						title={`Saved ${backedUpFilename}`}
						class="max-w-full min-w-0 flex-1 justify-start gap-1 overflow-hidden font-mono text-[11px]"
					>
						<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} class="size-3.5 shrink-0" />
						<span class="min-w-0 truncate">Saved {backedUpFilename}</span>
					</Badge>
				{:else}
					<span class="min-w-0 text-xs text-muted-foreground">Or save a copy right now:</span>
				{/if}

				<Button
					type="button"
					variant="outline"
					size="xs"
					disabled={busy || exporting}
					onclick={() => void handleBackupNow()}
					class="shrink-0"
				>
					{#if exporting}
						<Spinner data-icon="inline-start" />
						<span>Exporting...</span>
					{:else}
						<HugeiconsIcon icon={Download01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>{backedUpFilename ? 'Download Again' : 'Backup JSON'}</span>
					{/if}
				</Button>
			</div>
		</div>

		<AlertDialog.Footer class="min-w-0 pt-1">
			<AlertDialog.Cancel disabled={busy || exporting}>Cancel</AlertDialog.Cancel>
			<Button
				type="button"
				variant="destructive"
				disabled={busy || exporting}
				onclick={() => void onConfirmDelete({ backupFirst: needsBackupOnDelete })}
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
			>
				{#if busy}
					<Spinner data-icon="inline-start" />
					<span>Deleting...</span>
				{:else}
					<HugeiconsIcon
						icon={needsBackupOnDelete ? Download01Icon : Delete02Icon}
						strokeWidth={2}
						data-icon="inline-start"
					/>
					<span>{needsBackupOnDelete ? 'Backup & Delete' : 'Delete Character'}</span>
				{/if}
			</Button>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
