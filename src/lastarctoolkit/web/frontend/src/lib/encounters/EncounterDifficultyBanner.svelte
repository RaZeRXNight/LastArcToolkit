<script lang="ts">
	import type { CampaignRecord } from '#lib/campaigns/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { cn } from '#lib/utils.js';
	import {
		Alert02Icon,
		CheckmarkCircle02Icon,
		MinusSignIcon,
		PlusSignIcon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { DIFFICULTY_META } from '#lib/constants.js';
	import { type EncounterDifficulty } from './types.js';

	interface Props {
		campaigns: CampaignRecord[];
		selectedCampaignId: string | null;
		playerCount: number;
		partyLevel: number;
		playerLevels: number[];
		customLevelsMode: boolean;
		difficulty: EncounterDifficulty;
		onSelectCampaign: (campaignId: string | null) => void;
		onChangePartySize: (count: number) => void;
		onChangeUniformLevel: (level: number) => void;
		onChangeIndividualLevel: (index: number, level: number) => void;
		onToggleCustomLevels: (enabled: boolean) => void;
	}

	let {
		campaigns,
		selectedCampaignId,
		playerCount,
		partyLevel,
		playerLevels,
		customLevelsMode,
		difficulty,
		onSelectCampaign,
		onChangePartySize,
		onChangeUniformLevel,
		onChangeIndividualLevel,
		onToggleCustomLevels
	}: Props = $props();

	let diffMeta = $derived(DIFFICULTY_META[difficulty.difficulty]);

	let selectedCampaign = $derived(
		campaigns.find((c) => c.campaign_id === selectedCampaignId) ?? null
	);

	let gaugePercent = $derived.by(() => {
		const maxScore = Math.max(1, difficulty.max_balanced_score * 1.25);
		const pct = (difficulty.encounter_score / maxScore) * 100;
		return Math.max(0, Math.min(100, Math.round(pct)));
	});
</script>

<Card.Root class="py-4">
	<Card.Content class="flex flex-col gap-4 px-4 py-0">
		<!-- Top Row: Party & Campaign Controls + Difficulty Summary -->
		<div class="grid grid-cols-1 gap-4 lg:grid-cols-12">
			<!-- Party Configuration (Left 5 cols) -->
			<div class="flex flex-col gap-3 lg:col-span-5">
				<div class="flex items-center justify-between gap-2">
					<div class="flex items-center gap-2">
						<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-4 text-primary" />
						<h2 class="text-sm font-bold tracking-tight uppercase">Party Configuration</h2>
					</div>
					<Button variant="ghost" size="xs" onclick={() => onToggleCustomLevels(!customLevelsMode)}>
						{customLevelsMode ? 'Uniform Level' : 'Individual Levels'}
					</Button>
				</div>

				<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-3">
					<!-- Campaign Binding -->
					<Field.Field class="sm:col-span-1">
						<Field.FieldLabel for="builder-campaign-select">Campaign</Field.FieldLabel>
						<Select.Root
							type="single"
							value={selectedCampaignId ?? '__standalone__'}
							onValueChange={(val) =>
								onSelectCampaign(!val || val === '__standalone__' ? null : val)}
						>
							<Select.Trigger id="builder-campaign-select" class="w-full" aria-label="Campaign">
								<span class="truncate">
									{selectedCampaign ? selectedCampaign.name : 'Standalone Party'}
								</span>
							</Select.Trigger>
							<Select.Content>
								<Select.Group>
									<Select.Item value="__standalone__" label="Standalone Party">
										Standalone Party
									</Select.Item>
									{#each campaigns as camp (camp.campaign_id)}
										<Select.Item value={camp.campaign_id} label={camp.name}>
											{camp.name}
										</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<!-- Party Size (1..10) -->
					<Field.Field>
						<Field.FieldLabel for="builder-party-size">Players</Field.FieldLabel>
						<div class="flex items-center gap-1">
							<Button
								variant="outline"
								size="icon-sm"
								disabled={playerCount <= 1}
								onclick={() => onChangePartySize(Math.max(1, playerCount - 1))}
								aria-label="Decrease player count"
							>
								<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
							</Button>
							<Input
								id="builder-party-size"
								type="number"
								min="1"
								max="12"
								class="text-center font-mono"
								value={String(playerCount)}
								oninput={(e) => {
									const v = Number.parseInt(e.currentTarget.value, 10);
									if (Number.isFinite(v) && v >= 1 && v <= 12) onChangePartySize(v);
								}}
							/>
							<Button
								variant="outline"
								size="icon-sm"
								disabled={playerCount >= 12}
								onclick={() => onChangePartySize(Math.min(12, playerCount + 1))}
								aria-label="Increase player count"
							>
								<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
							</Button>
						</div>
					</Field.Field>

					<!-- Uniform Party Level (1..20) -->
					<Field.Field>
						<Field.FieldLabel for="builder-party-level">Party Level</Field.FieldLabel>
						<div class="flex items-center gap-1">
							<Button
								variant="outline"
								size="icon-sm"
								disabled={customLevelsMode || partyLevel <= 1}
								onclick={() => onChangeUniformLevel(Math.max(1, partyLevel - 1))}
								aria-label="Decrease party level"
							>
								<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
							</Button>
							<Input
								id="builder-party-level"
								type="number"
								min="1"
								max="25"
								disabled={customLevelsMode}
								class="text-center font-mono"
								value={String(partyLevel)}
								oninput={(e) => {
									const v = Number.parseInt(e.currentTarget.value, 10);
									if (Number.isFinite(v) && v >= 1 && v <= 25) onChangeUniformLevel(v);
								}}
							/>
							<Button
								variant="outline"
								size="icon-sm"
								disabled={customLevelsMode || partyLevel >= 25}
								onclick={() => onChangeUniformLevel(Math.min(25, partyLevel + 1))}
								aria-label="Increase party level"
							>
								<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
							</Button>
						</div>
					</Field.Field>
				</Field.FieldGroup>

				{#if customLevelsMode}
					<div class="flex flex-wrap items-center gap-2 pt-1">
						<span class="text-xs text-muted-foreground">Player Levels:</span>
						{#each playerLevels as lvl, idx (idx)}
							<div class="flex items-center gap-1">
								<span class="text-[11px] font-medium text-muted-foreground">P{idx + 1}</span>
								<Input
									type="number"
									min="1"
									max="25"
									class="h-7 w-14 px-1.5 text-center font-mono text-xs"
									value={String(lvl)}
									aria-label={`Player ${idx + 1} level`}
									oninput={(e) => {
										const v = Number.parseInt(e.currentTarget.value, 10);
										if (Number.isFinite(v) && v >= 1 && v <= 25) {
											onChangeIndividualLevel(idx, v);
										}
									}}
								/>
							</div>
						{/each}
					</div>
				{/if}
			</div>

			<!-- Last Arc Difficulty & Budget Readout (Right 7 cols) -->
			<div
				class="flex flex-col justify-between gap-3 rounded-xl border border-border bg-muted/30 p-3.5 lg:col-span-7"
			>
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div class="flex flex-wrap items-center gap-2">
						<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
							Encounter Rating:
						</span>
						<Badge variant={diffMeta.badgeVariant} class="text-xs font-bold uppercase">
							{diffMeta.label}
						</Badge>
						{#if difficulty.total_monsters > 0}
							{#if difficulty.is_balanced}
								<Badge variant="outline" class="gap-1">
									<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
									<span>Balanced (Score &le; APL + 3)</span>
								</Badge>
							{:else}
								<Badge variant="destructive" class="gap-1">
									<HugeiconsIcon icon={Alert02Icon} strokeWidth={2} />
									<span>Exceeds Balance Cap</span>
								</Badge>
							{/if}
						{/if}
					</div>
					<span class="text-xs text-muted-foreground">{diffMeta.description}</span>
				</div>

				<!-- 5 Key Stat Pills -->
				<div class="grid grid-cols-2 gap-2 sm:grid-cols-5">
					<div class="flex flex-col rounded-lg border border-border bg-background/70 px-2.5 py-1.5">
						<span class="text-[10px] font-semibold text-muted-foreground uppercase">
							Effective APL
						</span>
						<div class="flex items-baseline gap-1">
							<span class="font-mono text-base font-bold">{difficulty.effective_apl}</span>
							{#if difficulty.party_size_adjustment !== 0}
								<span class="font-mono text-[11px] text-muted-foreground">
									({difficulty.average_party_level}{difficulty.party_size_adjustment > 0
										? `+${difficulty.party_size_adjustment}`
										: difficulty.party_size_adjustment})
								</span>
							{/if}
						</div>
					</div>

					<div class="flex flex-col rounded-lg border border-border bg-background/70 px-2.5 py-1.5">
						<span class="text-[10px] font-semibold text-muted-foreground uppercase">
							Score (CR / 3)
						</span>
						<div class="flex items-baseline gap-1">
							<span class="font-mono text-base font-bold">{difficulty.encounter_score}</span>
							<span class="font-mono text-[11px] text-muted-foreground">
								/ {difficulty.max_balanced_score} max
							</span>
						</div>
					</div>

					<div class="flex flex-col rounded-lg border border-border bg-background/70 px-2.5 py-1.5">
						<span class="text-[10px] font-semibold text-muted-foreground uppercase">Total CR</span>
						<span class="font-mono text-base font-bold">{difficulty.total_cr}</span>
					</div>

					<div class="flex flex-col rounded-lg border border-border bg-background/70 px-2.5 py-1.5">
						<span class="text-[10px] font-semibold text-muted-foreground uppercase">Total XP</span>
						<span class="font-mono text-base font-bold">
							{difficulty.total_xp.toLocaleString()}
						</span>
					</div>

					<div
						class="col-span-2 flex flex-col rounded-lg border border-border bg-background/70 px-2.5 py-1.5 sm:col-span-1"
					>
						<span class="text-[10px] font-semibold text-muted-foreground uppercase">
							XP / Player
						</span>
						<span class="font-mono text-base font-bold">
							{difficulty.xp_per_player.toLocaleString()}
						</span>
					</div>
				</div>

				<!-- Visual Threshold Bar & Tier Budgets -->
				<div class="flex flex-col gap-1.5">
					<div class="h-2 w-full overflow-hidden rounded-full bg-muted">
						<div
							class={cn(
								'h-full transition-all duration-200',
								difficulty.difficulty === 'deadly' ? 'bg-destructive' : 'bg-primary'
							)}
							style:width={`${gaugePercent}%`}
						></div>
					</div>
					<div
						class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground"
					>
						<span>
							Easy: <strong class="font-mono text-foreground"
								>{difficulty.cr_thresholds.easy} CR</strong
							>
							({difficulty.thresholds.easy.toLocaleString()} XP)
						</span>
						<span>
							Moderate: <strong class="font-mono text-foreground"
								>{difficulty.cr_thresholds.moderate} CR</strong
							>
							({difficulty.thresholds.moderate.toLocaleString()} XP)
						</span>
						<span>
							Hard: <strong class="font-mono text-foreground"
								>{difficulty.cr_thresholds.hard} CR</strong
							>
							({difficulty.thresholds.hard.toLocaleString()} XP)
						</span>
						<span>
							Cap (APL+3): <strong class="font-mono text-foreground"
								>{difficulty.cr_thresholds.deadly} CR</strong
							>
							({difficulty.thresholds.deadly.toLocaleString()} XP)
						</span>
					</div>
				</div>
			</div>
		</div>

		<!-- Warnings Row -->
		{#if difficulty.warnings.length > 0}
			<Alert.Root variant="destructive" class="py-2.5">
				<HugeiconsIcon icon={Alert02Icon} strokeWidth={2} />
				<Alert.Title class="text-xs font-bold">Tactical Balance Advisory</Alert.Title>
				<Alert.Description class="text-xs">
					{difficulty.warnings.join(' ')}
				</Alert.Description>
			</Alert.Root>
		{/if}
	</Card.Content>
</Card.Root>
