<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { authState } from '#lib/auth/client.svelte.js';
	import { isElementType, type ElementType } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import {
		CATEGORY_ICONS,
		CATEGORY_MAP,
		COMPENDIUM_CATEGORIES,
		COMPENDIUM_DOMAINS,
		DOMAIN_ICONS
	} from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowRight01Icon,
		BookOpen01Icon,
		CheckmarkCircle02Icon,
		Compass01Icon,
		CrownIcon,
		DiceFaces05Icon,
		Login01Icon,
		MagicWand01Icon,
		Search01Icon,
		Shield01Icon,
		SkullIcon,
		SparklesIcon,
		Sword01Icon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';

	let quickSearchQuery = $state('');
	let quickSearchType = $state<ElementType>('monsters');
	let builderPreviewStep = $state<'calling' | 'attributes' | 'magick' | 'equipage'>('calling');
	let compendiumDomainTab = $state<'all' | 'character' | 'equipment' | 'bestiary'>('all');

	const heroCombatants = [
		{
			id: 'c-1',
			name: 'Ser Vaelen of Ashe',
			role: 'Player · Lv 4 Knight',
			init: 14,
			die: '1d8',
			hp: '48 / 54',
			mp: '14 / 18',
			status: 'Hasted',
			active: true,
			isMonster: false
		},
		{
			id: 'c-2',
			name: 'Owlbear Matriarch',
			role: 'Magical Beast · CR 4',
			init: 11,
			die: '1d8',
			hp: '62 / 78',
			mp: '10 / 10',
			status: 'Bleeding',
			active: false,
			isMonster: true
		},
		{
			id: 'c-3',
			name: 'Lyra Vane',
			role: 'Player · Lv 4 Red Mage',
			init: 9,
			die: '1d6',
			hp: '34 / 38',
			mp: '26 / 32',
			status: null,
			active: false,
			isMonster: false
		},
		{
			id: 'c-4',
			name: 'Skeleton Knight',
			role: 'Undead · CR 4',
			init: 6,
			die: '1d6',
			hp: '41 / 52',
			mp: '0 / 6',
			status: 'Staggered',
			active: false,
			isMonster: true
		}
	] as const;

	const firstMoveCards = [
		{
			id: 'campaign',
			eyebrow: '01 · Storyteller & Table',
			title: 'Run a Campaign',
			description:
				'Open a campaign workspace for your table. Curate allowed rulebooks, register active party characters, and attach prepared encounters.',
			actionLabel: 'Open Campaigns',
			href: '/campaigns' as const,
			icon: UserGroupIcon
		},
		{
			id: 'encounter',
			eyebrow: '02 · Tactical Combat',
			title: 'Create an Encounter',
			description:
				'Balance adversary rosters against your party APL, roll variable initiative dice (1d4–1d12), and track HP, MP, and conditions live.',
			actionLabel: 'Build an Encounter',
			href: '/encounters' as const,
			icon: Sword01Icon
		},
		{
			id: 'compendium',
			eyebrow: '03 · Rules Reference',
			title: 'Browse the Compendium',
			description:
				'Search classes, races, skills, technicks, performances, magick schools, high arcana, equipage, and monster stat blocks.',
			actionLabel: 'Explore Compendium',
			href: '/compendium' as const,
			icon: BookOpen01Icon
		}
	] as const;

	const encounterFeaturePoints = [
		{
			step: '01',
			title: 'Real-Time APL & Threat Calculation',
			body: 'Evaluates party Average Party Level against monster CRs and flags threats exceeding the standard APL +3 balance cap.'
		},
		{
			step: '02',
			title: 'Inline Bestiary Browser & Roster Builder',
			body: 'Filter monsters by Challenge Rating, creature type, size, or level and inspect full stat blocks without leaving your encounter.'
		},
		{
			step: '03',
			title: 'Live Initiative, HP/MP & Condition Tracker',
			body: 'Roll each combatant’s specific initiative die, apply damage or healing deltas, toggle status conditions, and log every round.'
		}
	] as const;

	const campaignFeaturePoints = [
		{
			step: '01',
			title: 'Party Roster & Character Registry',
			body: 'Maintain your table’s active heroes with their race, class, and current level so linked encounters inherit party APL automatically.'
		},
		{
			step: '02',
			title: 'Sourcebook Curation',
			body: 'Select which Last Arc rulebooks and expansions are active for your campaign to keep encounters and references scoped to your table.'
		},
		{
			step: '03',
			title: 'Linked Encounters & Public Visibility',
			body: 'Attach saved encounters directly to a campaign and launch straight into the tactical builder or live initiative tracker.'
		}
	] as const;

	const builderAttributes = [
		{ abbr: 'STR', name: 'Strength', score: 14, mod: '+2', note: 'Melee attack & bulk capacity' },
		{
			abbr: 'AGI',
			name: 'Agility',
			score: 16,
			mod: '+3',
			note: 'Reflex defence & ranged accuracy'
		},
		{
			abbr: 'VIT',
			name: 'Vitality',
			score: 14,
			mod: '+2',
			note: 'Fortitude defence & HP per level'
		},
		{ abbr: 'INT', name: 'Intelligence', score: 12, mod: '+1', note: 'Trained skill ranks & lore' },
		{ abbr: 'MND', name: 'Mind', score: 16, mod: '+3', note: 'Will defence & MP per level' },
		{ abbr: 'CHR', name: 'Charisma', score: 12, mod: '+1', note: 'Perform checks & leadership' }
	] as const;

	const builderRoadmapHighlights = [
		{
			id: 'ancestry-class',
			title: 'Ancestry & 20-Level Base Class Progression',
			body: 'Select playable Races with innate traits and Base Classes with automatic Hit Point, Mana Point, and Initiative die scaling.'
		},
		{
			id: 'defences-skills',
			title: 'Derived Defences & Skill Ranks',
			body: 'Automatic Fortitude, Reflex, and Will calculations alongside trained skill proficiencies and armour check penalty tracking.'
		},
		{
			id: 'talents-magick',
			title: 'Talent Trees, Technicks, Performances & Magick',
			body: 'Prerequisite-aware selection for class talents, martial technicks, bardic performances, High Arcana, and all five Magick schools.'
		},
		{
			id: 'equipage-sheet',
			title: 'Equipage Loadout & Campaign-Bound Sheets',
			body: 'Equip weapons, armour, scrolls, and potions with real-time Bulk validation and bind your finished hero directly to a campaign.'
		}
	] as const;

	let visibleCategories = $derived(
		compendiumDomainTab === 'all'
			? COMPENDIUM_CATEGORIES
			: COMPENDIUM_CATEGORIES.filter((cat) => cat.domain === compendiumDomainTab)
	);

	function handleQuickSearchSubmit(e: SubmitEvent) {
		e.preventDefault();
		const trimmed = quickSearchQuery.trim();
		const typeParam = encodeURIComponent(quickSearchType);
		const target = trimmed
			? resolve(`/compendium?type=${typeParam}&query=${encodeURIComponent(trimmed)}`)
			: resolve(`/compendium?type=${typeParam}`);
		void goto(target);
	}

	function resolveCompendiumCategoryHref(type: ElementType) {
		return resolve(`/compendium?type=${type}`);
	}

	onMount(() => {
		const urlType = page.url.searchParams.get('type');
		if (isElementType(urlType)) {
			const qs = page.url.searchParams.toString();
			void goto(resolve(qs ? `/compendium?${qs}` : '/compendium'), { replace: true });
		}
	});
</script>

<svelte:head>
	<title>Last Arc Nexus — Campaign Manager, Encounter Builder & Compendium</title>
	<meta
		name="description"
		content="Run Last Arc RPG campaigns, build APL-balanced tactical encounters with live initiative tracking, and explore the complete rules and bestiary compendium."
	/>
</svelte:head>

<main class="flex flex-1 flex-col">
	<!-- 1. GHOULAPP-INSPIRED FULL-BLEED SPLIT HERO SECTION -->
	<section class="relative overflow-hidden border-b border-border">
		<!-- Atmospheric Codex Backdrop -->
		<div aria-hidden="true" class="pointer-events-none absolute inset-0 opacity-75"></div>

		<div
			class="relative mx-auto grid w-full max-w-7xl grid-cols-1 items-center gap-10 px-4 py-12 sm:px-6 md:py-16 lg:grid-cols-12 lg:gap-12 lg:py-20"
		>
			<!-- Left Column: Hero Headline, Lead, Primary CTAs & Quick Compendium Search -->
			<div class="flex min-w-0 flex-col gap-6 lg:col-span-6">
				<div class="flex flex-wrap items-center gap-2">
					<Badge variant="default">
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						Last Arc RPG Companion
					</Badge>
					<Badge variant="outline">Browser Tabletop Suite</Badge>
				</div>

				<div class="flex flex-col gap-4">
					<h1
						class="font-serif text-3xl leading-tight font-bold tracking-tight [text-wrap:balance] text-foreground sm:text-4xl lg:text-5xl"
					>
						Run a campaign, create tactical encounters, and command the compendium.
					</h1>
					<p class="max-w-[54ch] text-base leading-relaxed text-muted-foreground sm:text-lg">
						A complete tabletop companion for <strong class="font-semibold text-foreground"
							>Last Arc</strong
						>. Manage your party’s campaign and allowed sourcebooks, balance encounters against
						Average Party Level with live initiative tracking, and reference every class, spell, and
						adversary in seconds.
					</p>
				</div>

				<!-- Hero Primary Actions: Run a Campaign & Create an Encounter -->
				<div class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
					<Button size="lg" href={resolve('/campaigns')} class="w-full sm:w-auto">
						<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Run a Campaign</span>
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
					</Button>

					<Button
						variant="secondary"
						size="lg"
						href={resolve('/encounters')}
						class="w-full sm:w-auto"
					>
						<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Create an Encounter</span>
					</Button>

					<Button
						variant="outline"
						size="lg"
						href={resolve('/compendium')}
						class="w-full sm:w-auto"
					>
						<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Open Compendium</span>
					</Button>
				</div>

				<!-- GhoulApp-style Quick Search Bar into the Compendium -->
				<form
					onsubmit={handleQuickSearchSubmit}
					role="search"
					aria-label="Quick search compendium"
					class="flex max-w-xl flex-col gap-2 pt-1 sm:flex-row sm:items-center"
				>
					<Select.Root
						type="single"
						value={quickSearchType}
						onValueChange={(val) => {
							if (isElementType(val)) {
								quickSearchType = val;
							}
						}}
					>
						<Select.Trigger
							class="w-full shrink-0 bg-card/80 sm:w-44"
							aria-label="Compendium search category"
						>
							<span class="truncate">{CATEGORY_MAP[quickSearchType].label}</span>
						</Select.Trigger>
						<Select.Content>
							<Select.Group>
								{#each COMPENDIUM_CATEGORIES as cat (cat.type)}
									<Select.Item value={cat.type} label={cat.label}>
										{cat.label}
									</Select.Item>
								{/each}
							</Select.Group>
						</Select.Content>
					</Select.Root>

					<InputGroup.Root class="w-full flex-1 bg-card/80 shadow-xs">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder={`Search ${CATEGORY_MAP[quickSearchType].label.toLowerCase()}...`}
							bind:value={quickSearchQuery}
							aria-label="Search the Last Arc Compendium"
						/>
						<InputGroup.Addon align="inline-end">
							<InputGroup.Button type="submit" variant="ghost" size="xs">
								Search
								<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
							</InputGroup.Button>
						</InputGroup.Addon>
					</InputGroup.Root>
				</form>

				<p class="text-xs text-muted-foreground">
					Free to use in your browser. No account required to browse the compendium; sign in with a
					free account to build encounters, run the combat tracker, and manage campaigns.
				</p>
			</div>

			<!-- Right Column: Live Workspace Specimen (Campaign + Encounter Tracker Snapshot) -->
			<div class="min-w-0 lg:col-span-6">
				<Card.Root class="border border-border/80 bg-card/95 shadow-xl">
					<Card.Header class="border-b border-border/60 pb-4">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex items-center gap-2">
								<Badge variant="secondary">
									<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} data-icon="inline-start" />
									Campaign · Sunless Reach
								</Badge>
								<Badge variant="outline" class="font-mono">APL 4 · 4 Heroes</Badge>
							</div>
							<Badge variant="default">Hard · Score 16 / 20</Badge>
						</div>
						<Card.Title class="pt-1 font-serif text-lg font-bold">
							Sanctum of the Ashen Vigil — Round 2
						</Card.Title>
						<Card.Description>
							Live initiative order, variable die rolls, HP &amp; MP pools, and active combat
							conditions.
						</Card.Description>
					</Card.Header>

					<Card.Content class="flex flex-col gap-3 pt-1">
						<!-- Threat Gauge Bar -->
						<div class="flex flex-col gap-1.5 rounded-xl bg-muted/50 p-3">
							<div class="flex items-center justify-between text-xs">
								<span class="font-semibold text-foreground">Encounter Threat Budget</span>
								<span class="font-mono text-muted-foreground">
									Max CR 4 (Cap 7) · 2,400 Total XP
								</span>
							</div>
							<div class="h-2 w-full overflow-hidden rounded-full bg-background/80">
								<div class="h-full w-4/5 rounded-full bg-primary"></div>
							</div>
						</div>

						<!-- Initiative Combatant Rows -->
						<div class="flex flex-col gap-2">
							{#each heroCombatants as combatant (combatant.id)}
								<div
									class={cn(
										'flex items-center justify-between gap-3 rounded-xl border px-3 py-2.5 transition-colors',
										combatant.active
											? 'border-primary bg-primary/10'
											: 'border-border/60 bg-background/50'
									)}
								>
									<div class="flex min-w-0 items-center gap-3">
										<div
											class={cn(
												'flex size-9 shrink-0 flex-col items-center justify-center rounded-lg font-mono text-xs font-bold',
												combatant.active
													? 'bg-primary text-primary-foreground'
													: 'bg-muted text-foreground'
											)}
										>
											<span>{combatant.init}</span>
											<span class="text-[9px] font-normal opacity-80">{combatant.die}</span>
										</div>

										<div class="flex min-w-0 flex-col">
											<div class="flex flex-wrap items-center gap-1.5">
												<span class="truncate text-sm font-bold text-foreground">
													{combatant.name}
												</span>
												{#if combatant.active}
													<Badge variant="default">Active Turn</Badge>
												{/if}
												{#if combatant.status}
													<Badge variant={combatant.isMonster ? 'destructive' : 'secondary'}>
														{combatant.status}
													</Badge>
												{/if}
											</div>
											<span class="truncate text-xs text-muted-foreground">
												{combatant.role}
											</span>
										</div>
									</div>

									<div class="hidden shrink-0 items-center gap-2 sm:flex">
										<Badge variant="outline" class="font-mono">HP {combatant.hp}</Badge>
										<Badge variant="outline" class="font-mono">MP {combatant.mp}</Badge>
									</div>
								</div>
							{/each}
						</div>
					</Card.Content>

					<Card.Footer
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-4"
					>
						<span class="text-xs text-muted-foreground">
							Synced with Bestiary stat blocks &amp; Campaign party levels
						</span>
						<div class="flex items-center gap-2">
							<Button variant="outline" size="xs" href={resolve('/campaigns')}>Campaigns</Button>
							<Button size="xs" href={resolve('/encounters')}>
								<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
								Open Encounter Builder
							</Button>
						</div>
					</Card.Footer>
				</Card.Root>
			</div>
		</div>
	</section>

	<!-- 2. "WHERE DO YOU START" — GHOULAPP-STYLE FIRST MOVE BAND -->
	<section aria-labelledby="first-move-heading" class="border-b border-border py-12 md:py-16">
		<div class="mx-auto flex w-full max-w-7xl flex-col gap-6 px-4 sm:px-6">
			<div class="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
				<div class="flex flex-col gap-1">
					<span class="font-mono text-xs font-semibold tracking-wider text-primary uppercase">
						Where Do You Start
					</span>
					<h2
						id="first-move-heading"
						class="font-serif text-2xl font-bold tracking-tight sm:text-3xl"
					>
						Choose your seat at the table
					</h2>
				</div>
				<p class="text-sm text-muted-foreground">
					Every tool runs directly in your browser with instant access to the rules database.
				</p>
			</div>

			<div class="grid grid-cols-1 gap-4 md:grid-cols-3">
				{#each firstMoveCards as item (item.id)}
					{@const ItemIcon = item.icon}
					<Card.Root
						class="justify-between border border-border/70 transition-colors hover:border-primary/60"
					>
						<Card.Header>
							<div class="flex items-center justify-between gap-2">
								<span class="font-mono text-xs text-muted-foreground">{item.eyebrow}</span>
								<div
									class="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary"
								>
									<HugeiconsIcon icon={ItemIcon} strokeWidth={2} class="size-5" />
								</div>
							</div>
							<Card.Title class="pt-2 font-serif text-xl font-bold">{item.title}</Card.Title>
							<Card.Description class="leading-relaxed">
								{item.description}
							</Card.Description>
						</Card.Header>
						<Card.Footer class="border-t border-border/50 pt-4">
							<Button
								variant="outline"
								size="sm"
								href={resolve(item.href)}
								class="w-full justify-between"
							>
								<span>{item.actionLabel}</span>
								<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
							</Button>
						</Card.Footer>
					</Card.Root>
				{/each}
			</div>
		</div>
	</section>

	<!-- 3. CURRENT FEATURES SECTION — GHOULAPP-STYLE ALTERNATING SPLIT BANDS -->
	<section id="features" aria-labelledby="current-features-heading" class="border-b border-border">
		<!-- Section Masthead -->
		<div class="border-b border-border/60 bg-card/35 py-10 md:py-12">
			<div class="mx-auto flex w-full max-w-7xl flex-col gap-3 px-4 sm:px-6">
				<div class="flex flex-wrap items-center gap-2">
					<Badge variant="secondary">Current Features</Badge>
					<Badge variant="outline">Live &amp; Ready for Play</Badge>
				</div>
				<h2
					id="current-features-heading"
					class="font-serif text-2xl font-bold tracking-tight sm:text-3xl lg:text-4xl"
				>
					Everything available in Last Arc Nexus today
				</h2>
				<p class="max-w-[62ch] text-base text-muted-foreground">
					From encounter threat math and live turn-by-turn combat tracking to campaign party
					management and a nine-category rules compendium.
				</p>
			</div>
		</div>

		<!-- Feature Band A: Encounter Builder & Initiative Tracker -->
		<div class="border-b border-border py-12 md:py-16">
			<div
				class="mx-auto grid w-full max-w-7xl grid-cols-1 items-center gap-8 px-4 sm:px-6 lg:grid-cols-12 lg:gap-12"
			>
				<!-- Left Specimen (7 cols) -->
				<div class="min-w-0 lg:col-span-7">
					<Card.Root class="border border-border/80 bg-card">
						<Card.Header class="border-b border-border/60 pb-4">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<div class="flex items-center gap-2">
									<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 text-primary" />
									<Card.Title class="text-base font-bold">
										Encounter Builder &amp; APL Calculator
									</Card.Title>
								</div>
								<div class="flex items-center gap-1.5">
									<Badge variant="outline">Trivial</Badge>
									<Badge variant="secondary">Easy</Badge>
									<Badge variant="default">Moderate</Badge>
									<Badge variant="default">Hard</Badge>
									<Badge variant="destructive">Deadly</Badge>
								</div>
							</div>
							<Card.Description>
								Automatic Average Party Level scaling, monster CR caps, and one-click transition
								into combat tracking.
							</Card.Description>
						</Card.Header>

						<Card.Content class="grid grid-cols-1 gap-4 pt-1 sm:grid-cols-2">
							<div
								class="flex flex-col gap-2.5 rounded-xl border border-border/60 bg-background/50 p-3.5"
							>
								<div class="flex items-center justify-between">
									<span class="text-xs font-bold tracking-tight uppercase">Adversary Roster</span>
									<Badge variant="secondary">4 Creatures</Badge>
								</div>
								<Separator />
								<div class="flex flex-col gap-2 text-xs">
									<div class="flex items-center justify-between">
										<span class="font-semibold text-foreground">1× Owlbear</span>
										<span class="font-mono text-muted-foreground">CR 4 · Lv 5 · 1,200 XP</span>
									</div>
									<div class="flex items-center justify-between">
										<span class="font-semibold text-foreground">2× Goblin Scout</span>
										<span class="font-mono text-muted-foreground">CR 1/2 · Lv 1 · 400 XP</span>
									</div>
									<div class="flex items-center justify-between">
										<span class="font-semibold text-foreground">1× Skeleton Knight</span>
										<span class="font-mono text-muted-foreground">CR 4 · Lv 4 · 1,200 XP</span>
									</div>
								</div>
							</div>

							<div
								class="flex flex-col gap-2.5 rounded-xl border border-border/60 bg-background/50 p-3.5"
							>
								<div class="flex items-center justify-between">
									<span class="text-xs font-bold tracking-tight uppercase"
										>Live Combat Controls</span
									>
									<Badge variant="outline" class="font-mono">1d4 – 1d12</Badge>
								</div>
								<Separator />
								<div class="flex flex-col gap-2 text-xs text-muted-foreground">
									<div class="flex items-center justify-between">
										<span>Variable Initiative Dice</span>
										<span class="font-mono font-semibold text-foreground"
											>Auto-parsed per stat block</span
										>
									</div>
									<div class="flex items-center justify-between">
										<span>HP &amp; Mana Quick Deltas</span>
										<span class="font-mono font-semibold text-foreground"
											>Damage / Heal / Spend MP</span
										>
									</div>
									<div class="flex items-center justify-between">
										<span>17 Tactical Conditions</span>
										<span class="font-mono font-semibold text-foreground"
											>Bleeding, Prone, Stunned…</span
										>
									</div>
								</div>
							</div>
						</Card.Content>
					</Card.Root>
				</div>

				<!-- Right Copy (5 cols) -->
				<div class="flex min-w-0 flex-col gap-4 lg:col-span-5">
					<span class="font-mono text-xs font-semibold tracking-wider text-primary uppercase">
						Tactical Encounter Workbench
					</span>
					<h3 class="font-serif text-2xl font-bold tracking-tight [text-wrap:balance] sm:text-3xl">
						Design balanced encounters and run initiative without switching tabs
					</h3>
					<p class="text-sm leading-relaxed text-muted-foreground sm:text-base">
						Configure a standalone party or bind an existing campaign roster. As you add creatures
						from the Bestiary, the calculator computes total XP, encounter score, and threat tier
						against your party’s APL.
					</p>

					<ol class="flex flex-col gap-3 pt-1">
						{#each encounterFeaturePoints as pt (pt.step)}
							<li class="grid grid-cols-[2rem_minmax(0,1fr)] gap-2">
								<span class="font-mono text-xs font-bold text-primary">{pt.step}</span>
								<div class="flex flex-col gap-0.5">
									<span class="text-sm font-bold text-foreground">{pt.title}</span>
									<span class="text-xs leading-relaxed text-muted-foreground">{pt.body}</span>
								</div>
							</li>
						{/each}
					</ol>

					<div class="flex flex-wrap items-center gap-3 pt-2">
						<Button href={resolve('/encounters')}>
							<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Create an Encounter</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
						</Button>
						<Button variant="outline" href={resolve('/compendium?type=monsters')}>
							<HugeiconsIcon icon={SkullIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Browse Bestiary</span>
						</Button>
					</div>
				</div>
			</div>
		</div>

		<!-- Feature Band B (Flipped): Campaign Workspace & Party Management -->
		<div class="border-b border-border py-12 md:py-16">
			<div
				class="mx-auto grid w-full max-w-7xl grid-cols-1 items-center gap-8 px-4 sm:px-6 lg:grid-cols-12 lg:gap-12"
			>
				<!-- Left Copy (5 cols) -->
				<div class="flex min-w-0 flex-col gap-4 lg:col-span-5">
					<span class="font-mono text-xs font-semibold tracking-wider text-primary uppercase">
						Campaign &amp; Chronicle Workspace
					</span>
					<h3 class="font-serif text-2xl font-bold tracking-tight [text-wrap:balance] sm:text-3xl">
						Your campaign roster, allowed sourcebooks, and encounters in one place
					</h3>
					<p class="text-sm leading-relaxed text-muted-foreground sm:text-base">
						Organize ongoing campaigns for your table. Register player characters with their race,
						class, and level, curate which Last Arc rulebooks are in play, and keep every session’s
						encounters attached to the campaign.
					</p>

					<ol class="flex flex-col gap-3 pt-1">
						{#each campaignFeaturePoints as pt (pt.step)}
							<li class="grid grid-cols-[2rem_minmax(0,1fr)] gap-2">
								<span class="font-mono text-xs font-bold text-primary">{pt.step}</span>
								<div class="flex flex-col gap-0.5">
									<span class="text-sm font-bold text-foreground">{pt.title}</span>
									<span class="text-xs leading-relaxed text-muted-foreground">{pt.body}</span>
								</div>
							</li>
						{/each}
					</ol>

					<div class="flex flex-wrap items-center gap-3 pt-2">
						<Button href={resolve('/campaigns')}>
							<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Run a Campaign</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
						</Button>
						{#if !authState.isAuthenticated}
							<Button variant="outline" onclick={() => authState.openSheet('sign-in')}>
								<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Sign In to Save Campaigns</span>
							</Button>
						{/if}
					</div>
				</div>

				<!-- Right Specimen (7 cols) -->
				<div class="min-w-0 lg:col-span-7">
					<Card.Root class="border border-border/80 bg-card">
						<Card.Header class="border-b border-border/60 pb-4">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<div class="flex items-center gap-2">
									<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-4 text-primary" />
									<Card.Title class="text-base font-bold">
										Chronicles of the Sunless Reach
									</Card.Title>
								</div>
								<div class="flex items-center gap-1.5">
									<Badge variant="secondary">Public Campaign</Badge>
									<Badge variant="outline" class="font-mono">4 Characters · 3 Encounters</Badge>
								</div>
							</div>
							<Card.Description>
								An expedition into the sunken citadels of the northern marches. Core rulebook
								enabled.
							</Card.Description>
						</Card.Header>

						<Card.Content class="flex flex-col gap-3 pt-1">
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								<div
									class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
								>
									<div class="flex min-w-0 flex-col">
										<span class="truncate text-sm font-bold text-foreground">Ser Vaelen</span>
										<span class="text-xs text-muted-foreground">Hume · Warrior</span>
									</div>
									<Badge variant="default" class="font-mono">Lv 4</Badge>
								</div>
								<div
									class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
								>
									<div class="flex min-w-0 flex-col">
										<span class="truncate text-sm font-bold text-foreground">Lyra Vane</span>
										<span class="text-xs text-muted-foreground">Half-Elf · Red Mage</span>
									</div>
									<Badge variant="default" class="font-mono">Lv 4</Badge>
								</div>
								<div
									class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
								>
									<div class="flex min-w-0 flex-col">
										<span class="truncate text-sm font-bold text-foreground">Thrain Ironbrow</span>
										<span class="text-xs text-muted-foreground">Dwarven · Paladin</span>
									</div>
									<Badge variant="default" class="font-mono">Lv 4</Badge>
								</div>
								<div
									class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
								>
									<div class="flex min-w-0 flex-col">
										<span class="truncate text-sm font-bold text-foreground">Caelum Whisper</span>
										<span class="text-xs text-muted-foreground">Halfling · Bard</span>
									</div>
									<Badge variant="default" class="font-mono">Lv 4</Badge>
								</div>
							</div>

							<div
								class="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-muted/50 px-3.5 py-2.5 text-xs"
							>
								<div class="flex items-center gap-2">
									<HugeiconsIcon
										icon={BookOpen01Icon}
										strokeWidth={2}
										class="size-4 text-primary"
									/>
									<span class="font-semibold text-foreground">Allowed Rulebooks:</span>
									<span class="text-muted-foreground">Last Arc Core Rulebook</span>
								</div>
								<Badge variant="outline" class="font-mono">Party APL 4.0</Badge>
							</div>
						</Card.Content>
					</Card.Root>
				</div>
			</div>
		</div>

		<!-- Feature Band C: The 9-Category Compendium Explorer -->
		<div class="py-12 md:py-16">
			<div class="mx-auto flex w-full max-w-7xl flex-col gap-6 px-4 sm:px-6">
				<div class="flex flex-col justify-between gap-4 md:flex-row md:items-end">
					<div class="flex flex-col gap-1.5">
						<span class="font-mono text-xs font-semibold tracking-wider text-primary uppercase">
							Interactive Rules &amp; Bestiary Database
						</span>
						<h3 class="font-serif text-2xl font-bold tracking-tight sm:text-3xl">
							The Complete Last Arc Compendium
						</h3>
						<p class="max-w-[58ch] text-sm text-muted-foreground">
							Moved to its dedicated home at <code class="font-mono text-foreground"
								>/compendium</code
							>. Filter, sort, and inspect cross-referenced stat blocks across all nine canonical
							rulebook categories.
						</p>
					</div>

					<div class="flex flex-wrap items-center gap-2">
						<Tabs.Root
							value={compendiumDomainTab}
							onValueChange={(val) => {
								if (
									val === 'all' ||
									val === 'character' ||
									val === 'equipment' ||
									val === 'bestiary'
								) {
									compendiumDomainTab = val;
								}
							}}
						>
							<Tabs.List>
								<Tabs.Trigger value="all">All ({COMPENDIUM_CATEGORIES.length})</Tabs.Trigger>
								{#each COMPENDIUM_DOMAINS as dom (dom.id)}
									{@const DomIcon = DOMAIN_ICONS[dom.id]}
									<Tabs.Trigger value={dom.id} class="gap-1.5">
										<HugeiconsIcon icon={DomIcon} strokeWidth={2} class="size-3.5" />
										<span>{dom.title}</span>
									</Tabs.Trigger>
								{/each}
							</Tabs.List>
						</Tabs.Root>
					</div>
				</div>

				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
					{#each visibleCategories as cat (cat.type)}
						{@const CatIcon = CATEGORY_ICONS[cat.type]}
						<Card.Root
							size="sm"
							class="justify-between border border-border/70 transition-colors hover:border-primary/60"
						>
							<Card.Header>
								<div class="flex items-center justify-between gap-2">
									<div
										class="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary"
									>
										<HugeiconsIcon icon={CatIcon} strokeWidth={2} class="size-5" />
									</div>
									<Badge variant="outline">
										{cat.filters.length > 0 ? `${cat.filters.length} Filters` : 'Full Search'}
									</Badge>
								</div>
								<Card.Title class="pt-2 font-serif text-lg font-bold">{cat.label}</Card.Title>
								<Card.Description class="line-clamp-2 text-xs leading-relaxed">
									{cat.blurb}
								</Card.Description>
							</Card.Header>
							<Card.Footer class="border-t border-border/50 pt-3">
								<Button
									variant="ghost"
									size="xs"
									href={resolveCompendiumCategoryHref(cat.type)}
									class="w-full justify-between"
								>
									<span>Open {cat.label}</span>
									<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
								</Button>
							</Card.Footer>
						</Card.Root>
					{/each}
				</div>
			</div>
		</div>
	</section>

	<!-- 4. FUTURE CHARACTER BUILDER FEATURE SECTION -->
	<section
		id="character-builder"
		aria-labelledby="character-builder-heading"
		class="border-b border-border py-12 md:py-20"
	>
		<div
			class="mx-auto grid w-full max-w-7xl grid-cols-1 items-start gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:gap-12"
		>
			<!-- Left Column: Roadmap Pitch & Highlights (5 cols) -->
			<div class="flex min-w-0 flex-col gap-5 lg:col-span-5">
				<div class="flex flex-wrap items-center gap-2">
					<Badge variant="default">
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						10-Step Character Creator
					</Badge>
					<Badge variant="outline">Character Builder &amp; Living Sheets</Badge>
				</div>

				<div class="flex flex-col gap-3">
					<h2
						id="character-builder-heading"
						class="font-serif text-2xl font-bold tracking-tight [text-wrap:balance] sm:text-3xl lg:text-4xl"
					>
						Guided Character Builder, from first calling to High Arcana
					</h2>
					<p class="text-sm leading-relaxed text-muted-foreground sm:text-base">
						Step-by-step character creator and interactive sheet modeled directly on the Last Arc
						core rulebook. Build heroes in minutes with automatic attribute adjustments, defence
						math, talent tree validation, and spellbook tracking.
					</p>
				</div>

				<div class="flex flex-col gap-3.5 pt-1">
					{#each builderRoadmapHighlights as item (item.id)}
						<div class="flex items-start gap-3">
							<div
								class="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary"
							>
								<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} class="size-4" />
							</div>
							<div class="flex flex-col gap-0.5">
								<span class="text-sm font-bold text-foreground">{item.title}</span>
								<span class="text-xs leading-relaxed text-muted-foreground">{item.body}</span>
							</div>
						</div>
					{/each}
				</div>

				<div class="flex flex-wrap items-center gap-3 pt-2">
					<Button href={resolve('/characters/builder')}>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Launch Character Builder</span>
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
					</Button>
					<Button variant="outline" href={resolve('/characters')}>
						<HugeiconsIcon icon={CrownIcon} strokeWidth={2} data-icon="inline-start" />
						<span>View Characters</span>
					</Button>
				</div>
			</div>

			<!-- Right Column: Interactive Character Builder Workbench Preview (7 cols) -->
			<div class="min-w-0 lg:col-span-7">
				<Card.Root class="border border-border/80 bg-card shadow-lg">
					<Card.Header class="border-b border-border/60 pb-4">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex items-center gap-2">
								<Badge variant="secondary">Preview Workbench</Badge>
								<span class="font-mono text-xs text-muted-foreground">
									Step-by-Step Hero Creator
								</span>
							</div>
							<Badge variant="outline" class="font-mono">Lv 5 · Hume Red Mage</Badge>
						</div>
						<Card.Title class="pt-1 font-serif text-lg font-bold">
							Lyra Vane — Character Creation Preview
						</Card.Title>
						<Card.Description>
							Click through the upcoming builder stages to preview how races, classes, attributes,
							magick, and equipage come together.
						</Card.Description>
					</Card.Header>

					<Card.Content class="flex flex-col gap-4 pt-2">
						<Tabs.Root
							value={builderPreviewStep}
							onValueChange={(val) => {
								if (
									val === 'calling' ||
									val === 'attributes' ||
									val === 'magick' ||
									val === 'equipage'
								) {
									builderPreviewStep = val;
								}
							}}
						>
							<Tabs.List class="grid w-full grid-cols-2 sm:grid-cols-4">
								<Tabs.Trigger value="calling" class="gap-1.5">
									<HugeiconsIcon icon={CrownIcon} strokeWidth={2} class="size-3.5" />
									<span>1. Calling</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="attributes" class="gap-1.5">
									<HugeiconsIcon icon={Compass01Icon} strokeWidth={2} class="size-3.5" />
									<span>2. Attributes</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="magick" class="gap-1.5">
									<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-3.5" />
									<span>3. Magick</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="equipage" class="gap-1.5">
									<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-3.5" />
									<span>4. Equipage</span>
								</Tabs.Trigger>
							</Tabs.List>

							<!-- Tab 1: Calling & Ancestry -->
							<Tabs.Content value="calling" class="pt-3">
								<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
									<div
										class="flex flex-col gap-2 rounded-xl border border-border/60 bg-background/50 p-3.5"
									>
										<div class="flex items-center justify-between">
											<span class="text-xs font-bold tracking-tight uppercase">Playable Race</span>
											<Badge variant="secondary">Hume</Badge>
										</div>
										<p class="text-xs leading-relaxed text-muted-foreground">
											Adaptable and ambitious citizens of the realm with versatile training and
											flexible attribute adjustments.
										</p>
										<div class="mt-auto flex flex-wrap gap-1.5 pt-2">
											<Badge variant="outline" class="font-mono">+2 Any Attribute</Badge>
											<Badge variant="outline">Bonus Trained Skill</Badge>
										</div>
									</div>

									<div
										class="flex flex-col gap-2 rounded-xl border border-border/60 bg-background/50 p-3.5"
									>
										<div class="flex items-center justify-between">
											<span class="text-xs font-bold tracking-tight uppercase">Base Class</span>
											<Badge variant="default">Red Mage</Badge>
										</div>
										<p class="text-xs leading-relaxed text-muted-foreground">
											Versatile duelists weaving martial fencing with Red, White, and Black Magick
											incantations.
										</p>
										<div class="mt-auto flex flex-wrap gap-1.5 pt-2">
											<Badge variant="outline" class="font-mono">HP: 24 + Vit (+5/Lv)</Badge>
											<Badge variant="outline" class="font-mono">MP: 12 + Mnd (+3/Lv)</Badge>
											<Badge variant="outline" class="font-mono">Init: 1d6</Badge>
										</div>
									</div>
								</div>
							</Tabs.Content>

							<!-- Tab 2: Attributes & Derived Defences -->
							<Tabs.Content value="attributes" class="pt-3">
								<div class="flex flex-col gap-3">
									<div class="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
										{#each builderAttributes as attr (attr.abbr)}
											<div
												class="flex flex-col gap-1 rounded-xl border border-border/60 bg-background/50 p-3"
											>
												<div class="flex items-center justify-between">
													<span class="font-mono text-xs font-bold text-primary">{attr.abbr}</span>
													<Badge variant="secondary" class="font-mono">
														{attr.score} ({attr.mod})
													</Badge>
												</div>
												<span class="text-xs font-semibold text-foreground">{attr.name}</span>
												<span class="text-[11px] leading-tight text-muted-foreground">
													{attr.note}
												</span>
											</div>
										{/each}
									</div>

									<div
										class="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-muted/50 px-3.5 py-2.5 text-xs"
									>
										<span class="font-semibold text-foreground">Derived Defences:</span>
										<div class="flex flex-wrap items-center gap-2 font-mono">
											<Badge variant="outline">Fortitude 15</Badge>
											<Badge variant="outline">Reflex 17</Badge>
											<Badge variant="outline">Will 18</Badge>
										</div>
									</div>
								</div>
							</Tabs.Content>

							<!-- Tab 3: Talents, Technicks & Magick -->
							<Tabs.Content value="magick" class="pt-3">
								<div class="flex flex-col gap-2.5">
									<div
										class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3.5 py-2.5"
									>
										<div class="flex flex-col gap-0.5">
											<div class="flex items-center gap-2">
												<span class="text-sm font-bold text-foreground">Crimson Fleche</span>
												<Badge variant="secondary">Technick</Badge>
											</div>
											<span class="text-xs text-muted-foreground">
												Lunging rapier strike that channels arcane momentum into melee accuracy.
											</span>
										</div>
										<Badge variant="outline" class="font-mono">Primary Action</Badge>
									</div>

									<div
										class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3.5 py-2.5"
									>
										<div class="flex flex-col gap-0.5">
											<div class="flex items-center gap-2">
												<span class="text-sm font-bold text-foreground">Veraflare Bolt</span>
												<Badge variant="default">Red Magick</Badge>
											</div>
											<span class="text-xs text-muted-foreground">
												Hurls a lance of scarlet flame; tiered Spellcraft check increases fire
												damage.
											</span>
										</div>
										<Badge variant="outline" class="font-mono">6 MP · Primary</Badge>
									</div>

									<div
										class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3.5 py-2.5"
									>
										<div class="flex flex-col gap-0.5">
											<div class="flex items-center gap-2">
												<span class="text-sm font-bold text-foreground">Twinspell Mastery</span>
												<Badge variant="outline">High Arcana</Badge>
											</div>
											<span class="text-xs text-muted-foreground">
												Metamagick mastery allowing a secondary incantation on the same turn.
											</span>
										</div>
										<Badge variant="outline" class="font-mono">Passive Talent</Badge>
									</div>
								</div>
							</Tabs.Content>

							<!-- Tab 4: Equipage & Bulk -->
							<Tabs.Content value="equipage" class="pt-3">
								<div class="flex flex-col gap-3">
									<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
										<div
											class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
										>
											<div class="flex flex-col">
												<span class="text-sm font-bold text-foreground">Mythril Rapier</span>
												<span class="text-xs text-muted-foreground">Swords · Uncommon</span>
											</div>
											<Badge variant="outline" class="font-mono">1 Bulk</Badge>
										</div>
										<div
											class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
										>
											<div class="flex flex-col">
												<span class="text-sm font-bold text-foreground">Duelist Tabard</span>
												<span class="text-xs text-muted-foreground">Mystic Armour · Common</span>
											</div>
											<Badge variant="outline" class="font-mono">1 Bulk</Badge>
										</div>
										<div
											class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
										>
											<div class="flex flex-col">
												<span class="text-sm font-bold text-foreground">High Ether ×2</span>
												<span class="text-xs text-muted-foreground">Potions · Restores MP</span>
											</div>
											<Badge variant="outline" class="font-mono">2/10 Bulk</Badge>
										</div>
										<div
											class="flex items-center justify-between rounded-xl border border-border/60 bg-background/50 px-3 py-2.5"
										>
											<div class="flex flex-col">
												<span class="text-sm font-bold text-foreground">Red Magick Scroll</span>
												<span class="text-xs text-muted-foreground">Scrolls · Single Cast</span>
											</div>
											<Badge variant="outline" class="font-mono">Light Bulk</Badge>
										</div>
									</div>

									<div
										class="flex items-center justify-between rounded-xl bg-muted/50 px-3.5 py-2.5 text-xs"
									>
										<span class="font-semibold text-foreground">Carrying Capacity (Bulk):</span>
										<span class="font-mono text-muted-foreground">
											2.3 / 7.0 Bulk Encumbrance Limit
										</span>
									</div>
								</div>
							</Tabs.Content>
						</Tabs.Root>
					</Card.Content>

					<Card.Footer
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-4"
					>
						<span class="text-xs text-muted-foreground">
							Build a hero from Level 1 to 20 and bind your sheet directly to any Campaign.
						</span>
						<Button size="xs" href={resolve('/characters/builder')}>
							<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
							Open Character Builder
						</Button>
					</Card.Footer>
				</Card.Root>
			</div>
		</div>
	</section>

	<!-- 5. GHOULAPP-STYLE CLOSING CALL-TO-ACTION BANNER -->
	<section class="relative overflow-hidden py-16 md:py-24">
		<div aria-hidden="true" class="pointer-events-none absolute inset-0 opacity-65"></div>

		<div
			class="relative mx-auto flex w-full max-w-4xl flex-col items-center gap-6 px-4 text-center sm:px-6"
		>
			<Badge variant="secondary">
				<HugeiconsIcon icon={DiceFaces05Icon} strokeWidth={2} data-icon="inline-start" />
				Ready for Your Next Session
			</Badge>

			<h2
				class="max-w-[24ch] font-serif text-3xl font-bold tracking-tight [text-wrap:balance] text-foreground sm:text-4xl lg:text-5xl"
			>
				Gather your party and step into the realm
			</h2>

			<p class="max-w-[52ch] text-base leading-relaxed text-muted-foreground">
				Start a campaign workspace for your table, build a balanced tactical encounter in seconds,
				or explore the complete Last Arc Compendium.
			</p>

			<div
				class="flex w-full flex-col justify-center gap-3 pt-2 sm:w-auto sm:flex-row sm:flex-wrap"
			>
				<Button size="lg" href={resolve('/campaigns')} class="w-full sm:w-auto">
					<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Run a Campaign</span>
				</Button>
				<Button
					variant="secondary"
					size="lg"
					href={resolve('/encounters')}
					class="w-full sm:w-auto"
				>
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Create an Encounter</span>
				</Button>
				<Button variant="outline" size="lg" href={resolve('/compendium')} class="w-full sm:w-auto">
					<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Explore Compendium</span>
				</Button>
			</div>
		</div>
	</section>
</main>
