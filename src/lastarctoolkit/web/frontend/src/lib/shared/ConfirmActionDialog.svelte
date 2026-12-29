<script lang="ts">
	import * as AlertDialog from '#lib/components/ui/alert-dialog/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { Alert02Icon, Delete02Icon, RefreshIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		open: boolean;
		title: string;
		description: string;
		details?: string[];
		confirmLabel?: string;
		confirmingLabel?: string;
		cancelLabel?: string;
		iconKind?: 'delete' | 'reset';
		busy?: boolean;
		onConfirm: () => void | Promise<void>;
		onCancel?: () => void;
	}

	let {
		open = $bindable(false),
		title,
		description,
		details = [],
		confirmLabel = 'Confirm',
		confirmingLabel = 'Working...',
		cancelLabel = 'Cancel',
		iconKind = 'delete',
		busy = false,
		onConfirm,
		onCancel
	}: Props = $props();

	let internalBusy = $state(false);
	let isBusy = $derived(busy || internalBusy);

	async function handleConfirm() {
		if (isBusy) return;
		internalBusy = true;
		try {
			await onConfirm();
		} finally {
			internalBusy = false;
		}
	}

	function handleOpenChange(nextOpen: boolean) {
		if (!nextOpen && isBusy) {
			open = true;
			return;
		}
		open = nextOpen;
		if (!nextOpen) {
			onCancel?.();
		}
	}
</script>

<AlertDialog.Root {open} onOpenChange={handleOpenChange}>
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
					{title}
				</AlertDialog.Title>
			</div>
			<AlertDialog.Description
				class="min-w-0 text-sm leading-relaxed break-words text-muted-foreground"
			>
				{description}
			</AlertDialog.Description>
		</AlertDialog.Header>

		{#if details.length > 0}
			<ul
				class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-muted/25 p-3 text-xs leading-relaxed text-muted-foreground"
			>
				{#each details as detail, idx (`${idx}-${detail}`)}
					<li class="min-w-0 break-words">{detail}</li>
				{/each}
			</ul>
		{/if}

		<AlertDialog.Footer class="min-w-0 pt-1">
			<AlertDialog.Cancel disabled={isBusy}>{cancelLabel}</AlertDialog.Cancel>
			<Button
				type="button"
				variant="destructive"
				disabled={isBusy}
				onclick={() => void handleConfirm()}
				class="bg-destructive text-destructive-foreground hover:bg-destructive/90"
			>
				{#if isBusy}
					<Spinner data-icon="inline-start" />
					<span>{confirmingLabel}</span>
				{:else}
					<HugeiconsIcon
						icon={iconKind === 'reset' ? RefreshIcon : Delete02Icon}
						strokeWidth={2}
						data-icon="inline-start"
					/>
					<span>{confirmLabel}</span>
				{/if}
			</Button>
		</AlertDialog.Footer>
	</AlertDialog.Content>
</AlertDialog.Root>
