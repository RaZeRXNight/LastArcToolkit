<script lang="ts">
	import type { MagickOption, PerformanceOption } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';

	interface Props {
		resolvedSpells: MagickOption[];
		resolvedPerformances: PerformanceOption[];
		onInspectMagick: (spell: MagickOption) => void;
		onInspectPerformance: (perf: PerformanceOption) => void;
	}

	let { resolvedSpells, resolvedPerformances, onInspectMagick, onInspectPerformance }: Props =
		$props();
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<Card.Title class="font-serif text-xl font-bold">Magick &amp; Performances</Card.Title>
		<Card.Description class="text-xs">
			{resolvedSpells.length} Learned Spells · {resolvedPerformances.length} Bardic Performances
		</Card.Description>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				{#if resolvedSpells.length === 0 && resolvedPerformances.length === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Title>No spells or performances learned</Empty.Title>
							<Empty.Description>
								Characters with Arcane Study or Bardic Study can select their learned spells and
								performances in the Character Builder.
							</Empty.Description>
						</Empty.Header>
					</Empty.Root>
				{:else}
					{#if resolvedSpells.length > 0}
						<div class="flex flex-col gap-2.5">
							<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
								Magick Spellbook ({resolvedSpells.length})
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
														{spell.mp_cost} MP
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
									</div>
								{/each}
							</div>
						</div>
					{/if}

					{#if resolvedPerformances.length > 0}
						<div class="flex flex-col gap-2.5">
							<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
								Bardic Performances ({resolvedPerformances.length})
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
