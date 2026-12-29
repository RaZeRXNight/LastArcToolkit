<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import type { BookSource } from '#lib/encounters/types.js';
	import { cn } from '#lib/utils.js';
	import {
		Cancel01Icon,
		Settings02Icon,
		Sword01Icon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CampaignCharactersTab from './detail/CampaignCharactersTab.svelte';
	import CampaignEncountersTab from './detail/CampaignEncountersTab.svelte';
	import CampaignSourcesTab from './detail/CampaignSourcesTab.svelte';
	import type { CampaignRecord, CharacterRecord } from './types.js';

	interface Props {
		campaign: CampaignRecord;
		books: BookSource[];
		userCharacters: CharacterRecord[];
		isCampaignCreator: boolean;
		busy: boolean;
		detailTab?: 'characters' | 'encounters' | 'sources';
		layout?: 'inline' | 'sheet';
		class?: string;
		onClose?: () => void;
		onOpenBuilder: () => void;
		onOpenEncounter: (encounterId: string, mode: 'builder' | 'tracker') => void;
		onToggleCharacterActive: (characterId: string, active: boolean) => void;
		onRemoveCharacter: (characterId: string) => void;
		onAssignExistingCharacter: (characterId: string) => void;
		onCreateAndAssignCharacter: (data: {
			name: string;
			level: number;
			max_hp: number;
			max_mp: number;
			init_bonus: string;
		}) => Promise<boolean> | boolean;
		onDetachEncounter: (encounterId: string) => void;
		onCreateEncounter: (data: { name: string; summary: string }) => Promise<boolean> | boolean;
		onToggleBookSource: (bookId: string, enabled: boolean) => void;
		onSaveSettings: (data: { name: string; description: string; public: boolean }) => void;
		onDeleteCampaign: () => void;
	}

	let {
		campaign,
		books,
		userCharacters,
		isCampaignCreator,
		busy,
		detailTab = $bindable('characters'),
		layout = 'inline',
		class: className,
		onClose,
		onOpenBuilder,
		onOpenEncounter,
		onToggleCharacterActive,
		onRemoveCharacter,
		onAssignExistingCharacter,
		onCreateAndAssignCharacter,
		onDetachEncounter,
		onCreateEncounter,
		onToggleBookSource,
		onSaveSettings,
		onDeleteCampaign
	}: Props = $props();

	let activePartyStats = $derived.by(() => {
		const active = campaign.characters.filter((cc) => cc.active && cc.character);
		if (active.length === 0) return { count: 0, apl: 1 };
		const sum = active.reduce((acc, cc) => acc + (cc.character?.level ?? 1), 0);
		return {
			count: active.length,
			apl: Math.round((sum / active.length + Number.EPSILON) * 100) / 100
		};
	});
</script>

<article
	class={cn(
		'campaign-detail-panel',
		layout === 'sheet' && 'campaign-detail-panel--sheet',
		className
	)}
>
	<!-- Pinned Campaign Header -->
	<header class="flex shrink-0 flex-wrap items-start justify-between gap-3">
		<div class="flex min-w-0 flex-1 flex-col gap-1.5">
			<div class="flex flex-wrap items-center gap-2">
				<Badge variant={campaign.public ? 'secondary' : 'outline'}>
					{campaign.public ? 'Public' : 'Private'}
				</Badge>
				<Badge variant="default">
					Active Party: {activePartyStats.count} (APL {activePartyStats.apl})
				</Badge>
				{#if campaign.creator_name}
					<Badge variant="outline">GM: {campaign.creator_name}</Badge>
				{/if}
			</div>
			<h2 class="text-xl font-bold tracking-tight wrap-break-word text-foreground sm:text-2xl">
				{campaign.name}
			</h2>
			{#if campaign.description}
				<p class="text-sm text-muted-foreground">{campaign.description}</p>
			{/if}
		</div>

		<div class="flex shrink-0 items-center gap-1.5">
			<Button variant="default" size="sm" onclick={onOpenBuilder}>
				<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Encounter Builder</span>
			</Button>

			{#if onClose}
				<Button variant="ghost" size="icon-sm" onclick={onClose} aria-label="Close campaign detail">
					<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
				</Button>
			{/if}
		</div>
	</header>

	<Separator class="shrink-0" />

	<!-- Tabs Navigation -->
	<Tabs.Root
		value={detailTab}
		onValueChange={(v) => {
			if (v === 'characters' || v === 'encounters' || v === 'sources') {
				detailTab = v;
			}
		}}
		class="flex min-h-0 flex-1 flex-col gap-4"
	>
		<div class="overflow-x-auto rounded-4xl bg-muted">
			<Tabs.List class="w-max min-w-full justify-start sm:grid sm:grid-cols-3">
				<Tabs.Trigger value="characters" class="gap-1.5 rounded-4xl px-3">
					<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-4" />
					<span>Party ({campaign.characters.length})</span>
				</Tabs.Trigger>
				<Tabs.Trigger value="encounters" class="gap-1.5 rounded-4xl px-3">
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4" />
					<span>Encounters ({campaign.encounters.length})</span>
				</Tabs.Trigger>
				<Tabs.Trigger value="sources" class="gap-1.5 rounded-4xl px-3">
					<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} class="size-4" />
					<span>Sources &amp; Settings</span>
				</Tabs.Trigger>
			</Tabs.List>
		</div>

		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 pe-2">
			<Tabs.Content value="characters" class="mt-0">
				<CampaignCharactersTab
					{campaign}
					{userCharacters}
					{isCampaignCreator}
					{busy}
					{onToggleCharacterActive}
					{onRemoveCharacter}
					{onAssignExistingCharacter}
					{onCreateAndAssignCharacter}
				/>
			</Tabs.Content>

			<Tabs.Content value="encounters" class="mt-0">
				<CampaignEncountersTab
					{campaign}
					{isCampaignCreator}
					{busy}
					{onOpenEncounter}
					{onDetachEncounter}
					{onCreateEncounter}
				/>
			</Tabs.Content>

			<Tabs.Content value="sources" class="mt-0">
				<CampaignSourcesTab
					{campaign}
					{books}
					{isCampaignCreator}
					{busy}
					{onToggleBookSource}
					{onSaveSettings}
					{onDeleteCampaign}
				/>
			</Tabs.Content>
		</ScrollArea.Root>
	</Tabs.Root>
</article>
