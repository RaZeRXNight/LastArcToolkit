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
			eyebrow: '9 Categories',
			title: 'Compendium',
			description:
				'Instant lookup across Monsters, Races, Classes, Equipage, Skills, Technicks, Performances, Magick, and High Arcana. Free without an account.',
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
		content="Instant Last Arc RPG rules lookup across all 9 compendium categories, plus live character sheets, APL encounter tracking, and campaign management."
	/>
</svelte:head>

<div class="flex flex-1 flex-col justify-between">
	<main
		class="mx-auto flex w-full max-w-7xl flex-1 flex-col justify-center gap-10 px-4 py-10 sm:gap-12 sm:px-6 sm:py-16"
	>
		<!-- Centered Minimal Masthead & Immediate Compendium Search -->
		<section
			aria-labelledby="command-index-heading"
			class="mx-auto flex w-full max-w-3xl flex-col items-center gap-4 text-center sm:gap-5"
		>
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
				Browse all 9 compendium categories free without an account, or launch your character
				builder, APL encounter tracker, and campaign roster.
			</p>

			<!-- Global Compendium Search Bar -->
			<form
				onsubmit={handleQuickSearchSubmit}
				role="search"
				aria-label="Search the Last Arc Compendium"
				class="flex w-full flex-col items-stretch gap-2.5 pt-1 sm:flex-row sm:items-center"
			>
				<label class="relative flex flex-1 items-center">
					<HugeiconsIcon
						icon={Search01Icon}
						strokeWidth={2}
						class="pointer-events-none absolute left-3.5 size-4 text-muted-foreground"
					/>
					<input
						bind:this={searchInputRef}
						id="global-compendium-search"
						type="search"
						bind:value={searchQuery}
						placeholder={activePlaceholder}
						aria-label="Search the Last Arc Compendium"
						class="h-11 w-full rounded-md border border-border bg-card pr-4 pl-10 text-sm text-foreground transition-colors placeholder:text-muted-foreground/70 focus:border-primary focus:ring-2 focus:ring-ring/40 focus:outline-none"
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
						class={cn(
							'rounded-full border px-3 py-1 text-xs font-medium transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
							isSelected
								? 'border-primary bg-primary text-primary-foreground'
								: 'border-border bg-card text-muted-foreground hover:border-secondary hover:text-foreground dark:hover:border-accent dark:hover:text-accent'
						)}
					>
						{cat.label}
					</button>
				{/each}
			</div>
		</section>

		<!-- Quiet 4-Column Typographic Module Index -->
		<section
			aria-label="Core Modules"
			class="grid grid-cols-1 items-stretch border-t border-border pt-8 md:grid-cols-2 lg:grid-cols-4"
		>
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
	<footer class="border-t border-border">
		<div
			class="mx-auto flex w-full max-w-7xl flex-col items-center justify-between gap-2 px-4 py-4 text-center sm:flex-row sm:px-6 sm:text-left"
		>
			<span class="text-xs text-muted-foreground">
				Last Arc Nexus · Analogue Tactics Companion
			</span>
			<span class="font-mono text-xs text-muted-foreground tabular-nums">
				SRD Lookup Free · No Account Required
			</span>
		</div>
	</footer>
</div>
