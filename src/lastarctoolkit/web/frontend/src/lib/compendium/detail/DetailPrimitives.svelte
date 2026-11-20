<script module lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { ArrowRight01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { CATEGORY_MAP } from '#lib/constants.js';
	import { type DCEffect, type ElementType } from '../types.js';

	export function formatKeyLabel(rawKey: string): string {
		return rawKey.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
	}

	export { dcEffectsTable, entityLink, statPill };
</script>

{#snippet statPill(label: string, value: string | number | undefined | null)}
	{#if value !== undefined && value !== null && String(value).trim() !== ''}
		<div
			class="flex min-w-0 flex-col gap-0.5 rounded-lg border border-border bg-muted/40 px-3 py-2"
		>
			<span
				class="wrap-break-words text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
			>
				{label}
			</span>
			<span class="wrap-break-words text-sm font-medium text-foreground">{value}</span>
		</div>
	{/if}
{/snippet}

{#snippet entityLink(
	targetType: ElementType,
	name: string,
	onNavigate?: (targetType: ElementType, name: string) => void,
	suffix?: string
)}
	<Button
		variant="outline"
		size="xs"
		class="h-auto min-h-6 max-w-full py-1 text-left whitespace-normal"
		onclick={() => onNavigate?.(targetType, name)}
		title={`View ${CATEGORY_MAP[targetType].singular}: ${name}`}
	>
		<span class="wrap-break-words">{name}{suffix ? ` (${suffix})` : ''}</span>
		<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
	</Button>
{/snippet}

{#snippet dcEffectsTable(effects: DCEffect[] | undefined)}
	{#if effects && effects.length > 0}
		<div class="flex flex-col gap-2">
			<h4 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
				Check DC Effects
			</h4>
			<div class="overflow-x-auto rounded-lg border border-border">
				<Table.Root>
					<Table.Header>
						<Table.Row class="bg-muted/40">
							<Table.Head class="w-24 text-start font-semibold">DC</Table.Head>
							<Table.Head class="text-start font-semibold">Effect</Table.Head>
						</Table.Row>
					</Table.Header>
					<Table.Body>
						{#each effects as effect (`${effect.dc}-${effect.description}`)}
							<Table.Row>
								<Table.Cell class="align-top font-mono font-semibold">
									<Badge variant="secondary">DC {effect.dc}</Badge>
								</Table.Cell>
								<Table.Cell class="text-sm whitespace-normal">{effect.description}</Table.Cell>
							</Table.Row>
						{/each}
					</Table.Body>
				</Table.Root>
			</div>
		</div>
	{/if}
{/snippet}
