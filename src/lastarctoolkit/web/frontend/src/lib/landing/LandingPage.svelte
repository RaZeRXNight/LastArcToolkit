<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { isElementType, type ElementType } from '#lib/compendium/types.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { CATEGORY_MAP, COMPENDIUM_CATEGORIES } from '#lib/constants.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowRight01Icon,
		BookOpen01Icon,
		DiscordIcon,
		GithubIcon,
		Search01Icon,
		Sword01Icon,
		UserGroupIcon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';

	let searchQuery = $state('');
	let selectedType = $state<ElementType | null>(null);
	let searchInputRef = $state<HTMLInputElement | null>(null);

	let activePlaceholder = $derived(
		selectedType
			? `Search ${CATEGORY_MAP[selectedType].label}...`
			: 'Search Monsters, Races, Classes, Equipage, Magick...'
	);

	let coreModules = $derived([
		{
			id: 'compendium',
			eyebrow: `${COMPENDIUM_CATEGORIES.length} Categories`,
			title: 'Compendium',
			description:
				'Instant lookup across Monsters, Aeons & Primals, Races, Classes, Equipage, Skills, Technicks, Performances, Magick, and High Arcana. Free without an account.',
			cta: 'Browse Rules',
			href: '/compendium' as const,
			icon: BookOpen01Icon
		},
		{
			id: 'characters',
			eyebrow:
				characterVault.localCount > 0
					? `${characterVault.localCount} Local ${characterVault.localCount === 1 ? 'Hero' : 'Heroes'} · Offline Ready`
					: 'Local Vault · Offline Ready',
			title: 'Characters',
			description:
				'Guided Character Builder and living character sheets stored locally in your browser vault with real-time HP, MP, defences, and gear tracking.',
			cta: characterVault.localCount > 0 ? 'Open Local Roster' : 'Open Roster',
			href: '/characters' as const,
			icon: UserIcon
		},
		{
			id: 'encounters',
			eyebrow: '1d4–1d12 Initiative',
			title: 'Encounters',
			description:
				'APL-balanced encounter builder and live variable-die initiative, HP/MP, and condition tracker for combat rounds.',
			cta: 'Launch Tracker',
			href: '/encounters' as const,
			icon: Sword01Icon
		},
		{
			id: 'campaigns',
			eyebrow: 'Party & Rules',
			title: 'Campaigns',
			description:
				'Manage your party roster, allowed rulebooks, and linked encounters from one shared Storyteller ledger.',
			cta: 'View Campaigns',
			href: '/campaigns' as const,
			icon: UserGroupIcon
		}
	] as const);

	function selectCategoryPill(type: ElementType) {
		selectedType = selectedType === type ? null : type;
		searchInputRef?.focus();
	}

	function handleQuickSearchSubmit(e: SubmitEvent) {
		e.preventDefault();
		const targetType: ElementType = selectedType ?? 'monsters';
		const trimmed = searchQuery.trim();
		const typeParam = encodeURIComponent(targetType);
		const target = trimmed
			? resolve(`/compendium?type=${typeParam}&query=${encodeURIComponent(trimmed)}`)
			: resolve(`/compendium?type=${typeParam}`);
		void goto(target);
	}

	onMount(() => {
		void characterVault.init();
		const urlType = page.url.searchParams.get('type');
		if (isElementType(urlType)) {
			const qs = page.url.searchParams.toString();
			void goto(resolve(qs ? `/compendium?${qs}` : '/compendium'), { replace: true });
		}
	});
</script>

<svelte:head>
	<title>Last Arc Nexus — Search-First Command Index</title>
	<meta
		name="description"
		content={`Instant Last Arc RPG rules lookup across all ${COMPENDIUM_CATEGORIES.length} compendium categories, plus live character sheets, APL encounter tracking, and campaign management.`}
	/>
</svelte:head>

<div class="page-shell">
	<main class="page-container landing-main">
		<!-- Centered Minimal Masthead & Immediate Compendium Search -->
		<section aria-labelledby="command-index-heading" class="landing-masthead">
			<p class="font-mono text-xs tracking-wider text-secondary uppercase dark:text-accent">
				Last Arc Analogue Tactics · Tabletop Companion
			</p>

			<h1
				id="command-index-heading"
				class="font-serif text-3xl leading-tight font-bold tracking-tight text-balance text-foreground sm:text-4xl lg:text-5xl"
			>
				Instant rules lookup and live session control.
			</h1>

			<p class="max-w-prose text-sm leading-relaxed text-pretty text-muted-foreground sm:text-base">
				Browse all {COMPENDIUM_CATEGORIES.length} compendium categories free without an account, or launch
				your character builder, APL encounter tracker, and campaign roster.
			</p>

			<!-- Global Compendium Search Bar -->
			<form
				onsubmit={handleQuickSearchSubmit}
				role="search"
				aria-label="Search the Last Arc Compendium"
				class="flex w-full flex-col items-stretch gap-2.5 pt-1 sm:flex-row sm:items-center"
			>
				<label class="search-field flex-1">
					<HugeiconsIcon
						icon={Search01Icon}
						strokeWidth={2}
						class="search-field-icon left-3.5 size-4"
					/>
					<input
						bind:this={searchInputRef}
						id="global-compendium-search"
						type="search"
						bind:value={searchQuery}
						placeholder={activePlaceholder}
						aria-label="Search the Last Arc Compendium"
						class="search-field-input search-field-input--lg"
					/>
				</label>

				<Button type="submit" size="lg" class="h-11 shrink-0 px-6">
					<span>Search Compendium</span>
				</Button>
			</form>

			<!-- 9 Rulebook Category Quick-Filters -->
			<div
				role="group"
				aria-label="Compendium quick-filters"
				class="flex flex-wrap items-center justify-center gap-2 pt-1"
			>
				{#each COMPENDIUM_CATEGORIES as cat (cat.type)}
					{@const isSelected = selectedType === cat.type}
					<button
						type="button"
						aria-pressed={isSelected}
						onclick={() => selectCategoryPill(cat.type)}
						class={cn('filter-pill', isSelected && 'filter-pill--active')}
					>
						{cat.label}
					</button>
				{/each}
			</div>
		</section>

		<!-- Quiet 4-Column Typographic Module Index -->
		<section aria-label="Core Modules" class="landing-modules-grid">
			{#each coreModules as mod, idx (mod.id)}
				{@const ModIcon = mod.icon}
				<a
					href={resolve(mod.href)}
					class={cn(
						'group flex flex-col justify-between gap-4 py-5 transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none md:px-5 lg:py-2',
						idx < coreModules.length - 1 && 'border-b border-border lg:border-b-0',
						idx % 2 === 0 && 'md:border-r md:border-border',
						idx >= 2 && 'md:border-b-0',
						idx < coreModules.length - 1 && 'lg:border-r lg:border-border',
						idx === 0 && 'lg:pl-0',
						idx === coreModules.length - 1 && 'lg:pr-0'
					)}
				>
					<div class="flex flex-col gap-2">
						<div class="flex items-center justify-between gap-2">
							<span class="font-mono text-xs text-secondary tabular-nums dark:text-accent">
								{mod.eyebrow}
							</span>
							<HugeiconsIcon
								icon={ModIcon}
								strokeWidth={1.75}
								class="size-4 text-muted-foreground transition-colors duration-150 group-hover:text-primary"
							/>
						</div>
						<h2
							class="font-serif text-lg font-bold tracking-tight text-foreground transition-colors duration-150 group-hover:text-primary"
						>
							{mod.title}
						</h2>
						<p class="text-xs leading-relaxed text-pretty text-muted-foreground sm:text-sm">
							{mod.description}
						</p>
					</div>

					<span
						class="inline-flex items-center gap-1.5 text-sm font-semibold text-secondary transition-colors duration-150 group-hover:text-primary dark:text-accent dark:group-hover:text-primary"
					>
						<span>{mod.cta}</span>
						<HugeiconsIcon
							icon={ArrowRight01Icon}
							strokeWidth={2}
							class="size-4 transition-transform duration-150 group-hover:translate-x-0.5"
						/>
					</span>
				</a>
			{/each}
		</section>
	</main>

	<!-- Minimal Footer -->
	<footer class="page-footer">
		<div class="page-container flex flex-col gap-2 py-4">
			<div
				class="flex flex-col items-center justify-between gap-2 text-center sm:flex-row sm:text-left"
			>
				<span class="text-xs text-muted-foreground">
					Last Arc Nexus · Analogue Tactics Companion
				</span>
				<span class="font-mono text-xs text-muted-foreground tabular-nums">
					SRD Lookup Free · No Account Required
				</span>
			</div>

			<div
				class="flex flex-col items-center justify-between gap-2 text-center sm:flex-row sm:text-left"
			>
				<p class="text-xs text-muted-foreground">
					Credit to the <span class="font-medium text-foreground/80"
						>Last Arc: Tactics Analogue</span
					> team for creating the Last Arc TTRPG system and rulebooks.
				</p>

				<nav
					aria-label="Community and project links"
					class="flex shrink-0 flex-wrap items-center justify-center gap-4"
				>
					<a
						href="https://discord.gg/cFJCJCRvvK"
						target="_blank"
						rel="external noopener noreferrer"
						class="inline-flex items-center gap-1.5 rounded-md py-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
					>
						<HugeiconsIcon icon={DiscordIcon} strokeWidth={1.75} class="size-4 shrink-0" />
						<span>Last Arc Discord</span>
					</a>

					<a
						href="https://github.com/RaZeRXNight/LastArcToolkit"
						target="_blank"
						rel="external noopener noreferrer"
						aria-label="Last Arc Toolkit on GitHub"
						title="Last Arc Toolkit on GitHub"
						class="inline-flex items-center gap-1.5 rounded-md py-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
					>
						<HugeiconsIcon icon={GithubIcon} strokeWidth={1.75} class="size-4 shrink-0" />
						<span>GitHub</span>
					</a>
				</nav>
			</div>
		</div>
	</footer>
</div>
