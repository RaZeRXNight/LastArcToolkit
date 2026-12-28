<script lang="ts">
	import type { SheetSection } from '#lib/characters/sheet/SheetSidebar.svelte';
	import { cn } from '#lib/utils.js';
	import {
		Backpack01Icon,
		BookOpen01Icon,
		Brain02Icon,
		SparklesIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		activeSection: SheetSection;
		onSelectSection: (section: SheetSection) => void;
	}

	let { activeSection, onSelectSection }: Props = $props();

	let activeMobileTab = $derived.by<'combat' | 'skills' | 'equipment' | 'abilities' | 'bio'>(() => {
		if (activeSection === 'actions') {
			return 'combat';
		}
		if (activeSection === 'talents_technicks' || activeSection === 'magick') {
			return 'abilities';
		}
		return activeSection;
	});

	const tabs = [
		{ id: 'combat' as const, target: 'combat' as const, label: 'Combat', icon: Sword01Icon },
		{ id: 'skills' as const, target: 'skills' as const, label: 'Skills', icon: Brain02Icon },
		{ id: 'equipment' as const, target: 'equipment' as const, label: 'Gear', icon: Backpack01Icon },
		{
			id: 'abilities' as const,
			target: 'talents_technicks' as const,
			label: 'Abilities',
			icon: SparklesIcon
		},
		{ id: 'bio' as const, target: 'bio' as const, label: 'Bio', icon: BookOpen01Icon }
	];
</script>

<nav
	aria-label="Character sheet navigation"
	class="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-card/95 px-2 pt-1.5 pb-[max(0.5rem,env(safe-area-inset-bottom))] backdrop-blur supports-[backdrop-filter]:bg-card/90 lg:hidden"
>
	<div class="mx-auto grid w-full max-w-lg grid-cols-5 gap-1">
		{#each tabs as tab (tab.id)}
			{@const isActive = activeMobileTab === tab.id}
			<button
				type="button"
				aria-current={isActive ? 'page' : undefined}
				onclick={() => {
					if (tab.id === 'abilities') {
						if (activeSection !== 'talents_technicks' && activeSection !== 'magick') {
							onSelectSection('talents_technicks');
						}
					} else if (tab.id === 'combat') {
						if (activeSection !== 'combat' && activeSection !== 'actions') {
							onSelectSection('combat');
						}
					} else {
						onSelectSection(tab.target);
					}
				}}
				class={cn(
					'flex min-h-11 min-w-0 flex-col items-center justify-center gap-0.5 rounded-lg px-1 py-1 transition-all duration-150 active:bg-muted/70',
					isActive
						? 'bg-primary/10 font-bold text-primary'
						: 'text-muted-foreground hover:bg-muted/50 hover:text-foreground'
				)}
			>
				<HugeiconsIcon icon={tab.icon} strokeWidth={isActive ? 2.2 : 1.8} class="size-5 shrink-0" />
				<span class="max-w-full truncate text-[11px] leading-tight">{tab.label}</span>
			</button>
		{/each}
	</div>
</nav>
