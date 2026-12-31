<script lang="ts">
	import type { MagickOption, PerformanceOption } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { hasLearnedEntry } from '#lib/shared/scrollLinks.js';
	import { cn } from '#lib/utils.js';
	import {
		Cancel01Icon,
		MagicWand01Icon,
		MusicNote01Icon,
		PlusSignIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		resolvedSpells: MagickOption[];
		resolvedPerformances: PerformanceOption[];
		maxSpellsKnown?: number;
		maxPerformancesKnown?: number;
		mpCurrent?: number;
		canEdit?: boolean;
		availableSpells?: MagickOption[];
		availablePerformances?: PerformanceOption[];
		onInspectMagick: (spell: MagickOption) => void;
		onInspectPerformance: (perf: PerformanceOption) => void;
		onLearnSpell?: (name: string) => void;
		onLearnPerformance?: (name: string) => void;
		onSpendMp?: (label: string, mpCost: number) => void;
	}

	let {
		resolvedSpells,
		resolvedPerformances,
		maxSpellsKnown = 0,
		maxPerformancesKnown = 0,
		mpCurrent = 0,
		canEdit = false,
		availableSpells = [],
		availablePerformances = [],
		onInspectMagick,
		onInspectPerformance,
		onLearnSpell,
		onLearnPerformance,
		onSpendMp
	}: Props = $props();

	let learnBrowserOpen = $state(false);
	let learnBrowserKind = $state<'magick' | 'performances'>('magick');
	let learnSearch = $state('');

	let knownSpellNames = $derived(resolvedSpells.map((s) => s.name));
	let knownPerformanceNames = $derived(resolvedPerformances.map((p) => p.name));

	let canOpenLearnBrowser = $derived(
		canEdit &&
			Boolean(onLearnSpell || onLearnPerformance) &&
			(availableSpells.length > 0 || availablePerformances.length > 0)
	);

	let spellsOverLimit = $derived(resolvedSpells.length > maxSpellsKnown);
	let perfsOverLimit = $derived(resolvedPerformances.length > maxPerformancesKnown);

	let filteredAvailableSpells = $derived.by(() => {
		const q = learnSearch.trim().toLowerCase();
		return availableSpells.filter((m) => {
			if (!q) return true;
			return `${m.name} ${m.school ?? ''} ${m.description ?? ''}`.toLowerCase().includes(q);
		});
	});

	let filteredAvailablePerformances = $derived.by(() => {
		const q = learnSearch.trim().toLowerCase();
		return availablePerformances.filter((p) => {
			if (!q) return true;
			return `${p.name} ${p.description ?? ''} ${p.check ?? ''}`.toLowerCase().includes(q);
		});
	});
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
			<div class="min-w-0">
				<div class="flex flex-wrap items-center gap-2">
					<Card.Title class="font-serif text-xl font-bold">Magick &amp; Performances</Card.Title>
					{#if spellsOverLimit}
						<Badge variant="destructive" class="font-mono text-[10px]">
							Spells {resolvedSpells.length}/{maxSpellsKnown}
						</Badge>
					{/if}
					{#if perfsOverLimit}
						<Badge variant="destructive" class="font-mono text-[10px]">
							Performances {resolvedPerformances.length}/{maxPerformancesKnown}
						</Badge>
					{/if}
				</div>
				<Card.Description class="font-mono text-xs tabular-nums">
					{resolvedSpells.length}{maxSpellsKnown > 0 ? ` / ${maxSpellsKnown}` : ''} Learned Spells ·
					{resolvedPerformances.length}{maxPerformancesKnown > 0
						? ` / ${maxPerformancesKnown}`
						: ''} Bardic Performances
				</Card.Description>
			</div>

			{#if canOpenLearnBrowser}
				<Button
					type="button"
					variant={learnBrowserOpen ? 'secondary' : 'outline'}
					size="sm"
					onclick={() => {
						learnBrowserOpen = !learnBrowserOpen;
					}}
				>
					<HugeiconsIcon
						icon={learnBrowserOpen ? Cancel01Icon : PlusSignIcon}
						strokeWidth={2}
						data-icon="inline-start"
					/>
					<span>{learnBrowserOpen ? 'Close Catalog' : 'Learn Spell / Performance'}</span>
				</Button>
			{/if}
		</div>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				{#if learnBrowserOpen && canOpenLearnBrowser}
					<div class="flex flex-col gap-3 rounded-xl border border-primary/35 bg-muted/20 p-3.5">
						<div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
							<div
								role="group"
								aria-label="Browse learnable spells or performances"
								class="flex items-center gap-1 rounded-full border border-border bg-background/80 p-0.5"
							>
								<button
									type="button"
									aria-pressed={learnBrowserKind === 'magick'}
									onclick={() => (learnBrowserKind = 'magick')}
									class={cn(
										'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors',
										learnBrowserKind === 'magick'
											? 'bg-primary text-primary-foreground'
											: 'text-muted-foreground hover:text-foreground'
									)}
								>
									<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-3.5" />
									<span>Magick ({availableSpells.length})</span>
								</button>
								<button
									type="button"
									aria-pressed={learnBrowserKind === 'performances'}
									onclick={() => (learnBrowserKind = 'performances')}
									class={cn(
										'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors',
										learnBrowserKind === 'performances'
											? 'bg-primary text-primary-foreground'
											: 'text-muted-foreground hover:text-foreground'
									)}
								>
									<HugeiconsIcon icon={MusicNote01Icon} strokeWidth={2} class="size-3.5" />
									<span>Performances ({availablePerformances.length})</span>
								</button>
							</div>

							<InputGroup.Root class="w-full sm:max-w-xs sm:flex-1">
								<InputGroup.Addon align="inline-start">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</InputGroup.Addon>
								<InputGroup.Input
									type="search"
									placeholder={learnBrowserKind === 'magick'
										? 'Search spells to learn...'
										: 'Search performances to learn...'}
									bind:value={learnSearch}
								/>
							</InputGroup.Root>
						</div>

						<div class="grid max-h-64 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
							{#if learnBrowserKind === 'magick'}
								{#each filteredAvailableSpells as spell (spell.id)}
									{@const isLearned = hasLearnedEntry(knownSpellNames, spell.name)}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-xl border p-2.5',
											isLearned ? 'border-primary/60 bg-primary/10' : 'border-border bg-card'
										)}
									>
										<div class="flex min-w-0 flex-col gap-0.5">
											<div class="flex flex-wrap items-center gap-1">
												<button
													type="button"
													onclick={() => onInspectMagick(spell)}
													class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{spell.name}
												</button>
												{#if spell.school}
													<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
														{spell.school}
													</Badge>
												{/if}
												{#if spell.mp_cost != null}
													<Badge variant="secondary" class="h-4 px-1.5 font-mono text-[10px]">
														{spell.mp_cost} MP
													</Badge>
												{/if}
											</div>
											{#if spell.description}
												<span class="line-clamp-1 text-[11px] text-muted-foreground">
													{spell.description}
												</span>
											{/if}
										</div>
										<Button
											type="button"
											variant={isLearned ? 'secondary' : 'outline'}
											size="xs"
											disabled={isLearned || !onLearnSpell}
											onclick={() => onLearnSpell?.(spell.name)}
										>
											{isLearned ? 'Learned' : 'Learn'}
										</Button>
									</div>
								{/each}
							{:else}
								{#each filteredAvailablePerformances as perf (perf.id)}
									{@const isLearned = hasLearnedEntry(knownPerformanceNames, perf.name)}
									<div
										class={cn(
											'flex items-center justify-between gap-2 rounded-xl border p-2.5',
											isLearned ? 'border-primary/60 bg-primary/10' : 'border-border bg-card'
										)}
									>
										<div class="flex min-w-0 flex-col gap-0.5">
											<button
												type="button"
												onclick={() => onInspectPerformance(perf)}
												class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{perf.name}
											</button>
											{#if perf.description}
												<span class="line-clamp-1 text-[11px] text-muted-foreground">
													{perf.description}
												</span>
											{/if}
										</div>
										<Button
											type="button"
											variant={isLearned ? 'secondary' : 'outline'}
											size="xs"
											disabled={isLearned || !onLearnPerformance}
											onclick={() => onLearnPerformance?.(perf.name)}
										>
											{isLearned ? 'Learned' : 'Learn'}
										</Button>
									</div>
								{/each}
							{/if}
						</div>
					</div>
				{/if}

				{#if resolvedSpells.length === 0 && resolvedPerformances.length === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Title>No spells or performances learned</Empty.Title>
							<Empty.Description>
								Learn spells and performances via Arcane Study / Bardic Study, or use Magick Scrolls
								and Orchestral Scores from your Equipage.
							</Empty.Description>
						</Empty.Header>
					</Empty.Root>
				{:else}
					{#if resolvedSpells.length > 0}
						<div class="flex flex-col gap-2.5">
							<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
								Magick Spellbook ({resolvedSpells.length}{maxSpellsKnown > 0
									? ` / ${maxSpellsKnown}`
									: ''})
							</span>
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each resolvedSpells as spell (spell.name)}
									<div
										class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div class="flex flex-wrap items-start justify-between gap-2">
											<button
												type="button"
												onclick={() => onInspectMagick(spell)}
												class="min-w-0 flex-1 text-left text-sm font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{spell.name}
											</button>
											<div class="flex shrink-0 flex-wrap items-center gap-1">
												{#if spell.school}
													<Badge variant="outline" class="text-[10px]">
														{spell.school}
													</Badge>
												{/if}
												{#if spell.mp_cost != null}
													<Badge variant="default" class="font-mono text-[10px] tabular-nums">
														MP -{spell.mp_cost}
													</Badge>
												{/if}
												{#if spell.time}
													<Badge variant="secondary" class="text-[10px]">
														{spell.time}
													</Badge>
												{/if}
											</div>
										</div>
										{#if spell.description}
											<p class="text-xs leading-relaxed break-words text-muted-foreground">
												{spell.description}
											</p>
										{/if}
										{#if (spell.dc_effects ?? []).length > 0}
											<div class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs">
												{#each spell.dc_effects ?? [] as eff (eff.dc)}
													<div class="break-words">
														<strong class="font-mono text-primary tabular-nums">DC {eff.dc}:</strong
														>
														<span class="text-muted-foreground"> {eff.description}</span>
													</div>
												{/each}
											</div>
										{/if}
										{#if spell.mp_cost != null && canEdit && onSpendMp}
											<div class="mt-auto flex justify-end pt-1.5">
												<Button
													type="button"
													variant="outline"
													size="xs"
													disabled={mpCurrent < spell.mp_cost}
													onclick={() => onSpendMp(spell.name, spell.mp_cost!)}
													title={mpCurrent < spell.mp_cost
														? `Need ${spell.mp_cost} MP (have ${mpCurrent} MP)`
														: `Cast ${spell.name} and spend ${spell.mp_cost} MP`}
													class="text-teal-700 dark:text-teal-400"
												>
													Cast
												</Button>
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</div>
					{/if}

					{#if resolvedPerformances.length > 0}
						<div class="flex flex-col gap-2.5">
							<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
								Bardic Performances ({resolvedPerformances.length}{maxPerformancesKnown > 0
									? ` / ${maxPerformancesKnown}`
									: ''})
							</span>
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each resolvedPerformances as perf (perf.name)}
									<div
										class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div>
											<button
												type="button"
												onclick={() => onInspectPerformance(perf)}
												class="text-left text-sm font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{perf.name}
											</button>
										</div>
										{#if perf.description}
											<p class="text-xs leading-relaxed break-words text-muted-foreground">
												{perf.description}
											</p>
										{/if}
										{#if (perf.dc_effects ?? []).length > 0}
											<div class="flex flex-col gap-1 border-t border-border/50 pt-1.5 text-xs">
												{#each perf.dc_effects ?? [] as eff (eff.dc)}
													<div class="break-words">
														<strong class="font-mono text-primary tabular-nums">DC {eff.dc}:</strong
														>
														<span class="text-muted-foreground"> {eff.description}</span>
													</div>
												{/each}
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</div>
					{/if}
				{/if}
			</div>
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
