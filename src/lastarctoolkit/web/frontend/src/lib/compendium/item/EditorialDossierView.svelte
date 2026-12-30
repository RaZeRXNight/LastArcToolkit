<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { classifyShieldForWielder } from '#lib/characters/calculator.js';
	import { isShieldCategory } from '#lib/characters/equipSlots.js';
	import { CATEGORY_MAP, EQUIPAGE_RESERVED_KEYS } from '#lib/constants.js';
	import {
		isMagickScrollCategory,
		isOrchestralScoreCategory,
		resolveScrollOrScoreTarget
	} from '#lib/shared/scrollLinks.js';
	import ShieldRulesDisplay from '#lib/shared/ShieldRulesDisplay.svelte';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveEquipageWeaponRange } from '#lib/shared/weaponRanges.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		Alert02Icon,
		ArrowDown01Icon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUpRight01Icon,
		CheckmarkCircle02Icon,
		Link01Icon,
		MagicWand01Icon,
		MusicNote01Icon,
		Search01Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import { formatKeyLabel } from '../detail/DetailPrimitives.svelte';
	import {
		COMPATIBLE_SPELLS_BATCH_SIZE,
		expandCompendiumEntityLinks,
		filterCompatibleSpells,
		resolveEffectiveSpellSchoolFilter,
		resolveNextVisibleSpellCount,
		type AeonEntry,
		type ClassEntry,
		type CompendiumEntry,
		type CompendiumLinkedEntry,
		type CompendiumNavEntry,
		type CompatibleSpellItem,
		type ElementType,
		type EquipageCraftedUsageEntry,
		type EquipageCraftingRecipe,
		type EquipageDroppedByMonsterEntry,
		type EquipageEntry,
		type HighArcanaEntry,
		type PerformanceEntry,
		type RaceEntry,
		type SkillEntry,
		type SupplementalTalentTreeDetail,
		type SupplementalTalentTreeEntry,
		type TalentTargetClassEntry,
		type TechnickEntry
	} from '../types.js';

	interface Props {
		type: Exclude<ElementType, 'monsters' | 'magick'>;
		entry: CompendiumEntry;
		sourceName: string | null;
		previous: CompendiumNavEntry | null;
		next: CompendiumNavEntry | null;
		related: CompendiumNavEntry[];
		compatibleSpells: CompatibleSpellItem[];
		linkedEntry?: CompendiumLinkedEntry | null;
		supplementalTalentTrees?: SupplementalTalentTreeDetail[];
		targetClassEntry?: TalentTargetClassEntry | null;
		craftingRecipe?: EquipageCraftingRecipe | null;
		usedToCraft?: EquipageCraftedUsageEntry[];
		droppedByMonsters?: EquipageDroppedByMonsterEntry[];
		copied: boolean;
		onCopyLink: () => void;
	}

	let {
		type,
		entry,
		sourceName,
		previous,
		next,
		related,
		compatibleSpells,
		linkedEntry = null,
		supplementalTalentTrees = [],
		targetClassEntry = null,
		craftingRecipe = null,
		usedToCraft = [],
		droppedByMonsters = [],
		copied,
		onCopyLink
	}: Props = $props();

	let categoryMeta = $derived(CATEGORY_MAP[type]);
	let isHighArcanaLayout = $derived(type === 'high_arcana');
	let showAllMobileSpecs = $state(false);
	let spellSearchQuery = $state('');
	let spellSchoolFilter = $state<string>('all');
	let visibleSpellCount = $state(COMPATIBLE_SPELLS_BATCH_SIZE);
	let spellScrollContainer = $state<HTMLDivElement | null>(null);
	let spellSentinelEl = $state<HTMLDivElement | null>(null);
	let craftUsageSearch = $state('');
	let dropSearch = $state('');
	let dropTypeFilter = $state<string>('all');

	$effect(() => {
		void type;
		void entry;
		spellSearchQuery = '';
		spellSchoolFilter = 'all';
		showAllMobileSpecs = false;
		craftUsageSearch = '';
		dropSearch = '';
		dropTypeFilter = 'all';
		visibleSpellCount = COMPATIBLE_SPELLS_BATCH_SIZE;
		if (spellScrollContainer) {
			spellScrollContainer.scrollTop = 0;
		}
	});

	interface SpecRow {
		label: string;
		value: string;
		emphasis?: 'primary' | 'secondary' | 'default';
	}

	let specRows = $derived.by<SpecRow[]>(() => {
		const rows: SpecRow[] = [];
		if (type === 'equipage') {
			const eq = entry as EquipageEntry;
			if (eq.cost) rows.push({ label: 'Cost', value: `${eq.cost} gil`, emphasis: 'secondary' });
			for (const [k, v] of Object.entries(eq)) {
				if (EQUIPAGE_RESERVED_KEYS.has(k) || k === 'slug' || v == null || v === '') continue;
				const label = formatKeyLabel(k);
				const val = typeof v === 'object' ? JSON.stringify(v) : String(v);
				rows.push({
					label,
					value: val,
					emphasis: k.toLowerCase().includes('damage') ? 'primary' : 'default'
				});
			}
			const isShieldItem = isShieldCategory(eq.category);
			const eqSize = typeof eq.size === 'string' ? eq.size : undefined;
			if (eq.bulk) {
				rows.push({ label: 'Bulk', value: eq.bulk });
			} else if (isShieldItem) {
				const shieldClass = classifyShieldForWielder({ size: eqSize });
				rows.push({ label: 'Shield Class', value: shieldClass.size_label, emphasis: 'secondary' });
				rows.push({ label: 'Bulk (Medium)', value: shieldClass.bulk_label });
			}
			const rangeProfile = resolveEquipageWeaponRange({
				name: eq.name,
				category: eq.category,
				size: eqSize,
				description: eq.description
			});
			if (rangeProfile) {
				rows.push({
					label: 'Max Range',
					value: `${rangeProfile.maxRange} sq (${rangeProfile.label})`,
					emphasis: 'secondary'
				});
			}
			if (eq.availability) {
				rows.push({ label: 'Availability', value: eq.availability, emphasis: 'secondary' });
			}
			if (eq.crafting) rows.push({ label: 'Crafting', value: eq.crafting });
			if (usedToCraft.length > 0) {
				rows.push({
					label: 'Used to Craft',
					value: `${usedToCraft.length} ${usedToCraft.length === 1 ? 'item' : 'items'}`,
					emphasis: 'secondary'
				});
			}
			if (droppedByMonsters.length > 0) {
				rows.push({
					label: 'Dropped By',
					value: `${droppedByMonsters.length} ${droppedByMonsters.length === 1 ? 'source' : 'sources'}`,
					emphasis: 'secondary'
				});
			}
		} else if (type === 'classes') {
			const c = entry as ClassEntry;
			const isAdv = c.class_tier === 'advanced';
			rows.push({
				label: 'Class Tier',
				value: isAdv ? 'Advanced Class' : 'Base Class',
				emphasis: isAdv ? 'primary' : 'secondary'
			});
			if (c.requirements?.min_level != null) {
				rows.push({
					label: 'Minimum Level',
					value: `Level ${c.requirements.min_level}+`,
					emphasis: 'secondary'
				});
			}
			if (c.hit_points)
				rows.push({ label: 'Hit Points', value: c.hit_points, emphasis: 'primary' });
			if (c.mana_points)
				rows.push({ label: 'Mana Points', value: c.mana_points, emphasis: 'secondary' });
			if (c.initiative) rows.push({ label: 'Initiative', value: c.initiative });
			if (c.defence_bonuses) rows.push({ label: 'Defence Bonuses', value: c.defence_bonuses });
			if (c.starting_gold) rows.push({ label: 'Starting Gold', value: c.starting_gold });
			if (c.class_skills?.trained)
				rows.push({ label: 'Trained Skills', value: c.class_skills.trained });
			const totalTrees = (c.talent_trees?.length ?? 0) + supplementalTalentTrees.length;
			if (totalTrees > 0) {
				rows.push({
					label: 'Talent Trees',
					value:
						supplementalTalentTrees.length > 0
							? `${c.talent_trees?.length ?? 0} core + ${supplementalTalentTrees.length} supplemental`
							: `${totalTrees}`
				});
			}
		} else if (type === 'talents') {
			const tr = entry as SupplementalTalentTreeEntry;
			rows.push({
				label: 'Target Class',
				value: tr.target_class,
				emphasis: 'primary'
			});
			rows.push({
				label: 'Class Tier',
				value:
					tr.target_class_tier === 'advanced'
						? 'Advanced Class'
						: tr.target_class_tier === 'general'
							? 'General'
							: 'Base Class',
				emphasis: 'secondary'
			});
			rows.push({
				label: 'Talents',
				value: `${tr.talents?.length ?? 0}`
			});
		} else if (type === 'races') {
			const r = entry as RaceEntry;
			if (r.metadata) {
				for (const [k, v] of Object.entries(r.metadata)) {
					if (v) rows.push({ label: formatKeyLabel(k), value: v, emphasis: 'secondary' });
				}
			}
		} else if (type === 'skills') {
			const sk = entry as SkillEntry;
			if (sk.attribute)
				rows.push({ label: 'Key Attribute', value: sk.attribute, emphasis: 'secondary' });
			rows.push({ label: 'Trained Only', value: sk.trained_only ? 'Yes' : 'No' });
			rows.push({
				label: 'Armour Check Penalty',
				value: sk.armour_check_penalty ? 'Applies' : 'None',
				emphasis: sk.armour_check_penalty ? 'primary' : 'default'
			});
			if (sk.time) rows.push({ label: 'Action Time', value: sk.time });
			if (sk.retry) rows.push({ label: 'Retry', value: sk.retry });
		} else if (type === 'technicks') {
			const t = entry as TechnickEntry;
			rows.push({
				label: 'Prerequisites',
				value: t.prerequisites?.length ? t.prerequisites.join(', ') : 'None'
			});
		} else if (type === 'performances') {
			const p = entry as PerformanceEntry;
			if (p.check) rows.push({ label: 'Perform Check', value: p.check, emphasis: 'secondary' });
			if (p.dc_effects?.length) {
				rows.push({ label: 'DC Tiers', value: `${p.dc_effects.length} tiers` });
			}
		} else if (type === 'aeons') {
			const a = entry as AeonEntry;
			rows.push({
				label: 'Summon Type',
				value: a.category === 'special_summon' ? 'Special Summon' : 'Primal',
				emphasis: 'primary'
			});
			if (a.affinity) {
				rows.push({ label: 'Affinity', value: a.affinity, emphasis: 'secondary' });
			}
			if (a.summon_cost) {
				rows.push({ label: 'Summon Cost', value: a.summon_cost, emphasis: 'secondary' });
			}
			if (a.idol_name) rows.push({ label: 'Idol / Relic', value: a.idol_name });
			if (a.idol_availability) {
				rows.push({ label: 'Idol Availability', value: a.idol_availability });
			}
			if (a.speed) rows.push({ label: 'Speed', value: a.speed });
			if (a.size) rows.push({ label: 'Size & Reach', value: a.size });
			if (a.stat_progression && a.stat_progression.length > 0) {
				const firstLv = a.stat_progression[0].level;
				const lastLv = a.stat_progression[a.stat_progression.length - 1].level;
				rows.push({ label: 'Level Range', value: `Lv. ${firstLv}–${lastLv}` });
			}
		} else if (type === 'high_arcana') {
			rows.push({
				label: 'Compatible Spells',
				value: `${compatibleSpells.length} spells`,
				emphasis: 'secondary'
			});
		}
		return rows;
	});

	let availableSpellSchools = $derived(
		compatibleSpells
			.map((sp) => sp.school)
			.filter((sch, idx, arr) => Boolean(sch) && arr.indexOf(sch) === idx)
			.sort()
	);

	let effectiveSpellSchoolFilter = $derived(
		resolveEffectiveSpellSchoolFilter(spellSchoolFilter, availableSpellSchools)
	);

	let filteredCompatibleSpells = $derived(
		filterCompatibleSpells(
			compatibleSpells,
			spellSearchQuery,
			spellSchoolFilter,
			availableSpellSchools
		)
	);

	let visibleCompatibleSpells = $derived(filteredCompatibleSpells.slice(0, visibleSpellCount));
	let hasMoreCompatibleSpells = $derived(
		visibleCompatibleSpells.length < filteredCompatibleSpells.length
	);

	function loadMoreCompatibleSpells() {
		visibleSpellCount = resolveNextVisibleSpellCount(
			visibleSpellCount,
			filteredCompatibleSpells.length
		);
	}

	function handleSpellListScroll() {
		if (!spellScrollContainer || !hasMoreCompatibleSpells) return;
		const remainingPx =
			spellScrollContainer.scrollHeight -
			spellScrollContainer.scrollTop -
			spellScrollContainer.clientHeight;
		if (remainingPx <= 180) {
			loadMoreCompatibleSpells();
		}
	}

	$effect(() => {
		void spellSearchQuery;
		void effectiveSpellSchoolFilter;
		void filteredCompatibleSpells.length;
		visibleSpellCount = COMPATIBLE_SPELLS_BATCH_SIZE;
		if (spellScrollContainer) {
			spellScrollContainer.scrollTop = 0;
		}
	});

	$effect(() => {
		if (
			!isHighArcanaLayout ||
			!spellScrollContainer ||
			!spellSentinelEl ||
			!hasMoreCompatibleSpells
		) {
			return;
		}
		if (typeof IntersectionObserver === 'undefined') return;
		const observer = new IntersectionObserver(
			(entries) => {
				if (entries.some((item) => item.isIntersecting)) {
					loadMoreCompatibleSpells();
				}
			},
			{
				root: spellScrollContainer,
				rootMargin: '0px 0px 180px 0px'
			}
		);
		observer.observe(spellSentinelEl);
		return () => observer.disconnect();
	});

	let equipageItem = $derived(type === 'equipage' ? (entry as EquipageEntry) : null);
	let equipageIsShield = $derived(equipageItem ? isShieldCategory(equipageItem.category) : false);
	let equipageIsMagickScroll = $derived(
		equipageItem ? isMagickScrollCategory(equipageItem.category) : false
	);
	let equipageIsOrchestralScore = $derived(
		equipageItem ? isOrchestralScoreCategory(equipageItem.category) : false
	);
	let equipageLearnableTarget = $derived(
		equipageItem
			? resolveScrollOrScoreTarget({
					name: equipageItem.name,
					category: equipageItem.category,
					effect: typeof equipageItem.effect === 'string' ? equipageItem.effect : undefined,
					description: equipageItem.description,
					magicks: equipageItem.magicks,
					performances: equipageItem.performances
				})
			: null
	);
	let equipageShieldSize = $derived(
		equipageItem && typeof equipageItem.size === 'string' ? equipageItem.size : undefined
	);
	let equipageWeaponRange = $derived(
		equipageItem
			? resolveEquipageWeaponRange({
					name: equipageItem.name,
					category: equipageItem.category,
					size: typeof equipageItem.size === 'string' ? equipageItem.size : undefined,
					description: equipageItem.description
				})
			: null
	);
	let equipageCraftingMaterials = $derived(
		craftingRecipe?.materials ?? equipageItem?.crafting_materials ?? []
	);
	let filteredUsedToCraft = $derived.by(() => {
		const q = craftUsageSearch.trim().toLowerCase();
		if (!q) return usedToCraft;
		return usedToCraft.filter((item) =>
			`${item.name} ${item.category} ${item.craft_skill ?? ''}`.toLowerCase().includes(q)
		);
	});
	let availableDropTypes = $derived(
		Array.from(new Set(droppedByMonsters.map((d) => d.drop_type))).sort()
	);
	let filteredDroppedBy = $derived.by(() => {
		const q = dropSearch.trim().toLowerCase();
		return droppedByMonsters.filter((d) => {
			if (dropTypeFilter !== 'all' && d.drop_type !== dropTypeFilter) return false;
			if (q && !`${d.name} ${d.monster_type ?? ''} ${d.cr ?? ''}`.toLowerCase().includes(q)) {
				return false;
			}
			return true;
		});
	});
	let aeonItem = $derived(type === 'aeons' ? (entry as AeonEntry) : null);
	let classItem = $derived(type === 'classes' ? (entry as ClassEntry) : null);
	let talentItem = $derived(type === 'talents' ? (entry as SupplementalTalentTreeEntry) : null);
	let raceItem = $derived(type === 'races' ? (entry as RaceEntry) : null);
	let skillItem = $derived(type === 'skills' ? (entry as SkillEntry) : null);
	let technickItem = $derived(type === 'technicks' ? (entry as TechnickEntry) : null);
	let performanceItem = $derived(type === 'performances' ? (entry as PerformanceEntry) : null);
	let highArcanaItem = $derived(type === 'high_arcana' ? (entry as HighArcanaEntry) : null);

	let equipageMagickLinks = $derived.by(() => {
		const results: {
			label: string;
			target: string | CompendiumLinkedEntry;
			school?: string;
			mpCost?: number;
		}[] = [];
		const seen: Record<string, true> = {};
		if (linkedEntry?.type === 'magick') {
			seen[linkedEntry.name.trim().toLowerCase()] = true;
			results.push({
				label: linkedEntry.name,
				target: linkedEntry,
				school: linkedEntry.school || equipageLearnableTarget?.school,
				mpCost: linkedEntry.mp_cost
			});
		}
		const fallbackNames = [
			...(equipageItem?.magicks ?? []),
			...(equipageLearnableTarget?.kind === 'magick' ? [equipageLearnableTarget.name] : [])
		];
		for (const rawName of fallbackNames) {
			for (const link of expandCompendiumEntityLinks('magick', rawName)) {
				const key = link.label.trim().toLowerCase();
				if (seen[key]) continue;
				seen[key] = true;
				results.push({
					label: link.label,
					target: link.target,
					school: equipageLearnableTarget?.school
				});
			}
		}
		return results;
	});

	let equipagePerformanceLinks = $derived.by(() => {
		const results: {
			label: string;
			target: string | CompendiumLinkedEntry;
			check?: string;
		}[] = [];
		const seen: Record<string, true> = {};
		if (linkedEntry?.type === 'performances') {
			seen[linkedEntry.name.trim().toLowerCase()] = true;
			results.push({
				label: linkedEntry.name,
				target: linkedEntry,
				check: linkedEntry.check
			});
		}
		const fallbackNames = [
			...(equipageItem?.performances ?? []),
			...(equipageLearnableTarget?.kind === 'performances' ? [equipageLearnableTarget.name] : [])
		];
		for (const rawName of fallbackNames) {
			for (const link of expandCompendiumEntityLinks('performances', rawName)) {
				const key = link.label.trim().toLowerCase();
				if (seen[key]) continue;
				seen[key] = true;
				results.push({
					label: link.label,
					target: link.target
				});
			}
		}
		return results;
	});
	let classSkillLinks = $derived(
		(classItem?.class_skills?.skills ?? []).flatMap((name) =>
			expandCompendiumEntityLinks('skills', name)
		)
	);
	let classReqSkillLinks = $derived(
		(classItem?.requirements?.trained_skills ?? []).flatMap((name) =>
			expandCompendiumEntityLinks('skills', name)
		)
	);
	let classReqTechnickLinks = $derived(
		(classItem?.requirements?.technicks ?? []).flatMap((name) =>
			expandCompendiumEntityLinks('technicks', name)
		)
	);
	let classHasRequirements = $derived(
		Boolean(
			classItem?.requirements &&
			(classItem.requirements.min_level != null ||
				classReqSkillLinks.length > 0 ||
				classReqTechnickLinks.length > 0 ||
				classItem.requirements.talents ||
				(classItem.requirements.special && classItem.requirements.special.length > 0) ||
				(classItem.requirements.raw && classItem.requirements.raw.length > 0))
		)
	);
	let classHasStructuredRequirements = $derived(
		Boolean(
			classItem?.requirements &&
			(classItem.requirements.min_level != null ||
				classReqSkillLinks.length > 0 ||
				classReqTechnickLinks.length > 0 ||
				classItem.requirements.talents ||
				(classItem.requirements.special && classItem.requirements.special.length > 0))
		)
	);
	let talentIsGeneral = $derived(
		Boolean(
			talentItem &&
			(talentItem.target_class_tier === 'general' ||
				talentItem.target_class.trim().toLowerCase() === 'general')
		)
	);
	let classStartingTechnickLinks = $derived(
		(classItem?.starting_technicks ?? []).flatMap((name) =>
			expandCompendiumEntityLinks('technicks', name)
		)
	);
	let classBonusTechnickLinks = $derived(
		(classItem?.bonus_technicks ?? []).flatMap((name) =>
			expandCompendiumEntityLinks('technicks', name)
		)
	);
	let raceTechnickLinks = $derived(
		(raceItem?.technicks ?? []).flatMap((name) => expandCompendiumEntityLinks('technicks', name))
	);
	let skillClassLinks = $derived(
		(skillItem?.classes ?? []).flatMap((name) => expandCompendiumEntityLinks('classes', name))
	);

	let visibleMobileSpecs = $derived(showAllMobileSpecs ? specRows : specRows.slice(0, 6));
	let hasHiddenMobileSpecs = $derived(specRows.length > 6);

	let backCategoryHref = $derived.by(() => {
		if (equipageItem?.category) {
			return resolve(
				`/compendium?type=equipage&category=${encodeURIComponent(equipageItem.category)}`
			);
		}
		return resolve(`/compendium?type=${type}`);
	});
</script>

<div
	class={cn('flex flex-col gap-5 sm:gap-6', isHighArcanaLayout && 'lg:min-h-0 lg:flex-1 lg:gap-4')}
>
	<!-- Top Breadcrumb Bar -->
	<div class="dossier-topbar">
		<div class="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
			<a href={backCategoryHref} class="dossier-back-link">
				<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4" />
				<span>Back to {equipageItem?.category || categoryMeta.label}</span>
			</a>
			<nav
				aria-label="Breadcrumb"
				class="hidden items-center gap-1.5 font-mono text-xs text-muted-foreground sm:flex"
			>
				<a href={resolve('/compendium')} class="hover:text-foreground">Compendium</a>
				<span>/</span>
				<a href={resolve(`/compendium?type=${type}`)} class="hover:text-foreground">
					{categoryMeta.label}
				</a>
				{#if equipageItem?.category}
					<span>/</span>
					<a href={backCategoryHref} class="hover:text-foreground">{equipageItem.category}</a>
				{/if}
				<span>/</span>
				<span class="truncate text-foreground">{entry.name}</span>
			</nav>
		</div>

		<Button variant="outline" size="xs" onclick={onCopyLink} class="min-h-9 shrink-0 sm:min-h-0">
			<HugeiconsIcon
				icon={copied ? CheckmarkCircle02Icon : Link01Icon}
				strokeWidth={2}
				data-icon="inline-start"
			/>
			<span>{copied ? 'Copied!' : 'Copy Link'}</span>
		</Button>
	</div>

	<!-- Asymmetric 2-Column Editorial Grimoire Dossier -->
	<div class={cn('split-workspace', isHighArcanaLayout && 'split-workspace--viewport lg:gap-6')}>
		<!-- Sticky Left Specification Ledger (~35% desktop, compact top card on mobile) -->
		<aside
			class={cn(
				'dossier-ledger lg:col-span-4',
				isHighArcanaLayout ? 'split-rail-viewport' : 'split-rail-sticky'
			)}
		>
			<header class="flex flex-col gap-2 border-b border-border pb-4">
				<div class="flex flex-wrap items-center gap-1.5">
					<Badge variant="outline">{categoryMeta.singular}</Badge>
					{#if equipageItem}
						{#if equipageItem.category}
							<Badge variant="outline">{equipageItem.category}</Badge>
						{/if}
						{#if equipageItem.availability}
							<Badge variant="secondary">{equipageItem.availability}</Badge>
						{/if}
						{#if equipageItem.cursed_item}
							<Badge variant="destructive">Cursed Item</Badge>
						{/if}
					{:else if aeonItem}
						<Badge variant={aeonItem.category === 'special_summon' ? 'secondary' : 'default'}>
							{aeonItem.category === 'special_summon' ? 'Special Summon' : 'Primal'}
						</Badge>
						{#if aeonItem.affinity}
							<Badge variant="outline">{aeonItem.affinity}</Badge>
						{/if}
						{#if aeonItem.idol_availability}
							<Badge variant="outline">{aeonItem.idol_availability}</Badge>
						{/if}
					{:else if classItem}
						<Badge variant={classItem.class_tier === 'advanced' ? 'default' : 'secondary'}>
							{classItem.class_tier === 'advanced' ? 'Advanced Class' : 'Base Class'}
						</Badge>
						{#if classItem.requirements?.min_level != null}
							<Badge variant="outline" class="font-mono">
								Lv. {classItem.requirements.min_level}+
							</Badge>
						{/if}
					{:else if talentItem}
						<Badge variant="secondary">{talentItem.target_class}</Badge>
						<Badge variant={talentItem.target_class_tier === 'advanced' ? 'default' : 'outline'}>
							{talentItem.target_class_tier === 'advanced'
								? 'Advanced Class'
								: talentItem.target_class_tier === 'general'
									? 'General'
									: 'Base Class'}
						</Badge>
					{:else if skillItem}
						{#if skillItem.attribute}
							<Badge variant="secondary">{skillItem.attribute}</Badge>
						{/if}
						<Badge variant={skillItem.trained_only ? 'default' : 'outline'}>
							{skillItem.trained_only ? 'Trained Only' : 'Untrained OK'}
						</Badge>
					{/if}
				</div>

				<h1
					class="font-serif text-2xl leading-tight font-bold tracking-tight break-words text-foreground sm:text-3xl"
				>
					{entry.name}
				</h1>

				{#if aeonItem?.title}
					<p class="font-serif text-sm text-muted-foreground italic">{aeonItem.title}</p>
				{/if}

				{#if sourceName}
					<span class="font-mono text-xs text-muted-foreground">Source: {sourceName}</span>
				{/if}
			</header>

			{#if specRows.length > 0}
				<!-- Mobile compact 2-column grid -->
				<div class="flex flex-col gap-3 lg:hidden">
					<dl class="grid grid-cols-2 gap-3">
						{#each visibleMobileSpecs as row (row.label)}
							<div class="flex min-w-0 flex-col gap-0.5 rounded bg-muted/40 p-2.5">
								<dt
									class="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									{row.label}
								</dt>
								<dd
									class={cn(
										'font-mono text-xs font-semibold break-words tabular-nums',
										row.emphasis === 'primary'
											? 'text-primary'
											: row.emphasis === 'secondary'
												? 'text-secondary dark:text-accent'
												: 'text-foreground'
									)}
								>
									{row.value}
								</dd>
							</div>
						{/each}
					</dl>
					{#if hasHiddenMobileSpecs}
						<Button
							variant="ghost"
							size="xs"
							onclick={() => (showAllMobileSpecs = !showAllMobileSpecs)}
							class="w-full"
						>
							<HugeiconsIcon
								icon={ArrowDown01Icon}
								strokeWidth={2}
								class={cn('size-3.5 transition-transform', showAllMobileSpecs && 'rotate-180')}
							/>
							<span>
								{showAllMobileSpecs
									? 'Show fewer specs'
									: `Show all ${specRows.length} specifications`}
							</span>
						</Button>
					{/if}
				</div>

				<!-- Desktop hairline-divided monospace key-value table -->
				<dl class="hidden divide-y divide-border lg:flex lg:flex-col">
					{#each specRows as row (row.label)}
						<div class="flex items-start justify-between gap-4 py-2.5">
							<dt
								class="shrink-0 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
							>
								{row.label}
							</dt>
							<dd
								class={cn(
									'text-right font-mono text-xs font-semibold break-words tabular-nums',
									row.emphasis === 'primary'
										? 'text-primary'
										: row.emphasis === 'secondary'
											? 'text-secondary dark:text-accent'
											: 'text-foreground'
								)}
							>
								{row.value}
							</dd>
						</div>
					{/each}
				</dl>
			{/if}
		</aside>

		<!-- Wide Right Reading Column (~65% width) -->
		<article
			class={cn(
				'flex min-w-0 flex-col gap-6 lg:col-span-8',
				isHighArcanaLayout && 'split-stage-viewport lg:gap-4'
			)}
		>
			<!-- EQUIPAGE CONTENT -->
			{#if equipageItem}
				{#if equipageWeaponRange}
					<section class="rounded-md border border-border bg-card p-4">
						<WeaponRangeDisplay profile={equipageWeaponRange} variant="table" />
					</section>
				{/if}

				{#if equipageIsShield}
					<section class="rounded-md border border-border bg-card p-4">
						<ShieldRulesDisplay size={equipageShieldSize} variant="card" />
					</section>
				{/if}

				{#if equipageItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Lore &amp; Mechanics</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{equipageItem.description}
						</p>
					</section>
				{/if}

				{#if equipageItem.cursed_item}
					<section
						aria-label="Cursed Item Warning"
						class="flex items-start gap-3 rounded-md border border-destructive bg-destructive/10 p-4"
					>
						<HugeiconsIcon
							icon={Alert02Icon}
							strokeWidth={2}
							class="mt-0.5 size-5 shrink-0 text-destructive"
						/>
						<div class="flex flex-col gap-1">
							<h3 class="text-xs font-bold tracking-wider text-destructive uppercase">
								Cursed Item
							</h3>
							<p class="text-sm leading-relaxed text-pretty text-foreground">
								{equipageItem.cursed_item}
							</p>
						</div>
					</section>
				{/if}

				{#if equipageItem.crafting || equipageCraftingMaterials.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="section-eyebrow">Crafting &amp; Reagents</h2>
							{#if craftingRecipe && (craftingRecipe.skill || craftingRecipe.dc != null)}
								<Badge variant="secondary" class="font-mono text-xs">
									{[
										craftingRecipe.skill,
										craftingRecipe.dc != null ? `DC ${craftingRecipe.dc}` : null
									]
										.filter(Boolean)
										.join(' · ')}
								</Badge>
							{/if}
						</div>
						<div class="flex flex-col gap-3 rounded-md border border-border bg-card p-4">
							{#if equipageCraftingMaterials.length > 0}
								<div class="flex flex-wrap gap-2">
									{#each equipageCraftingMaterials as mat, idx (`dossier-mat-${mat.name}-${idx}`)}
										{#if mat.equipage_id != null}
											<CompendiumItemLink
												type="equipage"
												target={{
													id: mat.equipage_id,
													name: mat.equipage_name ?? mat.name,
													slug: mat.equipage_slug
												}}
												sourceId={mat.equipage_source_id}
												title={`View Crafting Material: ${mat.equipage_name ?? mat.name}`}
												class="group inline-flex max-w-full items-center gap-2 rounded-md border border-border bg-muted/40 px-3 py-1.5 text-sm font-medium text-foreground transition-colors hover:border-primary hover:bg-primary/5 hover:text-primary"
											>
												<span class="truncate">{mat.name}</span>
												<Badge
													variant="secondary"
													class="h-5 px-1.5 py-0 font-mono text-[11px] tabular-nums"
												>
													×{mat.quantity}
												</Badge>
												<HugeiconsIcon
													icon={ArrowUpRight01Icon}
													strokeWidth={2}
													class="size-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
												/>
											</CompendiumItemLink>
										{:else}
											<span
												class="inline-flex max-w-full items-center gap-2 rounded-md border border-border bg-muted/30 px-3 py-1.5 text-sm text-foreground"
											>
												<span class="truncate">{mat.name}</span>
												<Badge
													variant="outline"
													class="h-5 px-1.5 py-0 font-mono text-[11px] tabular-nums"
												>
													×{mat.quantity}
												</Badge>
											</span>
										{/if}
									{/each}
								</div>
							{/if}
							{#if equipageItem.crafting}
								<p class="font-mono text-xs text-muted-foreground">{equipageItem.crafting}</p>
							{/if}
						</div>
					</section>
				{/if}

				{#if usedToCraft.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="section-eyebrow">
								Used to Craft ({filteredUsedToCraft.length}
								{filteredUsedToCraft.length !== usedToCraft.length
									? `of ${usedToCraft.length}`
									: usedToCraft.length === 1
										? 'item'
										: 'items'})
							</h2>
							{#if usedToCraft.length > 6}
								<label class="search-field max-w-xs">
									<HugeiconsIcon
										icon={Search01Icon}
										strokeWidth={2}
										class="search-field-icon size-3.5"
									/>
									<input
										type="search"
										bind:value={craftUsageSearch}
										placeholder="Filter crafted items..."
										aria-label="Filter crafted items"
										class="search-field-input"
									/>
								</label>
							{/if}
						</div>
						<div class="grid max-h-96 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
							{#each filteredUsedToCraft as crafted (crafted.id)}
								<CompendiumItemLink
									type="equipage"
									target={crafted}
									sourceId={crafted.source_id}
									class="group flex items-center justify-between gap-2.5 rounded-md border border-border bg-card p-3 transition-colors hover:border-primary"
								>
									<div class="flex min-w-0 flex-col gap-1">
										<span
											class="truncate font-serif text-sm font-bold text-foreground group-hover:text-primary"
										>
											{crafted.name}
										</span>
										<div class="flex flex-wrap items-center gap-1.5">
											<Badge variant="outline" class="text-[10px]">{crafted.category}</Badge>
											<Badge variant="secondary" class="font-mono text-[10px] tabular-nums">
												×{crafted.quantity}
											</Badge>
											{#if crafted.craft_skill || crafted.craft_dc != null}
												<span class="font-mono text-[10px] text-muted-foreground">
													{[
														crafted.craft_skill,
														crafted.craft_dc != null ? `DC ${crafted.craft_dc}` : null
													]
														.filter(Boolean)
														.join(' ')}
												</span>
											{/if}
										</div>
									</div>
									<HugeiconsIcon
										icon={ArrowUpRight01Icon}
										strokeWidth={2}
										class="size-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
									/>
								</CompendiumItemLink>
							{:else}
								<p class="col-span-full py-3 text-center text-xs text-muted-foreground">
									No crafted items match your filter.
								</p>
							{/each}
						</div>
					</section>
				{/if}

				{#if droppedByMonsters.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="section-eyebrow">
								Dropped By ({filteredDroppedBy.length}
								{filteredDroppedBy.length !== droppedByMonsters.length
									? `of ${droppedByMonsters.length}`
									: droppedByMonsters.length === 1
										? 'source'
										: 'sources'})
							</h2>
							<div class="flex flex-wrap items-center gap-2">
								{#if availableDropTypes.length > 1}
									<div class="flex flex-wrap gap-1">
										<button
											type="button"
											onclick={() => (dropTypeFilter = 'all')}
											class={cn(
												'filter-pill px-2.5 text-xs',
												dropTypeFilter === 'all' && 'filter-pill--active'
											)}
										>
											All
										</button>
										{#each availableDropTypes as dt (dt)}
											<button
												type="button"
												onclick={() => (dropTypeFilter = dt)}
												class={cn(
													'filter-pill px-2.5 text-xs capitalize',
													dropTypeFilter === dt && 'filter-pill--active'
												)}
											>
												{dt}
											</button>
										{/each}
									</div>
								{/if}
								{#if droppedByMonsters.length > 6}
									<label class="search-field max-w-52">
										<HugeiconsIcon
											icon={Search01Icon}
											strokeWidth={2}
											class="search-field-icon size-3.5"
										/>
										<input
											type="search"
											bind:value={dropSearch}
											placeholder="Filter monsters..."
											aria-label="Filter monsters"
											class="search-field-input"
										/>
									</label>
								{/if}
							</div>
						</div>
						<div class="grid max-h-96 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
							{#each filteredDroppedBy as drop, idx (`drop-${drop.id}-${drop.drop_type}-${drop.drop_rate ?? ''}-${idx}`)}
								<CompendiumItemLink
									type="monsters"
									target={drop}
									sourceId={drop.source_id}
									class="group flex items-center justify-between gap-2.5 rounded-md border border-border bg-card p-3 transition-colors hover:border-primary"
								>
									<div class="flex min-w-0 flex-col gap-1">
										<span
											class="truncate font-serif text-sm font-bold text-foreground group-hover:text-primary"
										>
											{drop.name}
										</span>
										<div class="flex flex-wrap items-center gap-1.5">
											{#if drop.cr}
												<Badge variant="outline" class="font-mono text-[10px]">
													CR {drop.cr}
												</Badge>
											{/if}
											<Badge
												variant={drop.drop_type === 'steal' ? 'default' : 'secondary'}
												class="text-[10px] capitalize"
											>
												{drop.drop_type}
											</Badge>
											{#if drop.drop_rate}
												<Badge variant="outline" class="font-mono text-[10px] tabular-nums">
													{drop.drop_rate}
												</Badge>
											{/if}
											{#if drop.quantity}
												<span class="font-mono text-[10px] text-muted-foreground tabular-nums">
													×{drop.quantity}
												</span>
											{/if}
										</div>
									</div>
									<HugeiconsIcon
										icon={ArrowUpRight01Icon}
										strokeWidth={2}
										class="size-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
									/>
								</CompendiumItemLink>
							{:else}
								<p class="col-span-full py-3 text-center text-xs text-muted-foreground">
									No monster sources match your filter.
								</p>
							{/each}
						</div>
					</section>
				{/if}

				{#if equipageMagickLinks.length > 0}
					<section class="flex flex-col gap-2.5 border-t border-border pt-5">
						<h2 class="section-eyebrow">
							{equipageIsMagickScroll ? 'Attached Magick Spell' : 'Associated Magick'}
						</h2>
						<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
							{#each equipageMagickLinks as link, idx (`magick-${link.label}-${idx}`)}
								<CompendiumItemLink
									type="magick"
									target={link.target}
									sourceId={entry.source_id}
									class="group flex items-center justify-between gap-3 rounded-md border border-border bg-card p-3.5 transition-colors hover:border-primary"
								>
									<div class="flex min-w-0 items-center gap-2.5">
										<div
											class="flex size-9 shrink-0 items-center justify-center rounded-lg border border-primary/25 bg-primary/10 text-primary"
										>
											<HugeiconsIcon icon={MagicWand01Icon} strokeWidth={2} class="size-4" />
										</div>
										<div class="flex min-w-0 flex-col gap-1">
											<span
												class="truncate font-serif text-base font-bold text-foreground group-hover:text-primary"
											>
												{link.label}
											</span>
											<div class="flex flex-wrap items-center gap-1.5">
												{#if link.school}
													<Badge variant="outline" class="text-[10px]">{link.school}</Badge>
												{/if}
												{#if link.mpCost !== undefined}
													<Badge variant="secondary" class="font-mono text-[10px] tabular-nums">
														{link.mpCost} MP
													</Badge>
												{/if}
											</div>
										</div>
									</div>
									<HugeiconsIcon
										icon={ArrowUpRight01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
									/>
								</CompendiumItemLink>
							{/each}
						</div>
					</section>
				{/if}

				{#if equipagePerformanceLinks.length > 0}
					<section class="flex flex-col gap-2.5 border-t border-border pt-5">
						<h2 class="section-eyebrow">
							{equipageIsOrchestralScore ? 'Attached Performance' : 'Associated Performance'}
						</h2>
						<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
							{#each equipagePerformanceLinks as link, idx (`perf-${link.label}-${idx}`)}
								<CompendiumItemLink
									type="performances"
									target={link.target}
									sourceId={entry.source_id}
									class="group flex items-center justify-between gap-3 rounded-md border border-border bg-card p-3.5 transition-colors hover:border-primary"
								>
									<div class="flex min-w-0 items-center gap-2.5">
										<div
											class="flex size-9 shrink-0 items-center justify-center rounded-lg border border-primary/25 bg-primary/10 text-primary"
										>
											<HugeiconsIcon icon={MusicNote01Icon} strokeWidth={2} class="size-4" />
										</div>
										<div class="flex min-w-0 flex-col gap-1">
											<span
												class="truncate font-serif text-base font-bold text-foreground group-hover:text-primary"
											>
												{link.label}
											</span>
											{#if link.check}
												<span class="line-clamp-1 text-xs text-muted-foreground">
													{link.check}
												</span>
											{/if}
										</div>
									</div>
									<HugeiconsIcon
										icon={ArrowUpRight01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
									/>
								</CompendiumItemLink>
							{/each}
						</div>
					</section>
				{/if}

				<!-- CLASS CONTENT (Base & Advanced) -->
			{:else if classItem}
				{#if classItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Overview</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{classItem.description}
						</p>
					</section>
				{/if}

				{#if classHasRequirements && classItem.requirements}
					{@const req = classItem.requirements}
					<section class="flex flex-col gap-3 rounded-md border border-border bg-card p-4 sm:p-5">
						<h2 class="section-eyebrow">Entry Requirements</h2>
						<div class="flex flex-col gap-3 text-sm">
							{#if req.min_level != null}
								<div class="flex flex-wrap items-center gap-2">
									<span
										class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
									>
										Minimum Level
									</span>
									<Badge variant="secondary" class="font-mono">Level {req.min_level}+</Badge>
								</div>
							{/if}

							{#if classReqSkillLinks.length > 0}
								<div class="flex flex-col gap-1.5">
									<span
										class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
									>
										Trained Skills
									</span>
									<div class="flex flex-wrap gap-1.5">
										{#each classReqSkillLinks as link, idx (`req-sk-${link.target}-${idx}`)}
											<CompendiumItemLink
												type="skills"
												target={link.target}
												sourceId={entry.source_id}
												class="rounded-full border border-border bg-muted/40 px-3 py-1 text-xs font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
											>
												{link.label}
											</CompendiumItemLink>
										{/each}
									</div>
								</div>
							{/if}

							{#if classReqTechnickLinks.length > 0}
								<div class="flex flex-col gap-1.5">
									<span
										class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
									>
										Technicks
									</span>
									<div class="flex flex-wrap gap-1.5">
										{#each classReqTechnickLinks as link, idx (`req-tk-${link.target}-${idx}`)}
											<CompendiumItemLink
												type="technicks"
												target={link.target}
												sourceId={entry.source_id}
												class="rounded-full border border-border bg-muted/40 px-3 py-1 text-xs font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
											>
												{link.label}
											</CompendiumItemLink>
										{/each}
									</div>
								</div>
							{/if}

							{#if req.talents}
								<div class="flex flex-col gap-1">
									<span
										class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
									>
										Talents
									</span>
									<p class="text-sm leading-relaxed text-foreground">{req.talents}</p>
								</div>
							{/if}

							{#if req.special && req.special.length > 0}
								<div class="flex flex-col gap-2">
									<span
										class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
									>
										Special
									</span>
									{#each req.special as sp, idx (`req-sp-${sp.name}-${idx}`)}
										<div class="rounded-md border border-border bg-muted/30 px-3.5 py-2.5">
											{#if sp.name}
												<span class="font-semibold text-foreground">{sp.name}: </span>
											{/if}
											<span class="leading-relaxed text-muted-foreground">{sp.description}</span>
										</div>
									{/each}
								</div>
							{/if}

							{#if !classHasStructuredRequirements && req.raw && req.raw.length > 0}
								<ul class="list-disc space-y-1 ps-5 text-sm text-foreground">
									{#each req.raw as line, idx (`req-raw-${idx}`)}
										<li>{line}</li>
									{/each}
								</ul>
							{/if}
						</div>
					</section>
				{/if}

				{#if classSkillLinks.length > 0}
					<section class="flex flex-col gap-2 border-t border-border pt-5">
						<h2 class="section-eyebrow">Class Skills</h2>
						<div class="flex flex-wrap gap-1.5">
							{#each classSkillLinks as link, idx (`${link.target}-${link.label}-${idx}`)}
								<CompendiumItemLink
									type="skills"
									target={link.target}
									sourceId={entry.source_id}
									class="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
								>
									{link.label}
								</CompendiumItemLink>
							{/each}
						</div>
					</section>
				{/if}

				{#if classStartingTechnickLinks.length > 0 || classBonusTechnickLinks.length > 0}
					<section class="grid grid-cols-1 gap-4 border-t border-border pt-5 sm:grid-cols-2">
						{#if classStartingTechnickLinks.length > 0}
							<div class="flex flex-col gap-2">
								<h2 class="section-eyebrow">Starting Technicks</h2>
								<div class="flex flex-wrap gap-1.5">
									{#each classStartingTechnickLinks as link, idx (`${link.target}-${link.label}-${idx}`)}
										<CompendiumItemLink
											type="technicks"
											target={link.target}
											sourceId={entry.source_id}
											class="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
										>
											{link.label}
										</CompendiumItemLink>
									{/each}
								</div>
							</div>
						{/if}
						{#if classBonusTechnickLinks.length > 0}
							<div class="flex flex-col gap-2">
								<h2 class="section-eyebrow">Bonus Technicks</h2>
								<div class="flex flex-wrap gap-1.5">
									{#each classBonusTechnickLinks as link, idx (`${link.target}-${link.label}-${idx}`)}
										<CompendiumItemLink
											type="technicks"
											target={link.target}
											sourceId={entry.source_id}
											class="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
										>
											{link.label}
										</CompendiumItemLink>
									{/each}
								</div>
							</div>
						{/if}
					</section>
				{/if}

				{#if classItem.progression && classItem.progression.length > 0}
					<section class="flex flex-col gap-2.5 border-t border-border pt-5">
						<h2 class="section-eyebrow">
							{classItem.progression.length}-Level Progression
						</h2>
						<div class="overflow-x-auto rounded-md border border-border bg-card">
							<Table.Root>
								<Table.Header>
									<Table.Row class="bg-muted/40">
										<Table.Head class="w-20 text-start font-semibold">Level</Table.Head>
										<Table.Head class="text-start font-semibold">Features</Table.Head>
									</Table.Row>
								</Table.Header>
								<Table.Body>
									{#each classItem.progression as row (row.level)}
										<Table.Row>
											<Table.Cell class="font-mono font-semibold tabular-nums">
												Lv. {row.level}
											</Table.Cell>
											<Table.Cell class="text-sm whitespace-normal">
												{row.features.length > 0 ? row.features.join(', ') : '—'}
											</Table.Cell>
										</Table.Row>
									{/each}
								</Table.Body>
							</Table.Root>
						</div>
					</section>
				{/if}

				{#if classItem.class_features && classItem.class_features.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<h2 class="section-eyebrow">Class Features</h2>
						<div class="flex flex-col gap-3">
							{#each classItem.class_features as feat, idx (`feat-${feat.name}-${idx}`)}
								<div class="flex flex-col gap-1 rounded-md border border-border bg-card p-4">
									<h3 class="font-serif text-base font-bold text-foreground">{feat.name}</h3>
									{#if feat.description}
										<p
											class="text-sm leading-relaxed text-pretty whitespace-pre-line text-muted-foreground"
										>
											{feat.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					</section>
				{/if}

				{#if classItem.available_talent_trees && classItem.available_talent_trees.length > 0}
					<section class="flex flex-col gap-2 border-t border-border pt-5">
						<h2 class="section-eyebrow">Available Shared Talent Trees</h2>
						<div class="flex flex-wrap gap-1.5">
							{#each classItem.available_talent_trees as treeName, idx (`avail-${treeName}-${idx}`)}
								<Badge variant="outline" class="px-2.5 py-1 text-xs">{treeName}</Badge>
							{/each}
						</div>
					</section>
				{/if}

				{#if classItem.talent_trees && classItem.talent_trees.length > 0}
					<section class="flex flex-col gap-4 border-t border-border pt-5">
						<h2 class="section-eyebrow">Talent Trees</h2>
						{#each classItem.talent_trees as tree (tree.name)}
							<Card.Root class="py-4">
								<Card.Header class="px-4 py-0">
									<Card.Title class="font-serif text-base font-bold">{tree.name}</Card.Title>
									{#if tree.description}
										<Card.Description>{tree.description}</Card.Description>
									{/if}
								</Card.Header>
								<Card.Content class="flex flex-col gap-2.5 px-4 pt-3 pb-0">
									{#each tree.talents as talent (talent.name)}
										<div
											class="flex flex-col gap-1 rounded-md border border-border bg-muted/30 p-3"
										>
											<div class="flex flex-wrap items-center justify-between gap-2">
												<span class="text-sm font-semibold text-foreground">{talent.name}</span>
												{#if talent.prerequisites && talent.prerequisites.length > 0}
													<Badge variant="outline">
														Requires: {talent.prerequisites.join(', ')}
													</Badge>
												{/if}
											</div>
											{#if talent.description}
												<p class="text-sm leading-relaxed text-muted-foreground">
													{talent.description}
												</p>
											{/if}
										</div>
									{/each}
								</Card.Content>
							</Card.Root>
						{/each}
					</section>
				{/if}

				{#if supplementalTalentTrees.length > 0}
					<section class="flex flex-col gap-4 border-t border-border pt-5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="section-eyebrow">Supplemental Talent Trees</h2>
							<Badge variant="secondary" class="font-mono text-[11px]">
								{supplementalTalentTrees.length}
								{supplementalTalentTrees.length === 1 ? 'Tree' : 'Trees'}
							</Badge>
						</div>
						{#each supplementalTalentTrees as tree (tree.id)}
							<Card.Root class="py-4">
								<Card.Header class="px-4 py-0">
									<div class="flex flex-wrap items-start justify-between gap-2">
										<div class="flex min-w-0 flex-wrap items-center gap-2">
											<Card.Title class="font-serif text-base font-bold">{tree.name}</Card.Title>
											{#if tree.source?.name}
												<Badge variant="secondary" class="text-[11px]">{tree.source.name}</Badge>
											{/if}
										</div>
										<CompendiumItemLink
											type="talents"
											target={tree}
											class="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary hover:underline"
										>
											<span>View Standalone</span>
											<HugeiconsIcon icon={ArrowUpRight01Icon} strokeWidth={2} class="size-3.5" />
										</CompendiumItemLink>
									</div>
									{#if tree.description}
										<Card.Description class="pt-1">{tree.description}</Card.Description>
									{/if}
								</Card.Header>
								<Card.Content class="flex flex-col gap-2.5 px-4 pt-3 pb-0">
									{#each tree.talents as talent, idx (`supp-${tree.id}-${talent.name}-${idx}`)}
										<div
											class="flex flex-col gap-1 rounded-md border border-border bg-muted/30 p-3"
										>
											<div class="flex flex-wrap items-center justify-between gap-2">
												<span class="text-sm font-semibold text-foreground">{talent.name}</span>
												{#if talent.prerequisites && talent.prerequisites.length > 0}
													<Badge variant="outline">
														Requires: {talent.prerequisites.join(', ')}
													</Badge>
												{/if}
											</div>
											{#if talent.description}
												<p class="text-sm leading-relaxed text-muted-foreground">
													{talent.description}
												</p>
											{/if}
										</div>
									{/each}
								</Card.Content>
							</Card.Root>
						{/each}
					</section>
				{/if}

				{#if classItem.extra_sections && classItem.extra_sections.length > 0}
					<section class="flex flex-col gap-4 border-t border-border pt-5">
						{#each classItem.extra_sections as sec, idx (`extra-${sec.title}-${idx}`)}
							<div class="flex flex-col gap-2 rounded-md border border-border bg-card p-4">
								<h2 class="section-eyebrow">{sec.title}</h2>
								{#if sec.content}
									<p
										class="text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground/90"
									>
										{sec.content}
									</p>
								{/if}
							</div>
						{/each}
					</section>
				{/if}

				<!-- SUPPLEMENTAL TALENT TREE CONTENT -->
			{:else if talentItem}
				{#if !talentIsGeneral}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Target Class</h2>
						<CompendiumItemLink
							type="classes"
							target={targetClassEntry ?? talentItem.target_class}
							sourceId={targetClassEntry?.source_id}
							class="group flex items-center justify-between gap-3 rounded-md border border-border bg-card p-4 transition-colors hover:border-primary"
						>
							<div class="flex min-w-0 flex-col gap-1">
								<span
									class="font-serif text-base font-bold text-foreground group-hover:text-primary"
								>
									{targetClassEntry?.name ?? talentItem.target_class}
								</span>
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge
										variant={(targetClassEntry?.class_tier ?? talentItem.target_class_tier) ===
										'advanced'
											? 'default'
											: 'outline'}
										class="text-[11px]"
									>
										{(targetClassEntry?.class_tier ?? talentItem.target_class_tier) === 'advanced'
											? 'Advanced Class'
											: 'Base Class'}
									</Badge>
									<span class="text-xs text-muted-foreground">
										Open full class progression and talent trees
									</span>
								</div>
							</div>
							<HugeiconsIcon
								icon={ArrowUpRight01Icon}
								strokeWidth={2}
								class="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
							/>
						</CompendiumItemLink>
					</section>
				{/if}

				{#if talentItem.description}
					<section
						class={cn('flex flex-col gap-2', !talentIsGeneral && 'border-t border-border pt-5')}
					>
						<h2 class="section-eyebrow">Overview</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{talentItem.description}
						</p>
					</section>
				{/if}

				{#if talentItem.talents && talentItem.talents.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<h2 class="section-eyebrow">
							Talents ({talentItem.talents.length})
						</h2>
						<div class="flex flex-col gap-3">
							{#each talentItem.talents as talent, idx (`t-${talent.name}-${idx}`)}
								<div class="flex flex-col gap-1.5 rounded-md border border-border bg-card p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<h3 class="font-serif text-base font-bold text-foreground">{talent.name}</h3>
										{#if talent.prerequisites && talent.prerequisites.length > 0}
											<Badge variant="outline">
												Requires: {talent.prerequisites.join(', ')}
											</Badge>
										{/if}
									</div>
									{#if talent.description}
										<p
											class="text-sm leading-relaxed text-pretty whitespace-pre-line text-muted-foreground"
										>
											{talent.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					</section>
				{/if}

				<!-- RACE CONTENT -->
			{:else if raceItem}
				{#if raceItem.traits && raceItem.traits.length > 0}
					<section class="flex flex-col gap-3">
						<h2 class="section-eyebrow">Racial Traits</h2>
						<div class="flex flex-col gap-3">
							{#each raceItem.traits as trait (trait.name)}
								<div class="flex flex-col gap-1 rounded-md border border-border bg-card p-4">
									<h3 class="font-serif text-base font-bold text-foreground">{trait.name}</h3>
									{#if trait.description}
										<p class="text-sm leading-relaxed text-pretty text-muted-foreground">
											{trait.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					</section>
				{/if}

				{#if raceTechnickLinks.length > 0}
					<section class="flex flex-col gap-2 border-t border-border pt-5">
						<h2 class="section-eyebrow">Racial Technicks</h2>
						<div class="flex flex-wrap gap-2">
							{#each raceTechnickLinks as link, idx (`${link.target}-${link.label}-${idx}`)}
								<CompendiumItemLink
									type="technicks"
									target={link.target}
									sourceId={entry.source_id}
									class="rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
								>
									{link.label}
								</CompendiumItemLink>
							{/each}
						</div>
					</section>
				{/if}

				<!-- SKILL CONTENT -->
			{:else if skillItem}
				{#if skillItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Overview</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{skillItem.description}
						</p>
					</section>
				{/if}

				{#if skillItem.actions && skillItem.actions.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<h2 class="section-eyebrow">Skill Actions</h2>
						<div class="flex flex-col gap-2.5">
							{#each skillItem.actions as action (action.name)}
								<div class="flex flex-col gap-1 rounded-md border border-border bg-card p-4">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<h3 class="font-serif text-base font-bold text-foreground">{action.name}</h3>
										{#if action.trained_only}
											<Badge variant="secondary">Trained Only</Badge>
										{/if}
									</div>
									{#if action.description}
										<p class="text-sm leading-relaxed text-muted-foreground">
											{action.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					</section>
				{/if}

				{#if skillItem.additional}
					<section class="flex flex-col gap-1.5 rounded-md border border-border bg-muted/40 p-4">
						<h2 class="section-eyebrow">Additional Rules</h2>
						<p class="text-sm leading-relaxed text-foreground/90">{skillItem.additional}</p>
					</section>
				{/if}

				{#if skillClassLinks.length > 0}
					<section class="flex flex-col gap-2 border-t border-border pt-5">
						<h2 class="section-eyebrow">Class Skill For</h2>
						<div class="flex flex-wrap gap-2">
							{#each skillClassLinks as link, idx (`${link.target}-${link.label}-${idx}`)}
								<CompendiumItemLink
									type="classes"
									target={link.target}
									sourceId={entry.source_id}
									class="rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-wrap wrap-break-word text-foreground transition-colors hover:border-primary hover:text-primary"
								>
									{link.label}
								</CompendiumItemLink>
							{/each}
						</div>
					</section>
				{/if}

				<!-- TECHNICK CONTENT -->
			{:else if technickItem}
				{#if technickItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Benefit</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{technickItem.description}
						</p>
					</section>
				{/if}

				{#if technickItem.special}
					<section class="flex flex-col gap-1.5 rounded-md border border-border bg-muted/40 p-4">
						<h2 class="section-eyebrow">Special Rules</h2>
						<p class="text-sm leading-relaxed text-foreground/90">{technickItem.special}</p>
					</section>
				{/if}

				<!-- PERFORMANCE CONTENT -->
			{:else if performanceItem}
				{#if performanceItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Performance Effect</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{performanceItem.description}
						</p>
					</section>
				{/if}

				{#if performanceItem.dc_effects && performanceItem.dc_effects.length > 0}
					<section class="flex flex-col gap-2.5">
						<h2 class="section-eyebrow">Perform DC Tiers</h2>
						<div
							class="divide-y divide-border overflow-hidden rounded-md border border-border bg-card"
						>
							{#each performanceItem.dc_effects as tier, idx (`${tier.dc}-${idx}`)}
								<div
									class="flex flex-col gap-1.5 px-4 py-3 sm:grid sm:grid-cols-12 sm:items-start sm:gap-4"
								>
									<div class="sm:col-span-2">
										<span
											class="font-mono text-sm font-bold text-secondary tabular-nums dark:text-accent"
										>
											DC {tier.dc}
										</span>
									</div>
									<div class="text-sm leading-relaxed text-foreground sm:col-span-10">
										{tier.description}
									</div>
								</div>
							{/each}
						</div>
					</section>
				{/if}

				{#if performanceItem.special}
					<section class="flex flex-col gap-1.5 rounded-md border border-border bg-muted/40 p-4">
						<h2 class="section-eyebrow">Special Rules</h2>
						<p class="text-sm leading-relaxed text-foreground/90">{performanceItem.special}</p>
					</section>
				{/if}

				<!-- AEON / PRIMAL CONTENT -->
			{:else if aeonItem}
				{#if aeonItem.description}
					<section class="flex flex-col gap-2">
						<h2 class="section-eyebrow">Lore &amp; Overview</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{aeonItem.description}
						</p>
					</section>
				{/if}

				{#if aeonItem.idol_name || aeonItem.idol_availability || aeonItem.idol_description}
					<section class="flex flex-col gap-2 rounded-md border border-border bg-card p-4 sm:p-5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<h2 class="section-eyebrow">{aeonItem.idol_name || 'Summoning Idol'}</h2>
							{#if aeonItem.idol_availability}
								<Badge variant="secondary" class="text-xs">{aeonItem.idol_availability}</Badge>
							{/if}
						</div>
						{#if aeonItem.idol_description}
							<p class="text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground/90">
								{aeonItem.idol_description}
							</p>
						{/if}
					</section>
				{/if}

				{#if (aeonItem.spells && aeonItem.spells.length > 0) || (aeonItem.technicks && aeonItem.technicks.length > 0)}
					<section class="grid grid-cols-1 gap-5 border-t border-border pt-5 md:grid-cols-2">
						{#if aeonItem.spells && aeonItem.spells.length > 0}
							<div class="flex flex-col gap-2.5">
								<h2 class="section-eyebrow">Spells Progression</h2>
								<div class="flex flex-col gap-2">
									{#each aeonItem.spells as tier, idx (`aeon-sp-${tier.level}-${idx}`)}
										<div class="flex flex-col gap-1.5 rounded-md border border-border bg-card p-3">
											<div class="flex flex-wrap items-center gap-2">
												<Badge variant="outline" class="font-mono text-xs">
													Lv. {tier.level}
												</Badge>
												{#if tier.spells && tier.spells.length > 0}
													<div class="flex flex-wrap gap-1.5">
														{#each tier.spells as spellName, sIdx (`aeon-sp-l-${tier.level}-${spellName}-${sIdx}`)}
															<CompendiumItemLink
																type="magick"
																target={spellName}
																sourceId={entry.source_id}
																class="dossier-inline-link text-sm font-medium"
															>
																{spellName}
															</CompendiumItemLink>
														{/each}
													</div>
												{/if}
											</div>
											{#if tier.text}
												<p class="text-xs leading-relaxed text-muted-foreground">{tier.text}</p>
											{/if}
										</div>
									{/each}
								</div>
							</div>
						{/if}

						{#if aeonItem.technicks && aeonItem.technicks.length > 0}
							<div class="flex flex-col gap-2.5">
								<h2 class="section-eyebrow">Technicks Progression</h2>
								<div class="flex flex-col gap-2">
									{#each aeonItem.technicks as tier, idx (`aeon-tk-${tier.level}-${idx}`)}
										<div class="flex flex-col gap-1.5 rounded-md border border-border bg-card p-3">
											<div class="flex flex-wrap items-center gap-2">
												<Badge variant="outline" class="font-mono text-xs">
													Lv. {tier.level}
												</Badge>
												{#if tier.technicks && tier.technicks.length > 0}
													<div class="flex flex-wrap gap-1.5">
														{#each tier.technicks as techName, tIdx (`aeon-tk-l-${tier.level}-${techName}-${tIdx}`)}
															<CompendiumItemLink
																type="technicks"
																target={techName}
																sourceId={entry.source_id}
																class="dossier-inline-link text-sm font-medium"
															>
																{techName}
															</CompendiumItemLink>
														{/each}
													</div>
												{/if}
											</div>
											{#if tier.text}
												<p class="text-xs leading-relaxed text-muted-foreground">{tier.text}</p>
											{/if}
										</div>
									{/each}
								</div>
							</div>
						{/if}
					</section>
				{/if}

				{#if aeonItem.abilities && aeonItem.abilities.length > 0}
					<section class="flex flex-col gap-3 border-t border-border pt-5">
						<h2 class="section-eyebrow">Abilities</h2>
						<div class="flex flex-col gap-3">
							{#each aeonItem.abilities as ability, idx (`aeon-ab-${ability.name}-${idx}`)}
								<div
									class={cn(
										'flex flex-col gap-1.5 rounded-md border p-4',
										ability.is_ultimate ? 'border-primary/60 bg-primary/5' : 'border-border bg-card'
									)}
								>
									<div class="flex flex-wrap items-center justify-between gap-2">
										<h3 class="font-serif text-base font-bold text-foreground">{ability.name}</h3>
										{#if ability.is_ultimate}
											<Badge variant="default" class="gap-1 text-xs">
												<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3.5" />
												<span>Ultimate Ability</span>
											</Badge>
										{/if}
									</div>
									{#if ability.description}
										<p
											class="text-sm leading-relaxed text-pretty whitespace-pre-line text-muted-foreground"
										>
											{ability.description}
										</p>
									{/if}
								</div>
							{/each}
						</div>
					</section>
				{/if}

				{#if aeonItem.stat_progression && aeonItem.stat_progression.length > 0}
					<section class="flex flex-col gap-2.5 border-t border-border pt-5">
						<h2 class="section-eyebrow">Level Stat Progression</h2>
						<div class="overflow-x-auto rounded-md border border-border bg-card">
							<Table.Root>
								<Table.Header>
									<Table.Row class="bg-muted/40">
										<Table.Head class="text-start font-semibold">Lv</Table.Head>
										<Table.Head class="text-start font-semibold">HP</Table.Head>
										<Table.Head class="text-start font-semibold">MP</Table.Head>
										<Table.Head class="text-start font-semibold">Attack</Table.Head>
										<Table.Head class="text-start font-semibold">Damage</Table.Head>
										<Table.Head class="text-start font-semibold">Ref</Table.Head>
										<Table.Head class="text-start font-semibold">Fort</Table.Head>
										<Table.Head class="text-start font-semibold">Will</Table.Head>
										<Table.Head class="text-start font-semibold">DR</Table.Head>
										<Table.Head class="min-w-52 text-start font-semibold">Skills</Table.Head>
									</Table.Row>
								</Table.Header>
								<Table.Body>
									{#each aeonItem.stat_progression as row (row.level)}
										<Table.Row>
											<Table.Cell class="font-mono font-semibold tabular-nums">
												Lv. {row.level}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.hp || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.mp || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.attack || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs whitespace-nowrap">
												{row.damage || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.ref || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.fort || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.will || '—'}
											</Table.Cell>
											<Table.Cell class="font-mono text-xs tabular-nums">
												{row.dr || '—'}
											</Table.Cell>
											<Table.Cell class="text-xs whitespace-normal text-muted-foreground">
												{row.skills || '—'}
											</Table.Cell>
										</Table.Row>
									{/each}
								</Table.Body>
							</Table.Root>
						</div>
						{#if aeonItem.table_notes && aeonItem.table_notes.length > 0}
							<div class="flex flex-col gap-0.5 text-xs text-muted-foreground">
								{#each aeonItem.table_notes as note, idx (`dossier-note-${idx}`)}
									<p>{note}</p>
								{/each}
							</div>
						{/if}
					</section>
				{/if}

				<!-- HIGH ARCANA CONTENT -->
			{:else if highArcanaItem}
				{#if highArcanaItem.description}
					<section class="flex shrink-0 flex-col gap-1.5">
						<h2 class="section-eyebrow">Metamagick Effect</h2>
						<p
							class="max-w-prose text-sm leading-relaxed text-pretty whitespace-pre-line text-foreground sm:text-base"
						>
							{highArcanaItem.description}
						</p>
					</section>
				{/if}

				<!-- Compatible Spells Explorer (Dedicated Endless Scrollable Section) -->
				<section class="endless-scroll-section border-t border-border pt-4">
					<div class="flex shrink-0 flex-wrap items-center justify-between gap-2">
						<div class="flex items-center gap-2">
							<HugeiconsIcon
								icon={SparklesIcon}
								strokeWidth={2}
								class="size-4 text-secondary dark:text-accent"
							/>
							<h2 class="section-eyebrow">
								Compatible Spells ({filteredCompatibleSpells.length} of {compatibleSpells.length})
							</h2>
						</div>
						{#if filteredCompatibleSpells.length > 0}
							<span class="font-mono text-[11px] text-muted-foreground tabular-nums">
								Showing {visibleCompatibleSpells.length} of {filteredCompatibleSpells.length}
							</span>
						{/if}
					</div>

					{#if compatibleSpells.length > 0}
						<div class="flex shrink-0 flex-col gap-2.5 sm:flex-row sm:items-center">
							<label class="search-field">
								<HugeiconsIcon
									icon={Search01Icon}
									strokeWidth={2}
									class="search-field-icon size-3.5"
								/>
								<input
									type="search"
									bind:value={spellSearchQuery}
									placeholder="Filter compatible spells..."
									aria-label="Filter compatible spells"
									class="search-field-input"
								/>
							</label>

							{#if availableSpellSchools.length > 1}
								<div class="flex flex-wrap gap-1.5">
									<button
										type="button"
										onclick={() => (spellSchoolFilter = 'all')}
										class={cn(
											'filter-pill px-2.5',
											effectiveSpellSchoolFilter === 'all' && 'filter-pill--active'
										)}
									>
										All
									</button>
									{#each availableSpellSchools as sch (sch)}
										<button
											type="button"
											onclick={() => (spellSchoolFilter = sch)}
											class={cn(
												'filter-pill px-2.5',
												effectiveSpellSchoolFilter === sch && 'filter-pill--active'
											)}
										>
											{sch.replace(/\s+Magick$/i, '')}
										</button>
									{/each}
								</div>
							{/if}
						</div>

						<div
							bind:this={spellScrollContainer}
							onscroll={handleSpellListScroll}
							role="region"
							aria-label="Compatible spells list"
							class="endless-scroll-region"
						>
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each visibleCompatibleSpells as sp (sp.slug)}
									<CompendiumItemLink
										type="magick"
										target={sp}
										sourceId={entry.source_id}
										class="group dossier-item-card"
									>
										<div class="flex items-start justify-between gap-2">
											<span
												class="font-serif text-sm font-bold text-foreground group-hover:text-primary"
											>
												{sp.name}
											</span>
											<div class="flex shrink-0 items-center gap-1">
												{#if sp.school}
													<Badge variant="outline" class="text-[10px]">
														{sp.school.replace(/\s+Magick$/i, '')}
													</Badge>
												{/if}
												<Badge variant="secondary" class="font-mono text-[10px] tabular-nums">
													{sp.mp_cost} MP
												</Badge>
											</div>
										</div>
										{#if sp.effect_summary}
											<p class="text-xs leading-relaxed text-muted-foreground">
												{sp.effect_summary}
											</p>
										{/if}
										{#if sp.note}
											<p class="font-mono text-[11px] text-secondary dark:text-accent">
												Note: {sp.note}
											</p>
										{/if}
									</CompendiumItemLink>
								{:else}
									<p class="col-span-full py-4 text-center text-sm text-muted-foreground">
										No compatible spells match your filter.
									</p>
								{/each}
							</div>

							{#if filteredCompatibleSpells.length > 0}
								<div bind:this={spellSentinelEl} class="endless-scroll-sentinel">
									{#if hasMoreCompatibleSpells}
										<Button variant="outline" size="xs" onclick={loadMoreCompatibleSpells}>
											Load more ({filteredCompatibleSpells.length - visibleCompatibleSpells.length} remaining)
										</Button>
									{:else}
										<span class="font-mono text-[11px] text-muted-foreground">
											All {filteredCompatibleSpells.length} compatible {filteredCompatibleSpells.length ===
											1
												? 'spell'
												: 'spells'} shown
										</span>
									{/if}
								</div>
							{/if}
						</div>
					{:else}
						<p class="text-sm text-muted-foreground">
							No compatible spells were found in this sourcebook.
						</p>
					{/if}
				</section>
			{/if}

			<!-- Related Entries Cross-Link Cards -->
			{#if related.length > 0}
				<section
					class={cn(
						'flex shrink-0 flex-col border-t border-border',
						isHighArcanaLayout ? 'gap-2 pt-3' : 'gap-3 pt-5'
					)}
				>
					<h2 class="section-eyebrow">
						Related {equipageItem?.category || categoryMeta.label}
					</h2>
					{#if isHighArcanaLayout}
						<div class="flex flex-wrap gap-2">
							{#each related.slice(0, 3) as rel (rel.id)}
								<CompendiumItemLink
									{type}
									target={rel}
									class="inline-flex items-center rounded-md border border-border bg-card px-3 py-1.5 font-serif text-sm font-bold text-foreground transition-colors hover:border-primary hover:text-primary"
								>
									{rel.name}
								</CompendiumItemLink>
							{/each}
						</div>
					{:else}
						<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
							{#each related.slice(0, 3) as rel (rel.id)}
								<CompendiumItemLink {type} target={rel} class="group block h-full">
									<Card.Root
										class="h-full justify-between py-3.5 transition-colors group-hover:border-primary"
									>
										<Card.Header class="px-4 py-0">
											<Card.Title class="font-serif text-base font-bold group-hover:text-primary">
												{rel.name}
											</Card.Title>
											{#if rel.subtitle}
												<Card.Description class="font-mono text-xs">{rel.subtitle}</Card.Description
												>
											{/if}
										</Card.Header>
									</Card.Root>
								</CompendiumItemLink>
							{/each}
						</div>
					{/if}
				</section>
			{/if}

			<!-- Previous / Next Entry Footer Navigation -->
			{#if previous || next}
				<nav
					aria-label="Adjacent entries"
					class={cn('dossier-adjacent-nav', isHighArcanaLayout && 'pt-3')}
				>
					{#if previous}
						<CompendiumItemLink {type} target={previous} class="dossier-adjacent-link">
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4 shrink-0" />
							<span class="truncate">Previous: {previous.name}</span>
						</CompendiumItemLink>
					{:else}
						<span></span>
					{/if}
					{#if next}
						<CompendiumItemLink {type} target={next} class="dossier-adjacent-link justify-end">
							<span class="truncate">Next: {next.name}</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} class="size-4 shrink-0" />
						</CompendiumItemLink>
					{/if}
				</nav>
			{/if}
		</article>
	</div>
</div>
