<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import {
		BookOpen01Icon,
		Cancel01Icon,
		Layers01Icon,
		Moon02Icon,
		Search01Icon,
		Sun03Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		categoryLabel: string;
		searchQuery: string;
		hubOpen: boolean;
		isDark: boolean;
		onSearchInput: (value: string) => void;
		onClearSearch: () => void;
		onToggleHub: () => void;
		onToggleTheme: (dark: boolean) => void;
	}

	let {
		categoryLabel,
		searchQuery,
		hubOpen,
		isDark,
		onSearchInput,
		onClearSearch,
		onToggleHub,
		onToggleTheme
	}: Props = $props();
</script>

<header
	class="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80"
>
	<div
		class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6"
	>
		<div class="flex items-center gap-3">
			<div
				class="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-xs"
			>
				<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-5" />
			</div>
			<div class="flex flex-col">
				<div class="flex items-center gap-2">
					<span class="text-base font-bold tracking-tight">Last Arc Nexus</span>
					<Badge variant="secondary">Compendium</Badge>
				</div>
				<span class="hidden text-xs text-muted-foreground sm:inline">
					Rules, Bestiary, Classes, Magick & Equipment Reference
				</span>
			</div>
		</div>

		<!-- Global Search & View Controls -->
		<div class="flex flex-1 items-center justify-end gap-2 sm:max-w-xl">
			<InputGroup.Root class="max-w-md flex-1">
				<InputGroup.Addon align="inline-start">
					<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
				</InputGroup.Addon>
				<InputGroup.Input
					type="search"
					placeholder={`Search ${categoryLabel.toLowerCase()} by name or text...`}
					value={searchQuery}
					oninput={(e) => onSearchInput(e.currentTarget.value)}
					aria-label={`Search ${categoryLabel}`}
				/>
				{#if searchQuery}
					<InputGroup.Addon align="inline-end">
						<InputGroup.Button
							size="icon-xs"
							variant="ghost"
							onclick={onClearSearch}
							aria-label="Clear search"
						>
							<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
						</InputGroup.Button>
					</InputGroup.Addon>
				{/if}
			</InputGroup.Root>

			<Button
				variant={hubOpen ? 'secondary' : 'outline'}
				size="sm"
				onclick={onToggleHub}
				class="shrink-0"
			>
				<HugeiconsIcon icon={Layers01Icon} strokeWidth={2} data-icon="inline-start" />
				<span class="hidden sm:inline">Categories</span>
			</Button>

			<label
				class="btn swap btn-circle swap-rotate btn-ghost btn-sm shrink-0"
				aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
				title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
			>
				<input
					type="checkbox"
					value="dark"
					class="theme-controller"
					checked={isDark}
					onchange={(e) => onToggleTheme(e.currentTarget.checked)}
				/>
				<span class="swap-on flex items-center justify-center">
					<HugeiconsIcon icon={Sun03Icon} strokeWidth={2} class="size-4" />
				</span>
				<span class="swap-off flex items-center justify-center">
					<HugeiconsIcon icon={Moon02Icon} strokeWidth={2} class="size-4" />
				</span>
			</label>
		</div>
	</div>
</header>
