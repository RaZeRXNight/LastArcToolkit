<script lang="ts">
	import * as Table from '#lib/components/ui/table/index.js';
	import { cn } from '#lib/utils.js';
	import { WEAPON_RANGE_ORDER, WEAPON_RANGE_TABLE } from './weaponRanges.js';

	interface Props {
		class?: string;
	}

	let { class: className }: Props = $props();
</script>

<div class={cn('flex min-w-0 flex-col gap-2', className)}>
	<div class="flex items-baseline justify-between gap-2">
		<span class="text-xs font-bold tracking-wider text-foreground uppercase">
			Weapon Range Penalties
		</span>
		<span class="font-mono text-[10px] text-muted-foreground">Distances in squares</span>
	</div>

	<div class="overflow-x-auto rounded-lg border border-border">
		<Table.Root class="text-xs">
			<Table.Header class="bg-muted/50">
				<Table.Row class="hover:bg-transparent">
					<Table.Head class="h-8 px-2 text-[11px] font-semibold">Size</Table.Head>
					<Table.Head class="h-8 px-2 text-center text-[11px] font-semibold">
						Point-Blank
						<span class="block font-mono text-[9px] font-normal text-muted-foreground">
							No Penalty
						</span>
					</Table.Head>
					<Table.Head class="h-8 px-2 text-center text-[11px] font-semibold">
						Short
						<span class="block font-mono text-[9px] font-normal text-muted-foreground">-2</span>
					</Table.Head>
					<Table.Head class="h-8 px-2 text-center text-[11px] font-semibold">
						Mid
						<span class="block font-mono text-[9px] font-normal text-muted-foreground">-5</span>
					</Table.Head>
					<Table.Head class="h-8 px-2 text-center text-[11px] font-semibold">
						Long
						<span class="block font-mono text-[9px] font-normal text-muted-foreground">-10</span>
					</Table.Head>
				</Table.Row>
			</Table.Header>
			<Table.Body>
				{#each WEAPON_RANGE_ORDER as cat (cat)}
					{@const profile = WEAPON_RANGE_TABLE[cat]}
					<Table.Row>
						<Table.Cell class="px-2 py-1.5 font-semibold text-foreground">
							{profile.label}
						</Table.Cell>
						{#each profile.bands as band (band.id)}
							<Table.Cell class="px-2 py-1.5 text-center font-mono text-[11px] tabular-nums">
								{band.rangeText}
							</Table.Cell>
						{/each}
					</Table.Row>
				{/each}
			</Table.Body>
		</Table.Root>
	</div>
</div>
