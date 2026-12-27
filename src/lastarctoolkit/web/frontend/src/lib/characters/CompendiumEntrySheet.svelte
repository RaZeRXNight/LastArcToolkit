<script module lang="ts">
	import { normalizeCompendiumReferenceName, slugifyEntryName } from '#lib/compendium/types.js';

	export function resolveSkillCompendiumEntry(
		skillOrName: ComputedSkillEntry | SkillOption | string,
		options: CharacterBuilderOptions
	): SkillEntry {
		const name = typeof skillOrName === 'string' ? skillOrName : skillOrName.name;
		const low = name.trim().toLowerCase();
		const normalizedLow = normalizeCompendiumReferenceName('skills', name).toLowerCase();

		const matched =
			options.skills.find((s) => s.name.toLowerCase() === low) ??
			options.skills.find((s) => s.name.toLowerCase() === normalizedLow);

		if (matched) {
			return {
				name,
				slug: slugifyEntryName(matched.name),
				attribute: matched.attribute,
				trained_only: matched.trained_only,
				armour_check_penalty: matched.armour_check_penalty,
				classes: matched.classes,
				description:
					typeof skillOrName !== 'string' && skillOrName.description
						? skillOrName.description
						: matched.description,
				actions: matched.actions,
				additional: matched.additional,
				time: matched.time,
				retry: matched.retry
			};
		}

		if (typeof skillOrName !== 'string') {
			return {
				name: skillOrName.name,
				slug: slugifyEntryName(normalizedLow || skillOrName.name),
				attribute: skillOrName.attribute,
				trained_only: skillOrName.trained_only,
				armour_check_penalty: skillOrName.armour_check_penalty,
				description: skillOrName.description
			};
		}

		return { name, slug: slugifyEntryName(normalizedLow || name) };
	}

	export function resolveTechnickCompendiumEntry(
		techOrName: TechnickOption | { name: string; description?: string; special?: string } | string,
		options: CharacterBuilderOptions
	): TechnickEntry {
		const rawName = typeof techOrName === 'string' ? techOrName : techOrName.name;
		const clean = rawName.replace(/[*†]+$/, '').trim();
		const low = clean.toLowerCase();
		const normalized = normalizeCompendiumReferenceName('technicks', clean);
		const normalizedLow = normalized.toLowerCase();

		const matched =
			options.technicks.find((t) => t.name.toLowerCase() === low) ??
			options.technicks.find((t) => t.name.toLowerCase() === normalizedLow) ??
			options.technicks
				.filter(
					(t) =>
						normalizedLow.startsWith(`${t.name.toLowerCase()} `) ||
						normalizedLow.startsWith(`${t.name.toLowerCase()}(`)
				)
				.sort((a, b) => b.name.length - a.name.length)[0] ??
			options.technicks.find((t) => low.startsWith(t.name.toLowerCase()));

		if (matched) {
			return {
				id: matched.id,
				source_id: matched.source_id,
				slug: `${matched.id}-${slugifyEntryName(matched.name)}`,
				name: clean,
				description: matched.description,
				prerequisites: matched.prerequisites,
				special: matched.special
			};
		}

		if (typeof techOrName !== 'string') {
			return {
				name: clean,
				slug: slugifyEntryName(normalized),
				description: techOrName.description,
				prerequisites: 'prerequisites' in techOrName ? techOrName.prerequisites : undefined,
				special: techOrName.special
			};
		}

		return { name: clean, slug: slugifyEntryName(normalized) };
	}

	const EQUIPAGE_BUILDER_ONLY_KEYS = new Set(['cost_value', 'bulk_value', 'quantity', 'equipped']);

	export function resolveEquipageCompendiumEntry(
		item: CharacterEquipmentItem | EquipageOption,
		options: CharacterBuilderOptions
	): EquipageEntry {
		const lowName = item.name.trim().toLowerCase();
		const lowCat = (item.category ?? '').trim().toLowerCase();

		const matched =
			(item.id != null ? options.equipage.find((e) => e.id === item.id) : undefined) ??
			options.equipage.find(
				(e) => e.name.toLowerCase() === lowName && e.category.toLowerCase() === lowCat
			) ??
			options.equipage.find((e) => e.name.toLowerCase() === lowName);

		const sourceObj = matched ?? item;
		const cleaned: Record<string, unknown> = {};
		for (const [k, v] of Object.entries(sourceObj)) {
			if (!EQUIPAGE_BUILDER_ONLY_KEYS.has(k)) {
				cleaned[k] = v;
			}
		}
		return cleaned as unknown as EquipageEntry;
	}

	export function resolveMagickCompendiumEntry(
		spellOrName: MagickOption | { name: string; description?: string } | string,
		options: CharacterBuilderOptions
	): MagickEntry {
		const name = typeof spellOrName === 'string' ? spellOrName : spellOrName.name;
		const low = name.trim().toLowerCase();
		const normalizedLow = normalizeCompendiumReferenceName('magick', name).toLowerCase();
		const matched =
			options.magick.find((m) => m.name.toLowerCase() === low) ??
			options.magick.find((m) => m.name.toLowerCase() === normalizedLow);
		if (matched) {
			return {
				id: matched.id,
				source_id: matched.source_id,
				slug: `${matched.id}-${slugifyEntryName(matched.name)}`,
				name: matched.name,
				school: matched.school,
				mp_cost: matched.mp_cost,
				description: matched.description,
				time: matched.time,
				target: matched.target,
				check: matched.check,
				dc_effects: matched.dc_effects,
				special: matched.special
			};
		}
		if (typeof spellOrName !== 'string') {
			return spellOrName as MagickEntry;
		}
		return { name, slug: slugifyEntryName(normalizedLow || name) };
	}

	export function resolvePerformanceCompendiumEntry(
		perfOrName: PerformanceOption | { name: string; description?: string } | string,
		options: CharacterBuilderOptions
	): PerformanceEntry {
		const name = typeof perfOrName === 'string' ? perfOrName : perfOrName.name;
		const low = name.trim().toLowerCase();
		const normalizedLow = normalizeCompendiumReferenceName('performances', name).toLowerCase();
		const matched =
			options.performances.find((p) => p.name.toLowerCase() === low) ??
			options.performances.find((p) => p.name.toLowerCase() === normalizedLow);
		if (matched) {
			return {
				id: matched.id,
				source_id: matched.source_id,
				slug: `${matched.id}-${slugifyEntryName(matched.name)}`,
				name: matched.name,
				description: matched.description,
				check: matched.check,
				dc_effects: matched.dc_effects,
				special: matched.special
			};
		}
		if (typeof perfOrName !== 'string') {
			return perfOrName as PerformanceEntry;
		}
		return { name, slug: slugifyEntryName(normalizedLow || name) };
	}
</script>

<script lang="ts">
	import type {
		CharacterBuilderOptions,
		CharacterEquipmentItem,
		ComputedSkillEntry,
		EquipageOption,
		MagickOption,
		PerformanceOption,
		SkillOption,
		TechnickOption
	} from '#lib/characters/types.js';
	import CompendiumDetail from '#lib/compendium/CompendiumDetail.svelte';
	import type {
		CompendiumEntry,
		ElementType,
		EquipageEntry,
		MagickEntry,
		PerformanceEntry,
		SkillEntry,
		TechnickEntry
	} from '#lib/compendium/types.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';

	interface Props {
		open: boolean;
		type: ElementType | null;
		entry: CompendiumEntry | null;
		sourceName?: string | null;
		openPageInNewTab?: boolean;
	}

	let {
		open = $bindable(false),
		type,
		entry,
		sourceName = null,
		openPageInNewTab = false
	}: Props = $props();
</script>

<Sheet.Root bind:open>
	<Sheet.Content side="right" class="w-full max-w-full overflow-hidden p-4 sm:max-w-xl sm:p-6">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{entry?.name ?? 'Compendium Entry'}</Sheet.Title>
			<Sheet.Description>
				Detailed rules and statistics for {entry?.name ?? 'the selected item'}.
			</Sheet.Description>
		</Sheet.Header>
		{#if type && entry}
			<CompendiumDetail
				{type}
				{entry}
				{sourceName}
				showOpenPageLink
				{openPageInNewTab}
				padForSheetClose
				class="h-[calc(100dvh-2.5rem)] max-h-none sm:h-[calc(100dvh-3rem)]"
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
