<script module lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import { expandCompendiumEntityLinks, type DCEffect, type ElementType } from '../types.js';

	export function formatKeyLabel(rawKey: string): string {
		return rawKey.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
	}

	export { dcEffectsTable, entityLink, statPill };
</script>

{#snippet statPill(label: string, value: string | number | undefined | null, pillClass?: string)}
	{#if value !== undefined && value !== null && String(value).trim() !== ''}
		<div class={cn('stat-pill', pillClass)}>
			<span class="field-eyebrow text-wrap wrap-break-word">{label}</span>
			<span class="text-sm font-medium text-wrap wrap-break-word text-foreground">{value}</span>
		</div>
	{/if}
{/snippet}

{#snippet entityLink(
	targetType: ElementType,
	name: string,
	suffix?: string,
	sourceId?: string | null
)}
	{@const links = expandCompendiumEntityLinks(targetType, name)}
	{#each links as link, idx (`${link.target}-${link.label}-${idx}`)}
		<CompendiumItemLink
			type={targetType}
			target={link.target}
			{sourceId}
			title={`View ${CATEGORY_MAP[targetType].singular}: ${link.target}`}
			class="dossier-inline-link max-w-full text-sm text-wrap wrap-break-word"
		>
			{link.label}{suffix && idx === links.length - 1 ? ` (${suffix})` : ''}
		</CompendiumItemLink>
	{/each}
{/snippet}

{#snippet dcEffectsTable(effects: DCEffect[] | undefined)}
	{#if effects && effects.length > 0}
		<div class="flex min-w-0 flex-col gap-2">
			<h4 class="section-eyebrow section-eyebrow--muted">Check DC Effects</h4>
			<div class="overflow-x-auto rounded-lg border border-border">
				<Table.Root>
					<Table.Header>
						<Table.Row class="bg-muted/40">
							<Table.Head class="w-24 text-start font-semibold">DC</Table.Head>
							<Table.Head class="text-start font-semibold">Effect</Table.Head>
						</Table.Row>
					</Table.Header>
					<Table.Body>
						{#each effects as effect, idx (`${effect.dc}-${idx}`)}
							<Table.Row>
								<Table.Cell class="align-top font-mono font-semibold">
									<Badge variant="secondary">DC {effect.dc}</Badge>
								</Table.Cell>
								<Table.Cell class="text-sm text-wrap wrap-break-word whitespace-normal">
									{effect.description}
								</Table.Cell>
							</Table.Row>
						{/each}
					</Table.Body>
				</Table.Root>
			</div>
		</div>
	{/if}
{/snippet}
