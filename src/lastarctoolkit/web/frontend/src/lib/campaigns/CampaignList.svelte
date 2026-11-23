<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Skeleton } from '#lib/components/ui/skeleton/index.js';
	import { cn } from '#lib/utils.js';
	import { BookOpen01Icon, RefreshIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { CampaignRecord } from './types.js';

	interface Props {
		campaigns: CampaignRecord[];
		selectedCampaignId: string | null;
		loading: boolean;
		hasActiveFilters: boolean;
		onSelectCampaign: (campaign: CampaignRecord) => void;
		onResetFilters: () => void;
	}

	let {
		campaigns,
		selectedCampaignId,
		loading,
		hasActiveFilters,
		onSelectCampaign,
		onResetFilters
	}: Props = $props();
</script>

<Card.Root class="py-4">
	<Card.Header class="px-4 py-0">
		<div class="flex items-center justify-between gap-2">
			<Card.Title class="text-base font-bold">Campaign Directory</Card.Title>
			<Badge variant="secondary">{campaigns.length}</Badge>
		</div>
	</Card.Header>

	<Card.Content class="px-4 pt-3 pb-0">
		{#if loading}
			<div class="flex flex-col gap-2">
				{#each [1, 2, 3, 4] as idx (idx)}
					<Skeleton class="h-20 w-full rounded-xl" />
				{/each}
			</div>
		{:else if campaigns.length === 0}
			<Empty.Root class="py-8">
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>No campaigns found</Empty.Title>
					<Empty.Description>
						{hasActiveFilters
							? 'No campaigns matched your search or filter scope.'
							: 'Create your first campaign to track party characters, sources, and encounters.'}
					</Empty.Description>
				</Empty.Header>
				{#if hasActiveFilters}
					<Empty.Content>
						<Button variant="outline" size="sm" onclick={onResetFilters}>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Reset Filters</span>
						</Button>
					</Empty.Content>
				{/if}
			</Empty.Root>
		{:else}
			<ScrollArea.Root orientation="vertical" class="max-h-136 pe-2">
				<div role="listbox" aria-label="Campaigns" class="flex flex-col gap-2.5 p-0.5">
					{#each campaigns as camp (camp.campaign_id)}
						{@const isSelected = camp.campaign_id === selectedCampaignId}
						<Card.Root
							onclick={() => onSelectCampaign(camp)}
							onkeydown={(e) => {
								if (e.key === 'Enter' || e.key === ' ') {
									e.preventDefault();
									onSelectCampaign(camp);
								}
							}}
							tabindex={0}
							role="option"
							aria-selected={isSelected}
							class={cn(
								'cursor-pointer py-3 transition-all hover:border-primary/50',
								isSelected && 'border-primary ring-2 ring-primary/30'
							)}
						>
							<Card.Header class="flex flex-col gap-1.5 px-3.5 py-0">
								<div class="flex items-start justify-between gap-2">
									<Card.Title class="min-w-0 truncate text-sm font-bold">
										{camp.name}
									</Card.Title>
									<Badge
										variant={camp.public ? 'secondary' : 'outline'}
										class="shrink-0 text-[10px]"
									>
										{camp.public ? 'Public' : 'Private'}
									</Badge>
								</div>

								{#if camp.description}
									<p class="line-clamp-2 text-xs text-muted-foreground">{camp.description}</p>
								{/if}

								<div class="flex flex-wrap items-center gap-1.5 pt-0.5">
									<Badge variant="outline" class="font-mono text-[10px]">
										{camp.characters.length}
										{camp.characters.length === 1 ? 'char' : 'chars'}
									</Badge>
									<Badge variant="outline" class="font-mono text-[10px]">
										{camp.encounters.length}
										{camp.encounters.length === 1 ? 'encounter' : 'encounters'}
									</Badge>
									{#if camp.creator_name}
										<span class="text-[11px] text-muted-foreground">by {camp.creator_name}</span>
									{/if}
								</div>
							</Card.Header>
						</Card.Root>
					{/each}
				</div>
			</ScrollArea.Root>
		{/if}
	</Card.Content>
</Card.Root>
