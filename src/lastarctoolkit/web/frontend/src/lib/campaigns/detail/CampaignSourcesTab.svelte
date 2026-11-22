<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import type { BookSource } from '#lib/encounters/types.js';
	import {
		BookOpen01Icon,
		Delete02Icon,
		FloppyDiskIcon,
		Globe02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { CampaignRecord } from '../types.js';

	interface Props {
		campaign: CampaignRecord;
		books: BookSource[];
		isCampaignCreator: boolean;
		busy: boolean;
		onToggleBookSource: (bookId: string, enabled: boolean) => void;
		onSaveSettings: (data: { name: string; description: string; public: boolean }) => void;
		onDeleteCampaign: () => void;
	}

	let {
		campaign,
		books,
		isCampaignCreator,
		busy,
		onToggleBookSource,
		onSaveSettings,
		onDeleteCampaign
	}: Props = $props();

	const uid = $props.id();

	let editName = $derived(campaign.name);
	let editDesc = $derived(campaign.description ?? '');
	let editPublic = $derived(campaign.public);

	function submitSettings(e: SubmitEvent) {
		e.preventDefault();
		onSaveSettings({
			name: editName.trim() || 'Untitled Campaign',
			description: editDesc.trim(),
			public: editPublic
		});
	}
</script>

<div class="flex flex-col gap-6">
	<!-- Book Sources Section -->
	<div class="flex flex-col gap-3">
		<div>
			<h3 class="text-sm font-bold">Enabled Rulebook Sources</h3>
			<p class="text-xs text-muted-foreground">
				Control which imported PDF source books are active for this campaign.
			</p>
		</div>

		{#if books.length === 0}
			<p class="text-xs text-muted-foreground">No source books imported yet.</p>
		{:else}
			<div class="flex flex-col gap-2">
				{#each books as book (book.uuid)}
					{@const sourceEntry = campaign.sources.find((s) => s.book_id === book.uuid)}
					{@const isEnabled = sourceEntry ? sourceEntry.enabled : false}
					<div
						class="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/20 p-3"
					>
						<div class="flex items-center gap-2">
							<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-4 text-primary" />
							<span class="text-sm font-medium">{book.name}</span>
						</div>
						<Button
							variant={isEnabled ? 'default' : 'outline'}
							size="xs"
							disabled={!isCampaignCreator || busy}
							onclick={() => onToggleBookSource(book.uuid, !isEnabled)}
						>
							{isEnabled ? 'Enabled' : 'Disabled'}
						</Button>
					</div>
				{/each}
			</div>
		{/if}
	</div>

	{#if isCampaignCreator}
		<Separator />
		<form onsubmit={submitSettings} class="flex flex-col gap-4">
			<h3 class="text-sm font-bold">Campaign Settings</h3>
			<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<Field.Field>
					<Field.FieldLabel for={`${uid}-edit-campaign-name`}>Campaign Name</Field.FieldLabel>
					<Input id={`${uid}-edit-campaign-name`} type="text" required bind:value={editName} />
				</Field.Field>

				<Field.Field>
					<Field.FieldLabel for={`${uid}-edit-campaign-public`}>Visibility</Field.FieldLabel>
					<div class="pt-1">
						<Toggle
							id={`${uid}-edit-campaign-public`}
							variant="outline"
							pressed={editPublic}
							onPressedChange={(v) => (editPublic = v)}
						>
							<HugeiconsIcon icon={Globe02Icon} strokeWidth={2} />
							<span>{editPublic ? 'Public' : 'Private'}</span>
						</Toggle>
					</div>
				</Field.Field>

				<Field.Field class="sm:col-span-2">
					<Field.FieldLabel for={`${uid}-edit-campaign-desc`}>Description</Field.FieldLabel>
					<Textarea id={`${uid}-edit-campaign-desc`} rows={3} bind:value={editDesc} />
				</Field.Field>
			</Field.FieldGroup>

			<div class="flex flex-wrap items-center justify-between gap-2">
				<Button
					type="button"
					variant="destructive"
					size="sm"
					disabled={busy}
					onclick={onDeleteCampaign}
				>
					<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Delete Campaign</span>
				</Button>

				<Button type="submit" size="sm" disabled={busy}>
					<HugeiconsIcon icon={FloppyDiskIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Save Campaign</span>
				</Button>
			</div>
		</form>
	{/if}
</div>
