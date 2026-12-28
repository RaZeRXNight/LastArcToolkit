<script lang="ts">
	import type { CharacterEffect, RaceOption } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';

	export interface ResolvedTalentItem {
		name: string;
		treeName: string;
		description?: string;
		prerequisites?: string[];
	}

	export interface ResolvedTechnickItem {
		name: string;
		count: number;
		isStarting: boolean;
		description: string;
		special: string;
	}

	interface Props {
		resolvedTalents: ResolvedTalentItem[];
		resolvedTechnicks: ResolvedTechnickItem[];
		selectedRace: RaceOption | null;
		effectsBySource: Record<string, CharacterEffect[]>;
		canEdit: boolean;
		onInspectTechnick: (tech: ResolvedTechnickItem) => void;
		onToggleSituationalEffect: (effectId: string) => void;
	}

	let {
		resolvedTalents,
		resolvedTechnicks,
		selectedRace,
		effectsBySource,
		canEdit,
		onInspectTechnick,
		onToggleSituationalEffect
	}: Props = $props();
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<Card.Title class="font-serif text-xl font-bold">
			Talents, Technicks &amp; Racial Traits
		</Card.Title>
		<Card.Description class="text-xs">
			{resolvedTalents.length} Class Talents · {resolvedTechnicks.length} Technicks · {(
				selectedRace?.traits ?? []
			).length} Racial Traits
		</Card.Description>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				<!-- Class Talents -->
				<div class="flex flex-col gap-2.5">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Selected Class Talents ({resolvedTalents.length})
					</span>
					{#if resolvedTalents.length === 0}
						<p class="text-xs text-muted-foreground">No class talents selected.</p>
					{:else}
						<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
							{#each resolvedTalents as tal (tal.name)}
								{@const talEffects = effectsBySource[`talent:${tal.name.toLowerCase()}`] ?? []}
								<div
									class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-muted/20 p-3.5"
								>
									<div class="flex flex-wrap items-start justify-between gap-2">
										<span class="min-w-0 flex-1 text-sm font-bold break-words text-foreground">
											{tal.name}
										</span>
										<Badge variant="secondary" class="shrink-0 text-[10px]">
											{tal.treeName} Tree
										</Badge>
									</div>
									{#if talEffects.length > 0}
										<div class="flex flex-wrap items-center gap-1 pt-0.5">
											{#each talEffects as eff (eff.id)}
												{#if eff.toggleable && canEdit}
													<button
														type="button"
														onclick={() => onToggleSituationalEffect(eff.id)}
														title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
														class={cn(
															'inline-flex h-5 items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
															eff.active
																? 'border-primary bg-primary text-primary-foreground'
																: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
														)}
													>
														{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
													</button>
												{:else}
													<Badge
														variant={eff.active ? 'default' : 'outline'}
														class="h-5 px-2 font-mono text-[10px]"
														title={eff.condition ?? 'Applied to character sheet'}
													>
														{eff.active ? eff.label : `Situational: ${eff.label}`}
													</Badge>
												{/if}
											{/each}
										</div>
									{/if}
									{#if tal.description}
										<p class="text-xs leading-relaxed break-words text-muted-foreground">
											{tal.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					{/if}
				</div>

				<Separator />

				<!-- Technicks -->
				<div class="flex flex-col gap-2.5">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Technicks ({resolvedTechnicks.length})
					</span>
					{#if resolvedTechnicks.length === 0}
						<p class="text-xs text-muted-foreground">No technicks recorded.</p>
					{:else}
						<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
							{#each resolvedTechnicks as tech (tech.name)}
								{@const techEffects = effectsBySource[`technick:${tech.name.toLowerCase()}`] ?? []}
								<div
									class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-muted/20 p-3.5"
								>
									<div class="flex flex-wrap items-start justify-between gap-2">
										<button
											type="button"
											onclick={() => onInspectTechnick(tech)}
											class="min-w-0 flex-1 text-left text-sm font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
										>
											{tech.name}
											{tech.count > 1 ? `(×${tech.count})` : ''}
										</button>
										<Badge
											variant={tech.isStarting ? 'outline' : 'secondary'}
											class="shrink-0 text-[10px]"
										>
											{tech.isStarting ? 'Starting' : 'Selected'}
										</Badge>
									</div>
									{#if techEffects.length > 0}
										<div class="flex flex-wrap items-center gap-1 pt-0.5">
											{#each techEffects as eff (eff.id)}
												{#if eff.toggleable && canEdit}
													<button
														type="button"
														onclick={() => onToggleSituationalEffect(eff.id)}
														title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
														class={cn(
															'inline-flex h-5 items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
															eff.active
																? 'border-primary bg-primary text-primary-foreground'
																: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
														)}
													>
														{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
													</button>
												{:else}
													<Badge
														variant={eff.active ? 'default' : 'outline'}
														class="h-5 px-2 font-mono text-[10px]"
														title={eff.condition ?? 'Applied to character sheet'}
													>
														{eff.active ? eff.label : `Situational: ${eff.label}`}
													</Badge>
												{/if}
											{/each}
										</div>
									{/if}
									{#if tech.description}
										<p class="text-xs leading-relaxed break-words text-muted-foreground">
											{tech.description}
										</p>
									{/if}
									{#if tech.special}
										<p class="text-[11px] break-words text-muted-foreground italic">
											Special: {tech.special}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					{/if}
				</div>

				<Separator />

				<!-- Racial Traits -->
				<div class="flex flex-col gap-2.5">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Racial Traits ({selectedRace?.name ?? 'Race'})
					</span>
					{#if (selectedRace?.traits ?? []).length === 0}
						<p class="text-xs text-muted-foreground">No racial traits available.</p>
					{:else}
						<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
							{#each selectedRace?.traits ?? [] as trait (trait.name)}
								<div
									class="flex min-w-0 flex-col gap-1 rounded-xl border border-border/80 bg-muted/20 p-3.5"
								>
									<span class="text-sm font-bold break-words text-foreground">{trait.name}</span>
									{#if trait.description}
										<p class="text-xs leading-relaxed break-words text-muted-foreground">
											{trait.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					{/if}
				</div>
			</div>
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
