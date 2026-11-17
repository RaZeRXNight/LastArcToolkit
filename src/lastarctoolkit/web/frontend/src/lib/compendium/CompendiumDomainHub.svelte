<script module lang="ts">
	import {
		Award01Icon,
		Book02Icon,
		Compass01Icon,
		CrownIcon,
		FlashIcon,
		MagicWand01Icon,
		MusicNote01Icon,
		Shield01Icon,
		SkullIcon,
		SparklesIcon,
		Sword01Icon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import type { IconSvgElement } from '@hugeicons/svelte';
	import type { ElementType } from './types.js';

	export const CATEGORY_ICONS: Record<ElementType, IconSvgElement> = {
		classes: CrownIcon,
		races: UserGroupIcon,
		skills: Compass01Icon,
		technicks: Sword01Icon,
		performances: MusicNote01Icon,
		magick: MagicWand01Icon,
		magick_schools: Book02Icon,
		high_arcana: SparklesIcon,
		equipage: Shield01Icon,
		monsters: SkullIcon
	};

	const DOMAIN_ICONS: Record<string, IconSvgElement> = {
		character: Award01Icon,
		magick: FlashIcon,
		equipment: Shield01Icon,
		bestiary: SkullIcon
	};
</script>

<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Collapsible from '#lib/components/ui/collapsible/index.js';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { COMPENDIUM_CATEGORIES, COMPENDIUM_DOMAINS } from './types.js';

	interface Props {
		open: boolean;
		activeType: ElementType;
		onSelectCategory: (type: ElementType) => void;
	}

	let { open = $bindable(true), activeType, onSelectCategory }: Props = $props();
</script>

<Collapsible.Root bind:open>
	<Collapsible.Content>
		<section
			aria-label="Compendium Domains"
			class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4"
		>
			{#each COMPENDIUM_DOMAINS as domain (domain.id)}
				{@const domainCategories = COMPENDIUM_CATEGORIES.filter((c) => c.domain === domain.id)}
				{@const DomainIcon = DOMAIN_ICONS[domain.id]}
				<Card.Root class="flex flex-col justify-between py-4">
					<Card.Header class="px-4 py-0">
						<div class="flex items-center gap-2.5">
							<div
								class="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary"
							>
								<HugeiconsIcon icon={DomainIcon} strokeWidth={2} class="size-4" />
							</div>
							<div class="min-w-0">
								<Card.Title class="text-sm font-bold">{domain.title}</Card.Title>
								<Card.Description class="line-clamp-1 text-xs">
									{domain.subtitle}
								</Card.Description>
							</div>
						</div>
					</Card.Header>
					<Card.Content class="flex flex-wrap gap-1.5 px-4 pt-3 pb-0">
						{#each domainCategories as cat (cat.type)}
							{@const CatIcon = CATEGORY_ICONS[cat.type]}
							{@const isSelected = activeType === cat.type}
							<Button
								variant={isSelected ? 'default' : 'outline'}
								size="xs"
								onclick={() => onSelectCategory(cat.type)}
							>
								<HugeiconsIcon icon={CatIcon} strokeWidth={2} data-icon="inline-start" />
								<span>{cat.label}</span>
							</Button>
						{/each}
					</Card.Content>
				</Card.Root>
			{/each}
		</section>
	</Collapsible.Content>
</Collapsible.Root>
