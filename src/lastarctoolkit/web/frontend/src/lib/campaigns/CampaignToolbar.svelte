<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import {
		Cancel01Icon,
		Login01Icon,
		PlusSignIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		campaignCount: number;
		searchQuery: string;
		filterScope: 'all' | 'mine' | 'public';
		showCreateForm: boolean;
		onSearchChange: (val: string) => void;
		onFilterScopeChange: (scope: 'all' | 'mine' | 'public') => void;
		onToggleCreateForm: () => void;
	}

	let {
		campaignCount,
		searchQuery,
		filterScope,
		showCreateForm,
		onSearchChange,
		onFilterScopeChange,
		onToggleCreateForm
	}: Props = $props();
</script>

<Card.Root class="py-4">
	<Card.Content class="flex flex-col gap-4 px-4 py-0">
		<div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
			<div class="flex min-w-0 flex-1 flex-col gap-1">
				<div class="flex flex-wrap items-center gap-2.5">
					<h1 class="text-xl font-bold tracking-tight">Campaigns &amp; Party Rosters</h1>
					<Badge variant="secondary">
						{campaignCount}
						{campaignCount === 1 ? 'Campaign' : 'Campaigns'}
					</Badge>
				</div>
				<p class="text-sm text-muted-foreground">
					Organize campaigns, enable rulebook sources, manage active player characters, and launch
					linked encounters.
				</p>
			</div>

			<div class="flex w-full shrink-0 flex-col gap-2 md:w-88 lg:w-96">
				<InputGroup.Root class="w-full">
					<InputGroup.Addon align="inline-start">
						<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
					</InputGroup.Addon>
					<InputGroup.Input
						type="search"
						placeholder="Search campaigns by name or description..."
						value={searchQuery}
						oninput={(e) => onSearchChange(e.currentTarget.value)}
						aria-label="Search campaigns"
					/>
					{#if searchQuery}
						<InputGroup.Addon align="inline-end">
							<InputGroup.Button
								size="icon-xs"
								variant="ghost"
								onclick={() => onSearchChange('')}
								aria-label="Clear search"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
							</InputGroup.Button>
						</InputGroup.Addon>
					{/if}
				</InputGroup.Root>

				<div class="flex flex-wrap items-center justify-between gap-2 sm:justify-end">
					<ToggleGroup.Root
						type="single"
						variant="outline"
						size="sm"
						value={filterScope}
						onValueChange={(val) => {
							if (val === 'all' || val === 'mine' || val === 'public') {
								onFilterScopeChange(val);
							}
						}}
						aria-label="Filter campaigns"
					>
						<ToggleGroup.Item value="all">All</ToggleGroup.Item>
						<ToggleGroup.Item value="mine">Mine</ToggleGroup.Item>
						<ToggleGroup.Item value="public">Public</ToggleGroup.Item>
					</ToggleGroup.Root>

					{#if !authState.isAuthenticated}
						<Button variant="outline" size="sm" onclick={() => authState.openSheet('sign-in')}>
							<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Sign In</span>
						</Button>
					{:else}
						<Button
							variant={showCreateForm ? 'secondary' : 'default'}
							size="sm"
							onclick={onToggleCreateForm}
						>
							<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
							<span>New Campaign</span>
						</Button>
					{/if}
				</div>
			</div>
		</div>
	</Card.Content>
</Card.Root>
