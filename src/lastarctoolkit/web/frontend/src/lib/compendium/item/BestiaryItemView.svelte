<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveMonsterAttackWeaponRange } from '#lib/shared/weaponRanges.js';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		CheckmarkCircle02Icon,
		Link01Icon,
		PrinterIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import {
		expandCompendiumEntityLinks,
		formatCommaSpacing,
		formatMonsterAttack,
		parseReflexDefence,
		type CompendiumNavEntry,
		type MonsterEntry
	} from '../types.js';

	interface Props {
		monster: MonsterEntry;
		sourceName: string | null;
		previous: CompendiumNavEntry | null;
		next: CompendiumNavEntry | null;
		related: CompendiumNavEntry[];
		copied: boolean;
		onCopyLink: () => void;
	}

	let { monster, sourceName, previous, next, related, copied, onCopyLink }: Props = $props();

	let h = $derived(monster.header ?? {});
	let def = $derived(monster.defence ?? {});
	let off = $derived(monster.offence ?? {});
	let stats = $derived(monster.statistics ?? {});

	let parsedReflex = $derived(parseReflexDefence(def.ref));

	function splitAffinityValues(list?: string[]): string[] {
		if (!list || list.length === 0) return [];
		return list
			.flatMap((entry) => entry.split(','))
			.map((part) => part.trim())
			.filter(Boolean);
	}

	let immunityPills = $derived(splitAffinityValues(def.immunity));
	let resistancePills = $derived(splitAffinityValues(def.resistance));
	let weaknessPills = $derived(splitAffinityValues(def.weakness));

	let extraDefences = $derived.by(() => {
		const list: { label: string; value: string; accent?: boolean }[] = [];
		if (def.fast_healing)
			list.push({ label: 'Fast Healing', value: def.fast_healing, accent: true });
		if (def.block) list.push({ label: 'Block', value: def.block });
		if (def.parry) list.push({ label: 'Parry', value: def.parry });
		if (def.dodge) list.push({ label: 'Dodge', value: def.dodge });
		return list;
	});

	let attributeEntries = $derived.by(() => {
		if (!stats.attributes) return [];
		return Object.entries(stats.attributes).map(([key, rawVal]) => {
			const text = String(rawVal).trim();
			const numMatch = /^-?\d+/.exec(text);
			let mod: string | null = null;
			if (numMatch) {
				const score = Number.parseInt(numMatch[0], 10);
				if (Number.isFinite(score) && score >= 1 && score <= 60) {
					const m = Math.floor((score - 10) / 2);
					mod = m >= 0 ? `+${m}` : String(m);
				}
			}
			return { key: key.toUpperCase(), value: text, mod };
		});
	});

	let spellLinks = $derived(
		(off.spells ?? []).flatMap((spellName) => expandCompendiumEntityLinks('magick', spellName))
	);
	let highArcanaLinks = $derived(
		(off.high_arcana ?? []).flatMap((arcanaName) =>
			expandCompendiumEntityLinks('high_arcana', arcanaName)
		)
	);
	let performanceLinks = $derived(
		(off.performances ?? []).flatMap((perfName) =>
			expandCompendiumEntityLinks('performances', perfName)
		)
	);
	let skillLinks = $derived(
		Object.entries(stats.skills ?? {}).flatMap(([skillName, mod]) =>
			expandCompendiumEntityLinks('skills', skillName).map((link) => ({ ...link, mod }))
		)
	);
	let technickLinks = $derived(
		(stats.technicks ?? []).flatMap((techName) =>
			expandCompendiumEntityLinks('technicks', techName)
		)
	);

	let hasSpellcasting = $derived(
		spellLinks.length > 0 || highArcanaLinks.length > 0 || performanceLinks.length > 0
	);

	let hasAffinities = $derived(
		immunityPills.length > 0 || resistancePills.length > 0 || weaknessPills.length > 0
	);

	let hasSensesOrBehavior = $derived(Boolean(h.senses || h.behavior));

	let hasSkillsOrTraits = $derived(
		Boolean(
			skillLinks.length > 0 ||
			technickLinks.length > 0 ||
			(stats.talents && stats.talents.length > 0) ||
			(stats.class_features && stats.class_features.length > 0)
		)
	);

	const COMMA_SEP = ', ';

	function handlePrint() {
		if (typeof window !== 'undefined') {
			window.print();
		}
	}
</script>

<div class="flex flex-col gap-5 sm:gap-6">
	<!-- Top Utility & Breadcrumb Bar -->
	<div
		class="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3 print:hidden"
	>
		<div class="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
			<a
				href={resolve('/compendium?type=monsters')}
				class="inline-flex items-center gap-1 text-xs font-semibold text-secondary transition-colors hover:text-primary sm:text-sm dark:text-accent dark:hover:text-primary"
			>
				<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4" />
				<span>Back to Bestiary</span>
			</a>
			<nav
				aria-label="Breadcrumb"
				class="hidden items-center gap-1.5 font-mono text-xs text-muted-foreground sm:flex"
			>
				<a href={resolve('/compendium')} class="hover:text-foreground">Compendium</a>
				<span>/</span>
				<a href={resolve('/compendium?type=monsters')} class="hover:text-foreground">Bestiary</a>
				<span>/</span>
				<span class="truncate text-foreground">{monster.name}</span>
			</nav>
		</div>

		<div class="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:items-center">
			<Button variant="outline" size="xs" onclick={onCopyLink} class="min-h-9 sm:min-h-0">
				<HugeiconsIcon
					icon={copied ? CheckmarkCircle02Icon : Link01Icon}
					strokeWidth={2}
					data-icon="inline-start"
				/>
				<span>{copied ? 'Copied!' : 'Copy Link'}</span>
			</Button>
			<Button variant="outline" size="xs" onclick={handlePrint} class="min-h-9 sm:min-h-0">
				<HugeiconsIcon icon={PrinterIcon} strokeWidth={2} data-icon="inline-start" />
				<span>Print Stat Card</span>
			</Button>
		</div>
	</div>

	<!-- Mobile Quick-Jump Strip -->
	<nav
		aria-label="Stat block sections"
		class="flex gap-1.5 overflow-x-auto pb-0.5 lg:hidden print:hidden"
	>
		<a
			href="#bestiary-vitals"
			class="shrink-0 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground hover:border-primary hover:text-foreground"
		>
			Vitals &amp; Defences
		</a>
		{#if attributeEntries.length > 0}
			<a
				href="#bestiary-attributes"
				class="shrink-0 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground hover:border-primary hover:text-foreground"
			>
				Attributes
			</a>
		{/if}
		{#if h.languages}
			<a
				href="#bestiary-languages"
				class="shrink-0 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground hover:border-primary hover:text-foreground"
			>
				Languages
			</a>
		{/if}
		<a
			href="#bestiary-offence"
			class="shrink-0 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground hover:border-primary hover:text-foreground"
		>
			Offence &amp; Affinities
		</a>
		<a
			href="#bestiary-abilities"
			class="shrink-0 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground hover:border-primary hover:text-foreground"
		>
			Abilities &amp; Skills
		</a>
	</nav>

	<!-- 12-Column Sticky Stat Rail + Wide Combat Stage -->
	<div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12 lg:gap-6">
		<!-- Pinned Left Stat & Telemetry Rail (4 cols) -->
		<aside class="flex flex-col gap-4 lg:sticky lg:top-20 lg:col-span-4">
			<!-- Identity Card -->
			<section
				class="flex flex-col gap-2.5 rounded-md border border-t-2 border-border border-t-primary bg-card p-4 sm:p-5"
			>
				<div class="flex flex-wrap items-center gap-1.5">
					{#if h.cr}
						<Badge variant="default" class="font-mono">CR {h.cr}</Badge>
					{/if}
					{#if h.level}
						<Badge variant="secondary" class="font-mono">Level {h.level}</Badge>
					{/if}
					{#if h.size}
						<Badge variant="outline">{h.size}</Badge>
					{/if}
					{#if h.type}
						<Badge variant="outline" class="capitalize">{h.type}</Badge>
					{/if}
					{#if h.alignment}
						<Badge variant="outline" class="text-muted-foreground">{h.alignment}</Badge>
					{/if}
				</div>

				<h1
					class="font-serif text-2xl leading-tight font-bold tracking-tight break-words text-foreground sm:text-3xl"
				>
					{monster.name}
				</h1>

				{#if h.description}
					<p class="text-sm leading-relaxed text-pretty text-muted-foreground italic">
						{h.description}
					</p>
				{/if}

				{#if sourceName}
					<span class="font-mono text-xs text-muted-foreground">Source: {sourceName}</span>
				{/if}
			</section>

			<!-- Vitals & Defences Card -->
			<section
				id="bestiary-vitals"
				aria-label="Vitals and Defences"
				class="flex flex-col gap-3.5 rounded-md border border-border bg-card p-4"
			>
				<!-- Primary Vitals: HP / MP / Init -->
				<div class="grid grid-cols-3 gap-2">
					<div class="rounded-md border border-border bg-muted/40 px-3 py-2">
						<span
							class="block text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							HP
						</span>
						<span class="font-mono text-xl font-bold text-primary tabular-nums">
							{h.hp || '—'}
						</span>
					</div>
					<div class="rounded-md border border-border bg-muted/40 px-3 py-2">
						<span
							class="block text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							MP
						</span>
						<span class="font-mono text-xl font-bold text-foreground tabular-nums">
							{h.mp || '0'}
						</span>
					</div>
					<div class="rounded-md border border-border bg-muted/40 px-3 py-2">
						<span
							class="block text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							Init
						</span>
						<span class="font-mono text-xl font-bold text-secondary tabular-nums dark:text-accent">
							{h.init || '—'}
						</span>
					</div>
				</div>

				<!-- Speed & XP Inline Bar -->
				{#if h.speed || h.xp}
					<div
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 font-mono text-xs tabular-nums"
					>
						<span class="min-w-0 text-wrap wrap-break-word text-foreground">
							{h.speed ? `Speed: ${formatCommaSpacing(h.speed)}` : 'Speed: —'}
						</span>
						{#if h.xp}
							<span class="font-semibold text-secondary dark:text-accent">XP {h.xp}</span>
						{/if}
					</div>
				{/if}

				<!-- 5-Stat Defence Row (wraps evenly when values are long) -->
				<div
					class="flex flex-wrap items-stretch justify-evenly gap-1.5 border-t border-border pt-3 text-center"
				>
					<div
						class="flex min-w-13 flex-1 flex-col items-center justify-center overflow-hidden rounded-md border border-border bg-muted/40 px-1.5 py-2"
						title={parsedReflex.flatFooted
							? `Reflex ${parsedReflex.value} (flat-footed ${parsedReflex.flatFooted})`
							: parsedReflex.note
								? `Reflex ${parsedReflex.value} (${parsedReflex.note})`
								: undefined}
					>
						<span
							class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							Ref
						</span>
						<span
							class="font-mono text-sm font-bold text-wrap wrap-break-word text-foreground tabular-nums"
						>
							{parsedReflex.value}
						</span>
						{#if parsedReflex.flatFooted}
							<span
								class="mt-0.5 font-mono text-[10px] leading-none text-muted-foreground tabular-nums"
							>
								FF {parsedReflex.flatFooted}
							</span>
						{:else if parsedReflex.note}
							<span
								class="mt-0.5 max-w-full font-mono text-[10px] leading-tight text-wrap wrap-break-word text-muted-foreground"
							>
								{parsedReflex.note}
							</span>
						{/if}
					</div>
					<div
						class="flex min-w-13 flex-1 flex-col items-center justify-center overflow-hidden rounded-md border border-border bg-muted/40 px-1.5 py-2"
					>
						<span
							class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							Fort
						</span>
						<span
							class="font-mono text-sm font-bold text-wrap wrap-break-word text-foreground tabular-nums"
						>
							{def.fort || '—'}
						</span>
					</div>
					<div
						class="flex min-w-13 flex-1 flex-col items-center justify-center overflow-hidden rounded-md border border-border bg-muted/40 px-1.5 py-2"
					>
						<span
							class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							Will
						</span>
						<span
							class="font-mono text-sm font-bold text-wrap wrap-break-word text-foreground tabular-nums"
						>
							{def.will || '—'}
						</span>
					</div>
					<div
						class="flex min-w-13 flex-1 flex-col items-center justify-center overflow-hidden rounded-md border border-border bg-muted/40 px-1.5 py-2"
					>
						<span
							class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							DR
						</span>
						<span
							class="font-mono text-sm font-bold text-wrap wrap-break-word text-secondary tabular-nums dark:text-accent"
						>
							{def.dr || '0'}
						</span>
					</div>
					<div
						class="flex min-w-13 flex-1 flex-col items-center justify-center overflow-hidden rounded-md border border-border bg-muted/40 px-1.5 py-2"
					>
						<span
							class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
						>
							Thr
						</span>
						<span
							class="font-mono text-sm font-bold text-wrap wrap-break-word text-foreground tabular-nums"
						>
							{def.threshold || '—'}
						</span>
					</div>
				</div>

				<!-- Extra Defensive Traits -->
				{#if extraDefences.length > 0}
					<div class="flex flex-wrap items-center gap-1.5">
						{#each extraDefences as extra (extra.label)}
							<Badge variant={extra.accent ? 'secondary' : 'outline'} class="font-mono text-[11px]">
								{extra.label}: {extra.value}
							</Badge>
						{/each}
					</div>
				{/if}
			</section>

			<!-- 6 Core Attributes -->
			{#if attributeEntries.length > 0}
				<section
					id="bestiary-attributes"
					aria-label="Attributes"
					class="grid grid-cols-3 gap-2 rounded-md border border-border bg-card p-4 text-center"
				>
					{#each attributeEntries as attr (attr.key)}
						<div class="rounded-md border border-border bg-muted/40 px-2 py-2">
							<span
								class="block text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
							>
								{attr.key}
							</span>
							<span class="font-mono text-sm font-bold text-foreground tabular-nums">
								{attr.value}{#if attr.mod}
									<span class="text-xs font-semibold text-secondary dark:text-accent">
										({attr.mod})
									</span>
								{/if}
							</span>
						</div>
					{/each}
				</section>
			{/if}

			<!-- Senses & Behavior -->
			{#if hasSensesOrBehavior}
				<section
					aria-label="Senses and Behavior"
					class="flex flex-col divide-y divide-border rounded-md border border-border bg-card px-4 py-1"
				>
					{#if h.senses}
						<div class="flex min-w-0 flex-col gap-0.5 py-2.5">
							<span
								class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
							>
								Senses
							</span>
							<span class="text-sm text-wrap wrap-break-word text-foreground">
								{formatCommaSpacing(h.senses)}
							</span>
						</div>
					{/if}
					{#if h.behavior}
						<div class="flex min-w-0 flex-col gap-0.5 py-2.5">
							<span
								class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
							>
								Behavior
							</span>
							<span class="text-sm text-wrap wrap-break-word text-muted-foreground">
								{formatCommaSpacing(h.behavior)}
							</span>
						</div>
					{/if}
				</section>
			{/if}

			<!-- Languages -->
			{#if h.languages}
				<section
					id="bestiary-languages"
					aria-labelledby="bestiary-languages-heading"
					class="flex flex-col gap-2 rounded-md border border-border bg-card p-4"
				>
					<h2
						id="bestiary-languages-heading"
						class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent"
					>
						Languages
					</h2>
					<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
						{formatCommaSpacing(h.languages)}
					</p>
				</section>
			{/if}
		</aside>

		<!-- Wide Right Combat & Lore Stage (8 cols) -->
		<div class="flex min-w-0 flex-col gap-5 lg:col-span-8">
			<!-- Offence, Spellcasting & Affinities -->
			<section
				id="bestiary-offence"
				class="flex flex-col gap-4 rounded-md border border-border bg-card p-4 sm:p-5"
			>
				<header
					class="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3"
				>
					<h2
						class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent"
					>
						Offence, Spellcasting &amp; Affinities
					</h2>
					{#if off.space || off.reach}
						<span class="font-mono text-xs text-muted-foreground tabular-nums">
							{[off.space ? `Space ${off.space}` : null, off.reach ? `Reach ${off.reach}` : null]
								.filter(Boolean)
								.join(' · ')}
						</span>
					{/if}
				</header>

				<!-- Attacks Grid -->
				{#if off.attacks && off.attacks.length > 0}
					<div class="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-3">
						{#each off.attacks as attack, index (`${formatMonsterAttack(attack)}-${index}`)}
							{@const attackRange = resolveMonsterAttackWeaponRange(attack, {
								monsterSize: h.size
							})}
							<div class="flex flex-col gap-1.5 rounded-md border border-border bg-muted/40 p-3">
								{#if typeof attack === 'string'}
									<span class="text-sm font-medium text-foreground">{attack}</span>
								{:else}
									<div class="flex items-start justify-between gap-2">
										<span class="font-serif text-base font-bold text-foreground">
											{[attack.type, attack.name].filter(Boolean).join(' · ')}
										</span>
										{#if attack.bonus}
											<span class="shrink-0 font-mono text-sm font-bold text-primary tabular-nums">
												{attack.bonus}
											</span>
										{/if}
									</div>
									{#if attack.damage || attack.notes}
										<p class="font-mono text-xs text-secondary dark:text-accent">
											{[attack.damage, attack.notes].filter(Boolean).join(' · ')}
										</p>
									{/if}
								{/if}
								{#if attackRange}
									<WeaponRangeDisplay profile={attackRange} variant="compact" />
								{/if}
							</div>
						{/each}
					</div>
				{:else}
					<p class="text-sm text-muted-foreground">No listed weapon or natural attacks.</p>
				{/if}

				<!-- Known Spells, High Arcana & Performances -->
				{#if hasSpellcasting}
					<div
						class="flex flex-col gap-3 border-t border-border pt-3.5 sm:flex-row sm:flex-wrap sm:justify-evenly"
					>
						{#if spellLinks.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Known Spells{off.spell_check ? ` (${off.spell_check})` : ''}
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{#each spellLinks as link, idx (`${link.target}-${link.label}-${idx}`)}<CompendiumItemLink
											type="magick"
											target={link.target}
											sourceId={monster.source_id}
											class="font-medium text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:decoration-primary"
											>{link.label}</CompendiumItemLink
										>{#if idx < spellLinks.length - 1}<span class="text-muted-foreground"
												>{COMMA_SEP}</span
											>{/if}{/each}
								</p>
							</div>
						{/if}

						{#if highArcanaLinks.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									High Arcana
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{#each highArcanaLinks as link, idx (`${link.target}-${link.label}-${idx}`)}<CompendiumItemLink
											type="high_arcana"
											target={link.target}
											sourceId={monster.source_id}
											class="font-medium text-secondary underline decoration-secondary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary dark:text-accent dark:decoration-accent/40 dark:hover:text-primary"
											>{link.label}</CompendiumItemLink
										>{#if idx < highArcanaLinks.length - 1}<span class="text-muted-foreground"
												>{COMMA_SEP}</span
											>{/if}{/each}
								</p>
							</div>
						{/if}

						{#if performanceLinks.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Performances{off.performance_check ? ` (${off.performance_check})` : ''}
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{#each performanceLinks as link, idx (`${link.target}-${link.label}-${idx}`)}<CompendiumItemLink
											type="performances"
											target={link.target}
											sourceId={monster.source_id}
											class="font-medium text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:decoration-primary"
											>{link.label}</CompendiumItemLink
										>{#if idx < performanceLinks.length - 1}<span class="text-muted-foreground"
												>{COMMA_SEP}</span
											>{/if}{/each}
								</p>
							</div>
						{/if}
					</div>
				{/if}

				<!-- Immunities, Resistances & Weaknesses -->
				{#if hasAffinities}
					<div
						class="flex flex-col gap-3 border-t border-border pt-3.5 sm:flex-row sm:flex-wrap sm:justify-evenly"
					>
						{#if immunityPills.length > 0}
							<div class="flex min-w-40 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Immunities
								</span>
								<p
									class="text-sm leading-relaxed font-medium text-wrap wrap-break-word text-primary"
								>
									{formatCommaSpacing(immunityPills.join(', '))}
								</p>
							</div>
						{/if}

						{#if resistancePills.length > 0}
							<div class="flex min-w-40 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Resistances
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{formatCommaSpacing(resistancePills.join(', '))}
								</p>
							</div>
						{/if}

						{#if weaknessPills.length > 0}
							<div class="flex min-w-40 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Weaknesses
								</span>
								<p
									class="text-sm leading-relaxed font-medium text-wrap wrap-break-word text-destructive"
								>
									{formatCommaSpacing(weaknessPills.join(', '))}
								</p>
							</div>
						{/if}
					</div>
				{/if}
			</section>

			<!-- Special Abilities, Skills & Technicks -->
			<section
				id="bestiary-abilities"
				class="flex flex-col gap-4 rounded-md border border-border bg-card p-4 sm:p-5"
			>
				<header class="border-b border-border pb-3">
					<h2
						class="text-xs font-semibold tracking-wider text-secondary uppercase dark:text-accent"
					>
						Special Abilities, Skills &amp; Technicks
					</h2>
				</header>

				{#if monster.abilities && monster.abilities.length > 0}
					<div class="grid grid-cols-1 gap-2.5 md:grid-cols-2">
						{#each monster.abilities as ability, idx (`${ability.name}-${idx}`)}
							<div class="flex flex-col gap-1 rounded-md border border-border bg-muted/40 p-3">
								<h3 class="font-serif text-base font-bold text-foreground">{ability.name}</h3>
								{#if ability.description}
									<p class="text-sm leading-relaxed text-pretty text-muted-foreground">
										{ability.description}
									</p>
								{/if}
							</div>
						{/each}
					</div>
				{/if}

				{#if hasSkillsOrTraits}
					<div
						class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:justify-evenly {monster.abilities
							?.length
							? 'border-t border-border pt-3.5'
							: ''}"
					>
						{#if skillLinks.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Skills
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{#each skillLinks as link, idx (`${link.target}-${link.label}-${idx}`)}<CompendiumItemLink
											type="skills"
											target={link.target}
											sourceId={monster.source_id}
											class="font-medium text-secondary underline decoration-secondary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary dark:text-accent dark:decoration-accent/40 dark:hover:text-primary"
											>{link.label}
											<span class="font-mono text-xs tabular-nums">{link.mod}</span
											></CompendiumItemLink
										>{#if idx < skillLinks.length - 1}<span class="text-muted-foreground"
												>{COMMA_SEP}</span
											>{/if}{/each}
								</p>
							</div>
						{/if}

						{#if technickLinks.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Technicks
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground">
									{#each technickLinks as link, idx (`${link.target}-${link.label}-${idx}`)}<CompendiumItemLink
											type="technicks"
											target={link.target}
											sourceId={monster.source_id}
											class="font-medium text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:decoration-primary"
											>{link.label}</CompendiumItemLink
										>{#if idx < technickLinks.length - 1}<span class="text-muted-foreground"
												>{COMMA_SEP}</span
											>{/if}{/each}
								</p>
							</div>
						{/if}

						{#if stats.talents && stats.talents.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Talents
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground/90">
									{formatCommaSpacing(stats.talents.join(', '))}
								</p>
							</div>
						{/if}

						{#if stats.class_features && stats.class_features.length > 0}
							<div class="flex min-w-44 flex-1 flex-col gap-1">
								<span
									class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
								>
									Class Features
								</span>
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground/90">
									{formatCommaSpacing(stats.class_features.join(', '))}
								</p>
							</div>
						{/if}
					</div>
				{:else if !monster.abilities?.length}
					<p class="text-sm text-muted-foreground">No special abilities or skills recorded.</p>
				{/if}
			</section>

			<!-- Related Bestiary Entries -->
			{#if related.length > 0}
				<section class="flex flex-col gap-3 print:hidden">
					<h2 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Related Bestiary Entries
					</h2>
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
						{#each related.slice(0, 3) as rel (rel.id)}
							<CompendiumItemLink type="monsters" target={rel} class="group block h-full">
								<Card.Root
									class="h-full justify-between py-3.5 transition-colors group-hover:border-primary"
								>
									<Card.Header class="px-4 py-0">
										<Card.Title class="font-serif text-base font-bold group-hover:text-primary">
											{rel.name}
										</Card.Title>
										{#if rel.subtitle}
											<Card.Description class="font-mono text-xs">{rel.subtitle}</Card.Description>
										{/if}
									</Card.Header>
								</Card.Root>
							</CompendiumItemLink>
						{/each}
					</div>
				</section>
			{/if}

			<!-- Previous / Next Footer Navigation -->
			{#if previous || next}
				<nav
					aria-label="Adjacent entries"
					class="flex flex-col gap-2 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between print:hidden"
				>
					{#if previous}
						<CompendiumItemLink
							type="monsters"
							target={previous}
							class="inline-flex min-h-10 items-center gap-1.5 py-1.5 text-sm font-semibold text-muted-foreground transition-colors hover:text-primary sm:min-h-0 sm:py-0"
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-4 shrink-0" />
							<span class="truncate">Previous: {previous.name}</span>
						</CompendiumItemLink>
					{:else}
						<span></span>
					{/if}
					{#if next}
						<CompendiumItemLink
							type="monsters"
							target={next}
							class="inline-flex min-h-10 items-center justify-end gap-1.5 py-1.5 text-sm font-semibold text-muted-foreground transition-colors hover:text-primary sm:min-h-0 sm:py-0"
						>
							<span class="truncate">Next: {next.name}</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} class="size-4 shrink-0" />
						</CompendiumItemLink>
					{/if}
				</nav>
			{/if}
		</div>
	</div>
</div>
