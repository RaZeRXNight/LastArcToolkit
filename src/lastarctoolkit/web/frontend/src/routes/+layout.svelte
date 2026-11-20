<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import AuthSheet from '#lib/auth/AuthSheet.svelte';
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		CATEGORY_ICONS,
		COMPENDIUM_CATEGORIES,
		COMPENDIUM_DOMAINS,
		DOMAIN_ICONS,
		isElementType,
		type ElementType
	} from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as NavigationMenu from '#lib/components/ui/navigation-menu/index.js';
	import { cn } from '#lib/utils.js';
	import {
		BookOpen01Icon,
		Login01Icon,
		Moon02Icon,
		Sun03Icon,
		Sword01Icon,
		UserCircleIcon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import type { LayoutProps } from './$types';
	import './layout.css';

	let { children }: LayoutProps = $props();

	let isDark = $state(true);
	let isMobileNav = $state(false);
	let navMenuValue = $state('');
	let domainSubValue = $state('');

	let activeType = $derived.by<ElementType | null>(() => {
		const urlType = page.url.searchParams.get('type');
		return isElementType(urlType) ? urlType : null;
	});

	let activeDomain = $derived(
		COMPENDIUM_CATEGORIES.find((c) => c.type === activeType)?.domain ?? null
	);

	function closeNavMenus() {
		navMenuValue = '';
		domainSubValue = '';
	}

	function applyTheme(dark: boolean) {
		isDark = dark;
		if (typeof document !== 'undefined') {
			document.documentElement.classList.toggle('dark', dark);
			document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
		}
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem('theme', dark ? 'dark' : 'light');
		}
	}

	onMount(() => {
		const savedTheme = localStorage.getItem('theme');
		const prefersDark = savedTheme ? savedTheme === 'dark' : true;
		applyTheme(prefersDark);
		void authState.refreshSession();

		const mediaQuery = window.matchMedia('(max-width: 767px), (hover: none)');
		isMobileNav = mediaQuery.matches;
		const handleMediaChange = (e: MediaQueryListEvent) => {
			isMobileNav = e.matches;
		};
		mediaQuery.addEventListener('change', handleMediaChange);
		return () => mediaQuery.removeEventListener('change', handleMediaChange);
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="min-h-dvh w-full scroll-pt-20 bg-background text-foreground">
	<header
		class="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80"
	>
		<div
			class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-3 sm:gap-4 sm:px-6"
		>
			<div class="flex flex-wrap items-center gap-3 sm:gap-6">
				<a href={resolve('/')} class="flex items-center gap-3 outline-none">
					<div
						class="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-xs"
					>
						<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-5" />
					</div>
					<div class="flex flex-col">
						<div class="flex items-center gap-2">
							<span class="text-base font-bold tracking-tight">Last Arc Nexus</span>
							<Badge variant="secondary" class="hidden sm:inline-flex">Compendium</Badge>
						</div>
						<span class="hidden text-xs text-muted-foreground sm:inline">
							Rules, Bestiary, Classes, Magick & Equipment Reference
						</span>
					</div>
				</a>

				<NavigationMenu.Root
					viewport={false}
					delayDuration={0}
					skipDelayDuration={0}
					bind:value={navMenuValue}
					onValueChange={(v) => {
						if (!v) domainSubValue = '';
					}}
					class="static sm:relative"
				>
					<NavigationMenu.List>
						<NavigationMenu.Item
							value="compendium"
							openOnHover={!isMobileNav}
							class="static sm:relative"
						>
							<NavigationMenu.Trigger class="gap-1.5">
								<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-4" />
								<span>Compendium</span>
							</NavigationMenu.Trigger>

							<NavigationMenu.Content
								class="absolute inset-x-3 top-full left-auto mt-1.5 max-h-[calc(100dvh-4.5rem)] w-auto p-2 group-data-[viewport=false]/navigation-menu:overflow-y-auto sm:inset-x-auto sm:left-0 sm:max-h-[calc(100dvh-5rem)] md:max-h-none md:group-data-[viewport=false]/navigation-menu:overflow-visible"
							>
								<NavigationMenu.Sub orientation="vertical" bind:value={domainSubValue}>
									<NavigationMenu.List
										class="flex w-full flex-col items-stretch justify-start gap-1 sm:w-80"
									>
										{#each COMPENDIUM_DOMAINS as domain (domain.id)}
											{@const domainCategories = COMPENDIUM_CATEGORIES.filter(
												(c) => c.domain === domain.id
											)}
											{@const DomainIcon = DOMAIN_ICONS[domain.id]}
											{@const isDomainActive = activeDomain === domain.id}

											<NavigationMenu.Item
												value={domain.id}
												openOnHover={!isMobileNav}
												class="w-full"
											>
												{#if domainCategories.length === 1}
													{@const singleCategory = domainCategories[0]}
													<NavigationMenu.Link
														href={resolve(`/compendium?type=${singleCategory.type}`)}
														active={isDomainActive}
														onpointerenter={(e) => {
															if (e.pointerType === 'mouse' && !isMobileNav) {
																domainSubValue = '';
															}
														}}
														onclick={closeNavMenus}
														class={cn(
															'flex h-auto w-full items-start gap-2.5 rounded-xl px-3 py-2.5 text-left',
															isDomainActive && 'bg-muted/60'
														)}
													>
														<div
															class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary"
														>
															<HugeiconsIcon icon={DomainIcon} strokeWidth={2} class="size-4" />
														</div>
														<div class="flex min-w-0 flex-1 flex-col gap-0.5">
															<span class="text-sm leading-tight font-bold text-foreground">
																{domain.title}
															</span>
															<span
																class="line-clamp-2 text-xs leading-snug font-normal whitespace-normal text-muted-foreground"
															>
																{domain.subtitle}
															</span>
														</div>
													</NavigationMenu.Link>
												{:else}
													<NavigationMenu.Trigger
														onpointerenter={(e) => {
															if (e.pointerType === 'mouse' && !isMobileNav) {
																domainSubValue = domain.id;
															}
														}}
														class={cn(
															'flex h-auto w-full items-start justify-between gap-2.5 rounded-xl px-3 py-2.5 text-left [&>svg:last-child]:mt-1 [&>svg:last-child]:shrink-0 md:[&>svg:last-child]:-rotate-90 md:[&>svg:last-child]:group-data-open/navigation-menu-trigger:-rotate-90',
															isDomainActive && 'bg-muted/60'
														)}
													>
														<div class="flex min-w-0 flex-1 items-start gap-2.5">
															<div
																class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary"
															>
																<HugeiconsIcon icon={DomainIcon} strokeWidth={2} class="size-4" />
															</div>
															<div class="flex min-w-0 flex-1 flex-col gap-0.5">
																<span class="text-sm leading-tight font-bold text-foreground">
																	{domain.title}
																</span>
																<span
																	class="line-clamp-2 text-xs leading-snug font-normal whitespace-normal text-muted-foreground"
																>
																	{domain.subtitle}
																</span>
															</div>
														</div>
													</NavigationMenu.Trigger>

													<NavigationMenu.Content
														class="top-full left-0 mt-1 w-full p-2.5 group-data-[viewport=false]/navigation-menu:overflow-visible group-data-[viewport=false]/navigation-menu:bg-muted/30 group-data-[viewport=false]/navigation-menu:shadow-none before:pointer-events-auto before:invisible md:top-0 md:left-full md:mt-0 md:ml-3 md:w-108 md:group-data-[viewport=false]/navigation-menu:top-0 md:group-data-[viewport=false]/navigation-menu:mt-0 md:group-data-[viewport=false]/navigation-menu:bg-popover md:group-data-[viewport=false]/navigation-menu:shadow-2xl md:before:visible md:before:absolute md:before:top-0 md:before:-left-1.5 md:before:h-full md:before:w-1.5"
													>
														<div
															class="mb-2 flex items-center justify-between px-2 pt-0.5 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
														>
															<span>{domain.title}</span>
															<span class="font-normal text-muted-foreground/70">
																{domainCategories.length} categories
															</span>
														</div>
														<ul class="grid grid-cols-1 gap-1 sm:grid-cols-2">
															{#each domainCategories as cat, idx (cat.type)}
																{@const CatIcon = CATEGORY_ICONS[cat.type]}
																{@const isCatActive = activeType === cat.type}
																{@const isFeatured = domainCategories.length % 2 === 1 && idx === 0}
																<li class={cn(isFeatured && 'sm:col-span-2')}>
																	<NavigationMenu.Link
																		href={resolve(`/compendium?type=${cat.type}`)}
																		active={isCatActive}
																		onclick={closeNavMenus}
																		class="flex items-center gap-2.5 rounded-xl px-2.5 py-2"
																	>
																		<div
																			class={cn(
																				'flex size-7 shrink-0 items-center justify-center rounded-md',
																				isCatActive
																					? 'bg-primary text-primary-foreground'
																					: 'bg-primary/10 text-primary'
																			)}
																		>
																			<HugeiconsIcon
																				icon={CatIcon}
																				strokeWidth={2}
																				class="size-4"
																			/>
																		</div>
																		<div class="flex min-w-0 flex-1 flex-col gap-0.5">
																			<span
																				class="truncate text-sm leading-none font-semibold text-foreground"
																			>
																				{cat.label}
																			</span>
																			<span
																				class="truncate text-xs leading-tight text-muted-foreground"
																			>
																				{cat.subtitle}
																			</span>
																		</div>
																	</NavigationMenu.Link>
																</li>
															{/each}
														</ul>
													</NavigationMenu.Content>
												{/if}
											</NavigationMenu.Item>
										{/each}
									</NavigationMenu.List>
								</NavigationMenu.Sub>
							</NavigationMenu.Content>
						</NavigationMenu.Item>

						<NavigationMenu.Item value="encounters">
							<NavigationMenu.Link
								href={resolve('/encounters')}
								active={page.url.pathname.startsWith('/encounters')}
								onclick={closeNavMenus}
								class={cn(
									'flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium',
									page.url.pathname.startsWith('/encounters') && 'bg-muted/60 font-bold'
								)}
							>
								<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4" />
								<span>Encounters</span>
							</NavigationMenu.Link>
						</NavigationMenu.Item>

						<NavigationMenu.Item value="campaigns">
							<NavigationMenu.Link
								href={resolve('/campaigns')}
								active={page.url.pathname.startsWith('/campaigns')}
								onclick={closeNavMenus}
								class={cn(
									'flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium',
									page.url.pathname.startsWith('/campaigns') && 'bg-muted/60 font-bold'
								)}
							>
								<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-4" />
								<span>Campaigns</span>
							</NavigationMenu.Link>
						</NavigationMenu.Item>
					</NavigationMenu.List>
				</NavigationMenu.Root>
			</div>

			<div class="flex items-center gap-2">
				{#if authState.isAuthenticated && authState.user}
					<Button
						variant="outline"
						size="sm"
						onclick={() => authState.openSheet('sign-in')}
						aria-label="Manage account"
					>
						<HugeiconsIcon icon={UserCircleIcon} strokeWidth={2} data-icon="inline-start" />
						<span class="max-w-28 truncate">{authState.user.name}</span>
					</Button>
				{:else}
					<Button
						variant="outline"
						size="sm"
						onclick={() => authState.openSheet('sign-in')}
						aria-label="Sign in"
					>
						<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Sign In</span>
					</Button>
				{/if}

				<Button
					variant="ghost"
					size="icon-sm"
					onclick={() => applyTheme(!isDark)}
					aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
					title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
				>
					<HugeiconsIcon icon={isDark ? Sun03Icon : Moon02Icon} strokeWidth={2} />
				</Button>
			</div>
		</div>
	</header>

	{@render children()}

	<AuthSheet />
</div>
