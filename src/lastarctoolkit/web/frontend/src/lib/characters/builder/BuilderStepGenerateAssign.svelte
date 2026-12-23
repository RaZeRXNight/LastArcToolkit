<script lang="ts">
	import type { CampaignRecord } from '#lib/campaigns/types.js';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		ATTRIBUTE_SUMMARY,
		POINT_BUY_BUDGET,
		POINT_BUY_COSTS,
		POINT_BUY_MAX_SCORE,
		POINT_BUY_MIN_SCORE,
		STANDARD_ARRAY,
		calculateAttributeModifier,
		formatSignedModifier
	} from '#lib/characters/calculator.js';
	import type {
		AttributeKey,
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import {
		DiceFaces05Icon,
		MinusSignIcon,
		PlusSignIcon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		step: 1 | 4;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		campaigns: CampaignRecord[];
		selectedCampaignId: string;
		customRollInputs: [number, number, number];
		onSelectCampaign: (campaignId: string) => void;
		onJumpToStep: (step: number) => void;
		onSetTotalLevel: (level: number) => void;
		onSetBuilderXp: (xp: number) => void;
		onSyncXpToLevel: () => void;
		onApplyLevelUp: () => void;
		onSelectMethod: (method: CharacterBuildData['attribute_method']) => void;
		onRoll2d6Pairs: (explicitRolls?: number[]) => void;
		onSetManualAttributeScore: (attr: AttributeKey, value: number) => void;
		onAdjustManualAttributeScore: (attr: AttributeKey, delta: number) => void;
		onResetManualAttributes: () => void;
		onSwapAttributeScores: (a: AttributeKey, b: AttributeKey) => void;
		onAdjustPointBuyScore: (attr: AttributeKey, delta: number) => void;
		onToggleMilestoneAttribute: (milestone: number, attr: AttributeKey) => void;
	}

	let {
		step,
		build,
		sheet,
		selectedRace,
		selectedClass,
		campaigns,
		selectedCampaignId,
		customRollInputs,
		onSelectCampaign,
		onJumpToStep,
		onSetTotalLevel,
		onSetBuilderXp,
		onSyncXpToLevel,
		onApplyLevelUp,
		onSelectMethod,
		onRoll2d6Pairs,
		onSetManualAttributeScore,
		onAdjustManualAttributeScore,
		onResetManualAttributes,
		onSwapAttributeScores,
		onAdjustPointBuyScore,
		onToggleMilestoneAttribute
	}: Props = $props();
</script>

{#if step === 1}
	<Card.Root class="rounded-2xl border-border/80">
		<Card.Header class="pb-3">
			<span class="font-mono text-[11px] font-semibold tracking-wider text-primary uppercase">
				Step 1 of 10
			</span>
			<Card.Title class="font-serif text-xl font-bold sm:text-2xl">
				Generate Attributes &amp; Character Level
			</Card.Title>
			<Card.Description class="text-xs leading-relaxed">
				Six attributes define your hero: Strength (Str), Vitality (Vit), Agility (Agi), Intelligence
				(Int), Mind (Mnd), and Charisma (Chr). Average scores are 10–11 (modifier 0).
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-5">
			<Field.FieldGroup class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<Field.Field>
					<Field.FieldLabel for="builder-char-level">Character Level (1–20)</Field.FieldLabel>
					<div class="flex flex-wrap items-center gap-2">
						<Button
							type="button"
							variant="outline"
							size="icon"
							class="size-10 sm:size-9"
							disabled={build.level <= 1}
							onclick={() => onSetTotalLevel(build.level - 1)}
							aria-label="Decrease level"
						>
							<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
						</Button>
						<Input
							id="builder-char-level"
							type="number"
							min="1"
							max="20"
							class="h-10 w-20 text-center font-mono font-bold sm:h-9"
							value={build.level}
							onchange={(e) =>
								onSetTotalLevel(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
						/>
						<Button
							type="button"
							variant="outline"
							size="icon"
							class="size-10 sm:size-9"
							disabled={build.level >= 20}
							onclick={() => onSetTotalLevel(build.level + 1)}
							aria-label="Increase level"
						>
							<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
						</Button>
						<span class="text-xs text-muted-foreground">
							{#if sheet.is_multiclass}
								{sheet.class_summary} ·
								<button
									type="button"
									onclick={() => onJumpToStep(3)}
									class="font-semibold text-primary hover:underline"
								>
									Edit split
								</button>
							{:else if build.level === 1}
								Standard 1st-level creation
							{:else}
								Lv {build.level} HP/MP, talents &amp; technicks
							{/if}
						</span>
					</div>
				</Field.Field>

				<Field.Field>
					<Field.FieldLabel for="builder-char-xp">Experience Points (XP)</Field.FieldLabel>
					<div class="flex flex-wrap items-center gap-2">
						<Input
							id="builder-char-xp"
							type="number"
							min="0"
							class="h-10 w-36 font-mono font-bold sm:h-9"
							value={sheet.progression.xp_current}
							onchange={(e) =>
								onSetBuilderXp(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
						/>
						{#if sheet.progression.can_level_up}
							<Button
								type="button"
								size="sm"
								class="min-h-10 bg-amber-500 font-semibold text-amber-950 hover:bg-amber-500/90 sm:min-h-9"
								onclick={onApplyLevelUp}
							>
								<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Level Up → Lv {sheet.progression.eligible_level}</span>
							</Button>
						{:else if sheet.progression.xp_current < sheet.progression.current_level_xp}
							<Button
								type="button"
								variant="outline"
								size="sm"
								class="min-h-10 sm:min-h-9"
								onclick={onSyncXpToLevel}
							>
								<span>
									Sync to Lv {build.level} ({sheet.progression.current_level_xp.toLocaleString()} XP)
								</span>
							</Button>
						{/if}
					</div>
					<span class="text-xs text-muted-foreground">
						{#if sheet.progression.is_max_level}
							Lv 20 max ({sheet.progression.current_level_xp.toLocaleString()} XP).
						{:else if sheet.progression.can_level_up}
							<strong class="text-amber-600 dark:text-amber-400">
								Surpassed Lv {sheet.progression.next_level} threshold ({sheet.progression.next_level_xp?.toLocaleString()}
								XP)!
							</strong>
						{:else}
							Next (Lv {sheet.progression.next_level}): {sheet.progression.next_level_xp?.toLocaleString()}
							XP ({sheet.progression.xp_to_next_level.toLocaleString()} remaining)
						{/if}
					</span>
				</Field.Field>

				{#if campaigns.length > 0}
					<Field.Field class="sm:col-span-2">
						<Field.FieldLabel for="builder-campaign-select">
							Campaign Assignment (Optional · Cloud Account)
						</Field.FieldLabel>
						<Select.Root
							type="single"
							value={selectedCampaignId}
							onValueChange={(v) => onSelectCampaign(v ?? '')}
						>
							<Select.Trigger id="builder-campaign-select" class="min-h-10 w-full sm:max-w-md">
								<span class="truncate">
									{campaigns.find((c) => c.campaign_id === selectedCampaignId)?.name ??
										'Standalone (Local / No Campaign)'}
								</span>
							</Select.Trigger>
							<Select.Content>
								<Select.Group>
									<Select.Item value="" label="Standalone (Local / No Campaign)">
										Standalone (Local / No Campaign)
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
				{/if}
			</Field.FieldGroup>

			<Separator />

			<!-- Generation Method Selector -->
			<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
				<button
					type="button"
					onclick={() => onSelectMethod('standard_array')}
					class={cn(
						'flex min-h-24 flex-col gap-1.5 rounded-2xl border p-3.5 text-left transition-colors',
						build.attribute_method === 'standard_array'
							? 'border-primary bg-primary/10 ring-1 ring-primary/50'
							: 'border-border bg-card hover:bg-muted/40'
					)}
				>
					<div class="flex items-center justify-between gap-2">
						<span class="font-bold text-foreground">Standard Array</span>
						<Badge variant="secondary" class="font-mono text-[10px]">Fast &amp; Balanced</Badge>
					</div>
					<p class="text-xs text-muted-foreground">
						Assign <strong class="font-mono text-foreground">16, 14, 12, 10, 10, 8</strong> to any attributes
						in Step 4.
					</p>
				</button>

				<button
					type="button"
					onclick={() => onSelectMethod('point_buy')}
					class={cn(
						'flex min-h-24 flex-col gap-1.5 rounded-2xl border p-3.5 text-left transition-colors',
						build.attribute_method === 'point_buy'
							? 'border-primary bg-primary/10 ring-1 ring-primary/50'
							: 'border-border bg-card hover:bg-muted/40'
					)}
				>
					<div class="flex items-center justify-between gap-2">
						<span class="font-bold text-foreground">Point Buy</span>
						<Badge variant="secondary" class="font-mono text-[10px]">35 Points</Badge>
					</div>
					<p class="text-xs text-muted-foreground">
						Start at <strong class="font-mono text-foreground">7</strong> with
						<strong class="font-mono text-foreground">35 pts</strong> (up to 18 before race).
					</p>
				</button>

				<button
					type="button"
					onclick={() => onSelectMethod('rolling')}
					class={cn(
						'flex min-h-24 flex-col gap-1.5 rounded-2xl border p-3.5 text-left transition-colors',
						build.attribute_method === 'rolling'
							? 'border-primary bg-primary/10 ring-1 ring-primary/50'
							: 'border-border bg-card hover:bg-muted/40'
					)}
				>
					<div class="flex items-center justify-between gap-2">
						<span class="font-bold text-foreground">Rolling (2d6 Pairs)</span>
						<Badge variant="secondary" class="font-mono text-[10px]">2d6 × 3</Badge>
					</div>
					<p class="text-xs text-muted-foreground">
						Roll <strong class="font-mono text-foreground">2d6</strong> three times; each roll
						<code class="font-mono">b</code> yields <code class="font-mono">b+6</code> and
						<code class="font-mono">19-b</code>.
					</p>
				</button>

				<button
					type="button"
					onclick={() => onSelectMethod('manual')}
					class={cn(
						'flex min-h-24 flex-col gap-1.5 rounded-2xl border p-3.5 text-left transition-colors',
						build.attribute_method === 'manual'
							? 'border-primary bg-primary/10 ring-1 ring-primary/50'
							: 'border-border bg-card hover:bg-muted/40'
					)}
				>
					<div class="flex items-center justify-between gap-2">
						<span class="font-bold text-foreground">Manual Entry</span>
						<Badge variant="secondary" class="font-mono text-[10px]">Custom</Badge>
					</div>
					<p class="text-xs text-muted-foreground">
						Directly enter base scores (1–30) for table rolls or imported heroes.
					</p>
				</button>
			</div>

			<!-- Method Details -->
			{#if build.attribute_method === 'standard_array'}
				<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<span class="text-sm font-bold">Standard Array Pool</span>
						<span class="text-xs text-muted-foreground">Assign in Step 4</span>
					</div>
					<div class="grid grid-cols-3 gap-2 sm:grid-cols-6">
						{#each STANDARD_ARRAY as val, idx (`sa-${idx}`)}
							<div
								class="flex flex-col items-center justify-center rounded-xl border border-primary/40 bg-background py-2.5 font-mono"
							>
								<span class="text-base font-bold text-foreground">{val}</span>
								<span class="text-[10px] text-muted-foreground">
									{formatSignedModifier(calculateAttributeModifier(val))}
								</span>
							</div>
						{/each}
					</div>
				</div>
			{:else if build.attribute_method === 'point_buy'}
				{@const pb = sheet.attribute_generation.point_buy}
				<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<span class="text-sm font-bold">Point Buy Cost Chart (Start at 7)</span>
						<Badge variant={pb.remaining >= 0 ? 'default' : 'destructive'} class="font-mono">
							{pb.spent} / {POINT_BUY_BUDGET} Spent ({pb.remaining} Left)
						</Badge>
					</div>
					<div class="grid grid-cols-3 gap-1.5 sm:grid-cols-6">
						{#each Object.entries(POINT_BUY_COSTS) as [scoreStr, costVal] (scoreStr)}
							<div
								class="flex flex-col items-center rounded-lg border border-border/60 bg-background px-2 py-1.5 font-mono text-xs"
							>
								<span class="font-bold text-foreground">{scoreStr}</span>
								<span class="text-[10px] text-muted-foreground">{costVal} pt</span>
							</div>
						{/each}
					</div>
				</div>
			{:else if build.attribute_method === 'rolling'}
				<div class="flex flex-col gap-3.5 rounded-2xl border border-border bg-muted/25 p-4">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<div class="flex flex-col">
							<span class="text-sm font-bold">Balanced 2d6 Pair Roller</span>
							<span class="text-xs text-muted-foreground">
								Roll 2d6 × 3 or enter your physical table rolls (2–12).
							</span>
						</div>
						<Button
							type="button"
							variant="default"
							size="sm"
							class="min-h-10 sm:min-h-9"
							onclick={() => onRoll2d6Pairs()}
						>
							<HugeiconsIcon icon={DiceFaces05Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Roll 2d6 × 3</span>
						</Button>
					</div>

					<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
						{#each build.rolled_pairs as pair, idx (`pair-${idx}`)}
							<div class="flex flex-col gap-2 rounded-xl border border-border bg-background p-3">
								<div class="flex items-center justify-between">
									<span class="text-xs font-bold text-muted-foreground uppercase">
										Roll #{idx + 1}
									</span>
									<Input
										type="number"
										min="2"
										max="12"
										value={customRollInputs[idx]}
										oninput={(e) => {
											const v = Number.parseInt((e.currentTarget as HTMLInputElement).value, 10);
											if (v >= 2 && v <= 12) {
												const next = [...customRollInputs] as [number, number, number];
												next[idx] = v;
												onRoll2d6Pairs(next);
											}
										}}
										class="h-9 w-16 text-center font-mono text-xs font-bold"
										aria-label={`Base 2d6 roll ${idx + 1}`}
									/>
								</div>
								<div class="grid grid-cols-2 gap-2 pt-1 font-mono">
									<div class="flex flex-col items-center rounded-lg bg-muted/50 p-2">
										<span class="text-[10px] text-muted-foreground">{pair.base}+6</span>
										<span class="text-base font-bold text-foreground">{pair.first}</span>
									</div>
									<div class="flex flex-col items-center rounded-lg bg-muted/50 p-2">
										<span class="text-[10px] text-muted-foreground">19-{pair.base}</span>
										<span class="text-base font-bold text-foreground">{pair.second}</span>
									</div>
								</div>
							</div>
						{/each}
					</div>
				</div>
			{:else if build.attribute_method === 'manual'}
				<div class="flex flex-col gap-3.5 rounded-2xl border border-border bg-muted/25 p-4">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<span class="text-sm font-bold">Manual Base Attribute Allocation</span>
						<Button
							type="button"
							variant="outline"
							size="sm"
							class="min-h-10 sm:min-h-9"
							onclick={onResetManualAttributes}
						>
							<span>Reset All to 10</span>
						</Button>
					</div>

					<div class="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
						{#each ATTRIBUTES as attrKey (attrKey)}
							{@const baseVal = build.base_attributes[attrKey]}
							<div
								class="flex flex-col items-center gap-2 rounded-xl border border-border bg-background p-3"
							>
								<span class="font-mono text-xs font-bold text-primary">
									{ATTRIBUTE_ABBR[attrKey]}
								</span>
								<div class="flex items-center gap-1.5">
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-9 sm:size-8"
										disabled={baseVal <= 1}
										onclick={() => onAdjustManualAttributeScore(attrKey, -1)}
										aria-label={`Decrease base ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
									</Button>
									<Input
										type="number"
										min="1"
										max="30"
										value={baseVal}
										oninput={(e) => {
											const v = Number.parseInt((e.currentTarget as HTMLInputElement).value, 10);
											if (!Number.isNaN(v)) onSetManualAttributeScore(attrKey, v);
										}}
										class="h-9 w-14 px-1 text-center font-mono text-xs font-bold sm:h-8"
										aria-label={`Base ${ATTRIBUTE_NAMES[attrKey]} score`}
									/>
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-9 sm:size-8"
										disabled={baseVal >= 30}
										onclick={() => onAdjustManualAttributeScore(attrKey, 1)}
										aria-label={`Increase base ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
									</Button>
								</div>
								<span class="font-mono text-[11px] text-muted-foreground">
									Mod {formatSignedModifier(calculateAttributeModifier(baseVal))}
								</span>
							</div>
						{/each}
					</div>
				</div>
			{/if}

			<div class="rounded-xl border border-border/70 bg-card/50 p-3.5">
				<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
					Attribute Modifiers Reference
				</span>
				<div class="mt-2 grid grid-cols-3 gap-1.5 font-mono text-xs sm:grid-cols-6">
					{#each [{ s: '1', m: '-5' }, { s: '2–3', m: '-4' }, { s: '4–5', m: '-3' }, { s: '6–7', m: '-2' }, { s: '8–9', m: '-1' }, { s: '10–11', m: '0' }, { s: '12–13', m: '+1' }, { s: '14–15', m: '+2' }, { s: '16–17', m: '+3' }, { s: '18–19', m: '+4' }, { s: '20–21', m: '+5' }, { s: '22–23', m: '+6' }] as row (row.s)}
						<div class="flex items-center justify-between rounded-md bg-muted/40 px-2 py-1">
							<span class="text-muted-foreground">{row.s}</span>
							<span class="font-bold text-foreground">{row.m}</span>
						</div>
					{/each}
				</div>
			</div>
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root class="rounded-2xl border-border/80">
		<Card.Header class="pb-3">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex flex-col gap-0.5">
					<span class="font-mono text-[11px] font-semibold tracking-wider text-primary uppercase">
						Step 4 of 10
					</span>
					<Card.Title class="font-serif text-xl font-bold sm:text-2xl">
						Assign Attributes
					</Card.Title>
				</div>
				<div class="flex items-center gap-2">
					<Badge variant="secondary">
						{build.attribute_method === 'standard_array'
							? 'Standard Array'
							: build.attribute_method === 'point_buy'
								? 'Point Buy (35 pts)'
								: build.attribute_method === 'manual'
									? 'Manual Entry'
									: 'Rolling (2d6 Pairs)'}
					</Badge>
					{#if build.attribute_method === 'point_buy'}
						{@const pb = sheet.attribute_generation.point_buy}
						<Badge variant={pb.remaining >= 0 ? 'default' : 'destructive'} class="font-mono">
							{pb.remaining} pts left
						</Badge>
					{/if}
				</div>
			</div>
			<Card.Description class="text-xs leading-relaxed">
				Allocate base scores for your {selectedRace?.name ?? ''}
				{selectedClass?.name ?? ''} hero. Racial adjustments and level milestones (Lv 4, 8, 12, 16, 20)
				apply automatically up to racial caps.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-5">
			<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				{#each ATTRIBUTES as attrKey (attrKey)}
					{@const detail = sheet.attributes_detail[attrKey]}
					<div
						class="flex flex-col justify-between gap-3 rounded-2xl border border-border bg-card p-3.5"
					>
						<div class="flex items-start justify-between gap-2">
							<div class="flex flex-col">
								<div class="flex items-center gap-2">
									<span class="font-mono text-sm font-bold text-primary">
										{ATTRIBUTE_ABBR[attrKey]}
									</span>
									<span class="font-bold text-foreground">{ATTRIBUTE_NAMES[attrKey]}</span>
								</div>
								<span class="text-xs text-muted-foreground">{ATTRIBUTE_SUMMARY[attrKey]}</span>
							</div>

							<div class="flex flex-col items-end">
								<div class="flex items-center gap-1.5 font-mono">
									<span class="text-2xl font-bold text-foreground">{detail.final}</span>
									<Badge variant="default" class="font-mono text-xs">
										{formatSignedModifier(detail.modifier)}
									</Badge>
								</div>
								<span class="font-mono text-[10px] text-muted-foreground">Cap {detail.cap}</span>
							</div>
						</div>

						<Separator />

						<div class="flex flex-wrap items-center justify-between gap-2">
							{#if build.attribute_method === 'point_buy'}
								<div class="flex items-center gap-2">
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-10 sm:size-8"
										disabled={detail.base <= POINT_BUY_MIN_SCORE}
										onclick={() => onAdjustPointBuyScore(attrKey, -1)}
										aria-label={`Decrease ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
									</Button>
									<span class="w-14 text-center font-mono text-sm font-bold">
										{detail.base}
									</span>
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-10 sm:size-8"
										disabled={detail.base >= POINT_BUY_MAX_SCORE}
										onclick={() => onAdjustPointBuyScore(attrKey, 1)}
										aria-label={`Increase ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
									</Button>
									<span class="font-mono text-xs text-muted-foreground">
										({POINT_BUY_COSTS[detail.base] ?? 0} pts)
									</span>
								</div>
							{:else if build.attribute_method === 'manual'}
								<div class="flex items-center gap-1.5">
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-10 sm:size-8"
										disabled={detail.base <= 1}
										onclick={() => onAdjustManualAttributeScore(attrKey, -1)}
										aria-label={`Decrease ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
									</Button>
									<Input
										type="number"
										min="1"
										max="30"
										value={detail.base}
										oninput={(e) => {
											const v = Number.parseInt((e.currentTarget as HTMLInputElement).value, 10);
											if (!Number.isNaN(v)) onSetManualAttributeScore(attrKey, v);
										}}
										class="h-10 w-16 px-1.5 text-center font-mono text-xs font-bold sm:h-8"
										aria-label={`Manual base ${ATTRIBUTE_NAMES[attrKey]}`}
									/>
									<Button
										type="button"
										variant="outline"
										size="icon"
										class="size-10 sm:size-8"
										disabled={detail.base >= 30}
										onclick={() => onAdjustManualAttributeScore(attrKey, 1)}
										aria-label={`Increase ${ATTRIBUTE_NAMES[attrKey]}`}
									>
										<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
									</Button>
								</div>
							{:else}
								<div class="flex items-center gap-2">
									<span class="font-mono text-xs font-semibold">Base {detail.base}</span>
									<Select.Root
										type="single"
										value=""
										onValueChange={(targetAttr) => {
											if (targetAttr) onSwapAttributeScores(attrKey, targetAttr as AttributeKey);
										}}
									>
										<Select.Trigger class="min-h-10 w-36 text-xs sm:min-h-8">
											<span>Swap with...</span>
										</Select.Trigger>
										<Select.Content>
											<Select.Group>
												{#each ATTRIBUTES.filter((a) => a !== attrKey) as otherAttr (otherAttr)}
													<Select.Item
														value={otherAttr}
														label={`${ATTRIBUTE_ABBR[otherAttr]} (${build.base_attributes[otherAttr]})`}
													>
														Swap with {ATTRIBUTE_ABBR[otherAttr]} ({build.base_attributes[
															otherAttr
														]})
													</Select.Item>
												{/each}
											</Select.Group>
										</Select.Content>
									</Select.Root>
								</div>
							{/if}

							<div class="flex items-center gap-1.5 font-mono text-xs">
								{#if detail.racial !== 0}
									<Badge variant="secondary">
										Race {formatSignedModifier(detail.racial)}
									</Badge>
								{/if}
								{#if detail.level_increase > 0}
									<Badge variant="outline">Lv +{detail.level_increase}</Badge>
								{/if}
							</div>
						</div>
					</div>
				{/each}
			</div>

			{#if sheet.attribute_generation.milestones_reached.length > 0}
				<div class="flex flex-col gap-3 rounded-2xl border border-border bg-muted/25 p-4">
					<div class="flex flex-col gap-0.5">
						<span class="text-sm font-bold text-foreground">
							Milestone Increases (Levels 4, 8, 12, 16, 20)
						</span>
						<span class="text-xs text-muted-foreground">
							Pick two different attributes to increase by +1 at each reached milestone.
						</span>
					</div>

					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						{#each sheet.attribute_generation.milestones_reached as milestone (milestone)}
							{@const picks =
								sheet.attribute_generation.milestone_selections[String(milestone)] ?? []}
							<div class="flex flex-col gap-2 rounded-xl border border-border bg-background p-3">
								<div class="flex items-center justify-between">
									<span class="font-mono text-xs font-bold">Level {milestone} (+1 × 2)</span>
									<Badge
										variant={picks.length === 2 ? 'default' : 'outline'}
										class="font-mono text-[10px]"
									>
										{picks.length}/2
									</Badge>
								</div>
								<div class="grid grid-cols-3 gap-1.5">
									{#each ATTRIBUTES as attrKey (attrKey)}
										{@const isPicked = picks.includes(attrKey)}
										<Button
											type="button"
											variant={isPicked ? 'default' : 'outline'}
											size="sm"
											class="min-h-10 font-mono text-xs sm:min-h-8"
											onclick={() => onToggleMilestoneAttribute(milestone, attrKey)}
										>
											{ATTRIBUTE_ABBR[attrKey]}{isPicked ? ' +1' : ''}
										</Button>
									{/each}
								</div>
							</div>
						{/each}
					</div>
				</div>
			{/if}
		</Card.Content>
	</Card.Root>
{/if}
