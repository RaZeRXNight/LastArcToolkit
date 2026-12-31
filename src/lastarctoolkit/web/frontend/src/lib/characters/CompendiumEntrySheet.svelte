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

	export function resolveClassCompendiumEntry(cls: ClassOption): ClassEntry {
		const ownTrees = (cls.talent_trees ?? []).filter((t) => !t.is_inherited);
		const tier: 'base' | 'advanced' = cls.class_tier === 'advanced' ? 'advanced' : 'base';
		const coreTrees = ownTrees.filter((t) => !t.is_supplemental);
		const supplementalTrees = ownTrees
			.filter((t) => Boolean(t.is_supplemental))
			.map((t, idx) => ({
				id: -(idx + 1),
				name: t.name,
				target_class: cls.name,
				target_class_tier: tier,
				description: t.description,
				talents: t.talents,
				source: t.source_name ? { uuid: t.source_id ?? '', name: t.source_name } : null
			}));
		return {
			id: cls.id,
			source_id: cls.source_id,
			slug: `${cls.id}-${slugifyEntryName(cls.name)}`,
			name: cls.name,
			class_tier: tier,
			description: cls.description,
			progression: cls.progression,
			class_skills: cls.class_skills,
			hit_points: cls.hit_points,
			mana_points: cls.mana_points,
			defence_bonuses: cls.defence_bonuses,
			initiative: cls.initiative,
			starting_technicks: cls.starting_technicks,
			bonus_technicks: cls.bonus_technicks,
			talent_trees: coreTrees,
			supplemental_talent_trees: supplementalTrees,
			starting_gold: cls.starting_gold,
			requirements: cls.requirements,
			class_features: cls.class_features,
			available_talent_trees: cls.available_talent_trees
		};
	}

	export function resolveAeonCompendiumEntry(
		aeonOrName: AeonOption | { name: string; description?: string } | string,
		options: CharacterBuilderOptions
	): AeonEntry {
		const name = typeof aeonOrName === 'string' ? aeonOrName : aeonOrName.name;
		const low = name.trim().toLowerCase();
		const matched = (options.aeons ?? []).find((a) => a.name.trim().toLowerCase() === low);
		if (matched) {
			return {
				id: matched.id,
				source_id: matched.source_id,
				slug: `${matched.id}-${slugifyEntryName(matched.name)}`,
				name: matched.name,
				title: matched.title ?? undefined,
				category: (matched.category === 'special_summon' ? 'special_summon' : 'primal') as
					'primal' | 'special_summon',
				affinity: matched.affinity ?? undefined,
				idol_name: matched.idol_name ?? undefined,
				idol_availability: matched.idol_availability ?? undefined,
				idol_description: matched.idol_description ?? undefined,
				summon_cost: matched.summon_cost ?? undefined,
				description: matched.description,
				speed: matched.speed,
				size: matched.size,
				spells: matched.spells,
				technicks: matched.technicks,
				abilities: matched.abilities,
				stat_progression: matched.stat_progression,
				table_notes: matched.table_notes
			};
		}
		if (typeof aeonOrName !== 'string') {
			return {
				name: aeonOrName.name,
				slug: slugifyEntryName(aeonOrName.name),
				category: 'primal',
				description: aeonOrName.description
			};
		}
		return { name, slug: slugifyEntryName(name), category: 'primal' };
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
		AeonOption,
		CharacterBuilderOptions,
		CharacterEquipmentItem,
		ClassOption,
		ComputedSkillEntry,
		EquipageOption,
		MagickOption,
		PerformanceOption,
		SkillOption,
		TechnickOption
	} from '#lib/characters/types.js';
	import CompendiumDetail from '#lib/compendium/CompendiumDetail.svelte';
	import type {
		AeonEntry,
		ClassEntry,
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
				layout="sheet"
				showOpenPageLink
				{openPageInNewTab}
				padForSheetClose
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
