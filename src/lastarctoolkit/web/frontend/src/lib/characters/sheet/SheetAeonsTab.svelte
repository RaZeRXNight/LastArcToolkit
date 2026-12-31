<script lang="ts">
	import { resolveAeonStatsForLevel } from '#lib/characters/features.js';
	import type {
		ActiveAeonState,
		AeonOption,
		ComputedCharacterSheet
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import { Cancel01Icon, FireIcon, Search01Icon, SparklesIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		sheet: ComputedCharacterSheet;
		availableAeons: AeonOption[];
		canEdit: boolean;
		onInspectAeon: (aeon: AeonOption | string) => void;
		onToggleBindAeon: (aeonName: string) => void;
		onSummonAeon: (aeon: AeonOption, deductMp: boolean) => void;
		onDismissAeon: () => void;
		onUpdateActiveAeon: (patch: Partial<ActiveAeonState>) => void;
	}

	let {
		sheet,
		availableAeons,
		canEdit,
		onInspectAeon,
		onToggleBindAeon,
		onSummonAeon,
		onDismissAeon,
		onUpdateActiveAeon
	}: Props = $props();

	let manageOpen = $state(false);
	let searchQuery = $state('');

	let effectiveSummonerLevel = $derived(
		sheet.spellbook.summoner_level && sheet.spellbook.summoner_level > 0
			? sheet.spellbook.summoner_level
			: Math.min(10, Math.max(1, sheet.level))
	);

	let mndMod = $derived(sheet.attribute_modifiers.mnd ?? 0);

	let boundAeonNames = $derived(sheet.spellbook.aeons ?? []);

	let resolvedBoundAeons = $derived.by(() => {
		return boundAeonNames.map((name) => {
			const matched = availableAeons.find(
				(a) => a.name.trim().toLowerCase() === name.trim().toLowerCase()
			);
			const option: AeonOption = matched ?? {
				id: 0,
				source_id: '',
				name,
				description: ''
			};
			return {
				option,
				stats: resolveAeonStatsForLevel(option, effectiveSummonerLevel, mndMod)
			};
		});
	});

	let activeAeon = $derived(sheet.play_state.active_aeon ?? null);

	let activeAeonDetail = $derived.by(() => {
		if (!activeAeon) return null;
		const matched = availableAeons.find(
			(a) => a.name.trim().toLowerCase() === activeAeon.name.trim().toLowerCase()
		);
		const option: AeonOption = matched ?? {
			id: 0,
			source_id: '',
			name: activeAeon.name,
			description: ''
		};
		return {
			option,
			stats: resolveAeonStatsForLevel(option, effectiveSummonerLevel, mndMod)
		};
	});

	let filteredCatalogAeons = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		return availableAeons.filter((a) => {
			if (!q) return true;
			return `${a.name} ${a.title ?? ''} ${a.affinity ?? ''} ${a.idol_name ?? ''} ${a.description ?? ''}`
				.toLowerCase()
				.includes(q);
		});
	});
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex flex-col gap-0.5">
				<Card.Title class="inline-flex items-center gap-2 font-serif text-xl font-bold">
					<HugeiconsIcon icon={FireIcon} strokeWidth={2} class="size-5 text-primary" />
					<span>Aeons &amp; Primals</span>
				</Card.Title>
				<Card.Description class="text-xs">
					{boundAeonNames.length} Bound {boundAeonNames.length === 1 ? 'Aeon' : 'Aeons'} · Scaling at
					Summoner Lv {effectiveSummonerLevel} · Duration {Math.max(1, 5 + mndMod)} turns
				</Card.Description>
			</div>

			{#if canEdit}
				<Button
					type="button"
					variant={manageOpen ? 'secondary' : 'outline'}
					size="xs"
					onclick={() => (manageOpen = !manageOpen)}
				>
					{manageOpen ? 'Done Managing' : 'Manage Pacts'}
				</Button>
			{/if}
		</div>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				<!-- Active Summoned Aeon Tracker -->
				{#if activeAeon && activeAeonDetail}
					{@const detail = activeAeonDetail}
					{@const hasKnownMaxHp = detail.stats.maxHp > 0}
					{@const hasKnownMaxMp = detail.stats.maxMp > 0}
					{@const maxHp = hasKnownMaxHp ? detail.stats.maxHp : null}
					{@const maxMp = hasKnownMaxMp ? detail.stats.maxMp : null}
					{@const hpPct = maxHp
						? Math.min(100, Math.round((activeAeon.hp_current / maxHp) * 100))
						: 100}
					{@const mpPct = maxMp
						? Math.min(100, Math.round((activeAeon.mp_current / maxMp) * 100))
						: 0}
					<div class="flex flex-col gap-3 rounded-xl border-2 border-primary/70 bg-primary/8 p-4">
						<div class="flex flex-wrap items-start justify-between gap-2">
							<div class="flex flex-col gap-0.5">
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge variant="default" class="gap-1 text-[10px]">
										<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
										Summoned
									</Badge>
									<button
										type="button"
										onclick={() => onInspectAeon(detail.option)}
										class="font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
									>
										{activeAeon.name}
									</button>
									{#if detail.option.affinity}
										<Badge variant="secondary" class="text-[10px]">{detail.option.affinity}</Badge>
									{/if}
								</div>
								{#if detail.stats.row}
									<p class="font-mono text-[11px] text-muted-foreground">
										Lv {detail.stats.effectiveLevel} · Atk {detail.stats.row.attack ?? '—'} · Dmg {detail
											.stats.row.damage ?? '—'} · Ref {detail.stats.row.ref ?? '—'} / Fort {detail
											.stats.row.fort ?? '—'} / Will {detail.stats.row.will ?? '—'} · DR {detail
											.stats.row.dr ?? '0'}
									</p>
								{/if}
							</div>

							{#if canEdit}
								<Button type="button" variant="destructive" size="xs" onclick={onDismissAeon}>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} data-icon="inline-start" />
									<span>Dismiss</span>
								</Button>
							{/if}
						</div>

						<!-- Live Aeon Vitals -->
						<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
							<!-- Aeon HP -->
							<div
								class="flex flex-col gap-1.5 rounded-lg border border-border/80 bg-card/85 p-2.5"
							>
								<div class="flex items-center justify-between gap-1">
									<span
										class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
									>
										Aeon HP
									</span>
									<span class="font-mono text-xs font-bold text-primary tabular-nums">
										{activeAeon.hp_current} / {maxHp ?? '—'}
									</span>
								</div>
								<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
									<div
										class="h-full rounded-full bg-primary transition-all"
										style:width={`${hpPct}%`}
									></div>
								</div>
								{#if canEdit}
									<div class="flex flex-wrap items-center gap-1 pt-0.5">
										{#each [-10, -5, -1, 1, 5, 10] as delta (delta)}
											<button
												type="button"
												onclick={() => {
													const rawNext = Math.max(0, activeAeon.hp_current + delta);
													onUpdateActiveAeon({
														hp_current: maxHp != null ? Math.min(maxHp, rawNext) : rawNext
													});
												}}
												class="rounded border border-border bg-muted/40 px-1.5 py-0.5 font-mono text-[10px] font-semibold hover:border-primary"
											>
												{delta > 0 ? `+${delta}` : delta}
											</button>
										{/each}
									</div>
								{/if}
							</div>

							<!-- Aeon MP -->
							<div
								class="flex flex-col gap-1.5 rounded-lg border border-border/80 bg-card/85 p-2.5"
							>
								<div class="flex items-center justify-between gap-1">
									<span
										class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
									>
										Aeon MP
									</span>
									<span
										class="font-mono text-xs font-bold text-teal-600 tabular-nums dark:text-teal-400"
									>
										{activeAeon.mp_current} / {maxMp ?? '—'}
									</span>
								</div>
								<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
									<div
										class="h-full rounded-full bg-teal-500 transition-all"
										style:width={`${mpPct}%`}
									></div>
								</div>
								{#if canEdit}
									<div class="flex flex-wrap items-center gap-1 pt-0.5">
										{#each [-10, -5, -1, 1, 5] as delta (delta)}
											<button
												type="button"
												onclick={() => {
													const rawNext = Math.max(0, activeAeon.mp_current + delta);
													onUpdateActiveAeon({
														mp_current: maxMp != null ? Math.min(maxMp, rawNext) : rawNext
													});
												}}
												class="rounded border border-border bg-muted/40 px-1.5 py-0.5 font-mono text-[10px] font-semibold hover:border-teal-500"
											>
												{delta > 0 ? `+${delta}` : delta}
											</button>
										{/each}
									</div>
								{/if}
							</div>

							<!-- Duration Tracker -->
							<div
								class="flex flex-col justify-between gap-1.5 rounded-lg border border-border/80 bg-card/85 p-2.5"
							>
								<div class="flex items-center justify-between gap-1">
									<span
										class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
									>
										Duration
									</span>
									<span class="font-mono text-xs font-bold text-foreground tabular-nums">
										{activeAeon.turns_remaining ?? detail.stats.durationTurns} turns
									</span>
								</div>
								{#if canEdit}
									<div class="flex items-center gap-1.5">
										<Button
											type="button"
											variant="outline"
											size="xs"
											class="flex-1 font-mono text-[11px]"
											disabled={(activeAeon.turns_remaining ?? 0) <= 0}
											onclick={() =>
												onUpdateActiveAeon({
													turns_remaining: Math.max(
														0,
														(activeAeon.turns_remaining ?? detail.stats.durationTurns) - 1
													)
												})}
										>
											-1 Turn
										</Button>
										<Button
											type="button"
											variant="outline"
											size="xs"
											class="flex-1 font-mono text-[11px]"
											onclick={() =>
												onUpdateActiveAeon({
													turns_remaining:
														(activeAeon.turns_remaining ?? detail.stats.durationTurns) + 1
												})}
										>
											+1 Turn
										</Button>
									</div>
								{/if}
							</div>
						</div>
					</div>
				{/if}

				<!-- Manage Bound Aeons Drawer -->
				{#if manageOpen && canEdit}
					<div class="flex flex-col gap-3 rounded-xl border border-primary/30 bg-muted/20 p-3.5">
						<div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
							<span class="text-xs font-bold text-foreground">
								Bind / Unbind Aeons ({availableAeons.length} in active sources)
							</span>
							<InputGroup.Root class="w-full sm:max-w-xs">
								<InputGroup.Addon align="inline-start">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</InputGroup.Addon>
								<InputGroup.Input
									type="search"
									placeholder="Search aeons..."
									bind:value={searchQuery}
								/>
							</InputGroup.Root>
						</div>

						{#if filteredCatalogAeons.length === 0}
							<p class="text-xs text-muted-foreground">No matching Aeons found.</p>
						{:else}
							<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
								{#each filteredCatalogAeons as aeon (aeon.id)}
									{@const isBound = boundAeonNames.some(
										(n) => n.toLowerCase() === aeon.name.toLowerCase()
									)}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-lg border p-2.5',
											isBound ? 'border-primary bg-primary/10' : 'border-border bg-background'
										)}
									>
										<div class="min-w-0">
											<div class="flex flex-wrap items-center gap-1">
												<button
													type="button"
													onclick={() => onInspectAeon(aeon)}
													class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
												>
													{aeon.name}
												</button>
												{#if aeon.affinity}
													<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
														{aeon.affinity}
													</Badge>
												{/if}
											</div>
											{#if aeon.idol_name}
												<p class="truncate text-[10px] text-muted-foreground">
													Idol: {aeon.idol_name}
												</p>
											{/if}
										</div>
										<Button
											type="button"
											variant={isBound ? 'default' : 'outline'}
											size="xs"
											onclick={() => onToggleBindAeon(aeon.name)}
										>
											{isBound ? 'Bound' : 'Bind'}
										</Button>
									</div>
								{/each}
							</div>
						{/if}
					</div>
				{/if}

				<!-- Bound Aeons Stat Cards -->
				{#if resolvedBoundAeons.length === 0}
					<div class="rounded-xl border border-dashed border-border p-8 text-center">
						<p class="text-sm font-semibold text-foreground">No Aeons bound yet</p>
						<p class="mt-1 text-xs text-muted-foreground">
							Use <strong>Manage Pacts</strong> above (or Step 9 of the Character Builder) to bind Primals
							and Special Summons for which this hero holds an idol.
						</p>
					</div>
				{:else}
					<div class="grid grid-cols-1 gap-3.5">
						{#each resolvedBoundAeons as item (item.option.name)}
							{@const aeon = item.option}
							{@const stats = item.stats}
							{@const isCurrentlySummoned =
								activeAeon?.name.toLowerCase() === aeon.name.toLowerCase()}
							{@const canAffordMp =
								stats.summonMpCost == null || sheet.play_state.mp_current >= stats.summonMpCost}
							{@const unlockedSpells = (aeon.spells ?? [])
								.filter((tier) => tier.level <= stats.effectiveLevel)
								.flatMap((tier) => tier.spells)}
							{@const unlockedTechnicks = (aeon.technicks ?? [])
								.filter((tier) => tier.level <= stats.effectiveLevel)
								.flatMap((tier) => tier.technicks)}
							<div
								class={cn(
									'flex flex-col gap-3 rounded-xl border p-4',
									isCurrentlySummoned
										? 'border-primary bg-primary/5'
										: 'border-border/80 bg-muted/20'
								)}
							>
								<div class="flex flex-wrap items-start justify-between gap-2">
									<div class="flex flex-col gap-0.5">
										<div class="flex flex-wrap items-center gap-1.5">
											<button
												type="button"
												onclick={() => onInspectAeon(aeon)}
												class="font-serif text-base font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
											>
												{aeon.name}
											</button>
											{#if aeon.title}
												<span class="text-xs text-muted-foreground italic">{aeon.title}</span>
											{/if}
											{#if aeon.affinity}
												<Badge variant="secondary" class="text-[10px]">{aeon.affinity}</Badge>
											{/if}
											{#if aeon.category === 'special_summon'}
												<Badge variant="outline" class="text-[10px]">Special Summon</Badge>
											{/if}
										</div>
										<div
											class="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground"
										>
											{#if aeon.idol_name}
												<span>Idol: <strong class="text-foreground">{aeon.idol_name}</strong></span>
											{/if}
											{#if aeon.summon_cost}
												<span
													>Cost: <strong class="font-mono text-foreground"
														>{aeon.summon_cost}</strong
													></span
												>
											{/if}
											{#if aeon.size || aeon.speed}
												<span>{[aeon.size, aeon.speed].filter(Boolean).join(' · ')}</span>
											{/if}
										</div>
									</div>

									{#if canEdit}
										<div class="flex flex-wrap items-center gap-1.5">
											{#if isCurrentlySummoned}
												<Button type="button" variant="outline" size="xs" onclick={onDismissAeon}>
													Dismiss
												</Button>
											{:else if stats.summonMpCost != null}
												<Button
													type="button"
													variant="default"
													size="xs"
													disabled={!canAffordMp}
													title={canAffordMp
														? `Summon ${aeon.name} and spend ${stats.summonMpCost} MP`
														: `Need ${stats.summonMpCost} MP (have ${sheet.play_state.mp_current} MP)`}
													onclick={() => onSummonAeon(aeon, true)}
												>
													Summon (-{stats.summonMpCost} MP)
												</Button>
												<Button
													type="button"
													variant="outline"
													size="xs"
													onclick={() => onSummonAeon(aeon, false)}
												>
													Summon (Free)
												</Button>
											{:else}
												<Button
													type="button"
													variant="default"
													size="xs"
													onclick={() => onSummonAeon(aeon, false)}
												>
													Summon
												</Button>
											{/if}
										</div>
									{/if}
								</div>

								{#if stats.row}
									<div
										class="grid grid-cols-2 gap-1.5 rounded-lg border border-border/70 bg-background/75 p-2.5 font-mono text-[11px] sm:grid-cols-4"
									>
										<div>
											<span class="text-muted-foreground">HP:</span>
											<strong class="text-foreground">{stats.row.hp ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">MP:</span>
											<strong class="text-foreground">{stats.row.mp ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">Atk:</span>
											<strong class="text-foreground">{stats.row.attack ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">Dmg:</span>
											<strong class="text-foreground">{stats.row.damage ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">Ref:</span>
											<strong class="text-foreground">{stats.row.ref ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">Fort:</span>
											<strong class="text-foreground">{stats.row.fort ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">Will:</span>
											<strong class="text-foreground">{stats.row.will ?? '—'}</strong>
										</div>
										<div>
											<span class="text-muted-foreground">DR:</span>
											<strong class="text-foreground">{stats.row.dr ?? '0'}</strong>
										</div>
									</div>
								{/if}

								{#if (aeon.abilities ?? []).length > 0}
									<Separator />
									<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
										{#each aeon.abilities ?? [] as ab (ab.name)}
											<div
												class="flex flex-col gap-0.5 rounded-lg border border-border/60 bg-background/60 p-2.5"
											>
												<div class="flex items-center gap-1.5">
													<span class="text-xs font-bold text-foreground">{ab.name}</span>
													{#if ab.is_ultimate}
														<Badge variant="default" class="h-4 px-1.5 text-[9px]">Ultimate</Badge>
													{/if}
												</div>
												{#if ab.description}
													<p class="text-[11px] leading-snug text-muted-foreground">
														{ab.description}
													</p>
												{/if}
											</div>
										{/each}
									</div>
								{/if}

								{#if unlockedSpells.length > 0 || unlockedTechnicks.length > 0}
									<div class="flex flex-wrap items-center gap-1.5 text-[11px]">
										{#if unlockedSpells.length > 0}
											<span class="font-semibold text-muted-foreground">Spells:</span>
											{#each unlockedSpells as sp, spIdx (`${aeon.name}-sp-${sp}-${spIdx}`)}
												<Badge variant="outline" class="h-4 px-1.5 text-[10px]">{sp}</Badge>
											{/each}
										{/if}
										{#if unlockedTechnicks.length > 0}
											<span class="font-semibold text-muted-foreground">Technicks:</span>
											{#each unlockedTechnicks as tk, tkIdx (`${aeon.name}-tk-${tk}-${tkIdx}`)}
												<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">{tk}</Badge>
											{/each}
										{/if}
									</div>
								{/if}
							</div>
						{/each}
					</div>
				{/if}
			</div>
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
