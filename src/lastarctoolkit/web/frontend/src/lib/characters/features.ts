import { parseClassRules } from '#lib/characters/calculator.js';
import type {
	AeonOption,
	CharacterFeatureUseState,
	ClassOption,
	ComputedCharacterSheet,
	FeatureUseReset,
	RaceOption
} from '#lib/characters/types.js';
import type { AeonStatRow } from '#lib/compendium/types.js';

export type SheetFeatureKind = 'class_feature' | 'talent' | 'technick' | 'racial_trait';

export interface ResolvedClassFeatureItem {
	id: string;
	name: string;
	className: string;
	classTier: 'base' | 'advanced';
	unlockedAtLevel: number;
	currentRank: number | null;
	description: string;
	detectedUses: DetectedUsageRule | null;
	mpCost: number | null;
}

export interface DetectedUsageRule {
	max: number;
	reset: FeatureUseReset;
	label: string;
}

export interface UnifiedSheetFeature {
	id: string;
	kind: SheetFeatureKind;
	name: string;
	subtitle: string;
	description: string;
	detectedUses: DetectedUsageRule | null;
	mpCost: number | null;
}

const GENERIC_PROGRESSION_PERKS = new Set([
	'talent',
	'bonus technick',
	'defence bonuses',
	'defense bonuses',
	'starting technicks',
	'starting technick'
]);

const WORD_NUMBERS: Record<string, number> = {
	once: 1,
	one: 1,
	twice: 2,
	two: 2,
	three: 3,
	four: 4,
	five: 5,
	six: 6
};

/**
 * Parse a default per-encounter or per-day usage cap from ability prose
 * (e.g., "once per encounter", "twice per day", "3 times per day", "1/encounter").
 */
export function detectUsageRuleFromText(text: string | null | undefined): DetectedUsageRule | null {
	if (!text) return null;
	const cleaned = text.trim();
	if (!cleaned) return null;

	const perMatch = cleaned.match(
		/\b(once|twice|one|two|three|four|five|six|\d+)\s*(?:times?\s*)?(?:per|\/)\s*(encounter|day|short rest|long rest)\b/i
	);
	if (perMatch) {
		const rawNum = perMatch[1].toLowerCase();
		const max = WORD_NUMBERS[rawNum] ?? Math.max(1, Number.parseInt(rawNum, 10) || 1);
		const rawPeriod = perMatch[2].toLowerCase();
		const reset: FeatureUseReset =
			rawPeriod === 'encounter' || rawPeriod === 'short rest' ? 'encounter' : 'day';
		return {
			max: Math.min(12, Math.max(1, max)),
			reset,
			label: `${max}/${reset === 'encounter' ? 'Encounter' : 'Day'}`
		};
	}

	const chargeMatch = cleaned.match(/\b(\d+)\s+charges?\b/i);
	if (chargeMatch) {
		const max = Math.min(12, Math.max(1, Number.parseInt(chargeMatch[1], 10) || 1));
		return {
			max,
			reset: 'day',
			label: `${max} Charges`
		};
	}

	return null;
}

/**
 * Parse a static MP cost from talent/technick/class feature prose
 * (e.g., "spend 4 MP", "costs 5 MP", "(3 MP)").
 */
export function detectMpCostFromText(text: string | null | undefined): number | null {
	if (!text) return null;
	const match = text.match(
		/\b(?:spend(?:ing)?|costs?|pay(?:ing)?|expends?|uses?)\s+(\d+)\s*MP\b|\((\d+)\s*MP\)/i
	);
	if (!match) return null;
	const raw = match[1] ?? match[2];
	const parsed = Number.parseInt(raw, 10);
	return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

function normalizePerkBaseName(raw: string): { baseName: string; rank: number | null } {
	const cleaned = raw.trim();
	const rankMatch = cleaned.match(/^(.+?)\s+(?:\+?(\d+)|([IVX]+))$/);
	if (rankMatch) {
		const base = rankMatch[1].trim();
		if (rankMatch[2]) {
			return { baseName: base, rank: Number.parseInt(rankMatch[2], 10) };
		}
		const roman = rankMatch[3].toUpperCase();
		const romanVal =
			roman === 'I' ? 1 : roman === 'II' ? 2 : roman === 'III' ? 3 : roman === 'IV' ? 4 : null;
		if (romanVal !== null) {
			return { baseName: base, rank: romanVal };
		}
	}
	return { baseName: cleaned, rank: null };
}

/**
 * Derive unlocked Class Features for every allocated class from its progression table
 * (`level_perks`) and `class_features` descriptions.
 */
export function resolveUnlockedClassFeatures(
	sheet: ComputedCharacterSheet,
	classesCatalog: readonly ClassOption[],
	selectedClass: ClassOption | null
): ResolvedClassFeatureItem[] {
	const entries =
		sheet.classes.length > 0
			? sheet.classes
			: selectedClass
				? [
						{
							class_id: selectedClass.id,
							class_name: selectedClass.name,
							class_tier: selectedClass.class_tier ?? 'base',
							level: sheet.level
						}
					]
				: [];

	const results: ResolvedClassFeatureItem[] = [];

	for (const clsEntry of entries) {
		const clsOpt =
			(clsEntry.class_id != null
				? classesCatalog.find((c) => c.id === clsEntry.class_id)
				: undefined) ??
			(clsEntry.class_name
				? classesCatalog.find(
						(c) => c.name.trim().toLowerCase() === clsEntry.class_name!.trim().toLowerCase()
					)
				: undefined) ??
			(selectedClass && clsEntry.class_id === selectedClass.id ? selectedClass : null);

		if (!clsOpt) continue;
		const rules = parseClassRules(clsOpt);
		const className = clsOpt.name;
		const classTier = rules.class_tier;
		const unlockedLevel = Math.max(1, clsEntry.level);

		const descByBase = new Map<string, { name: string; description: string }>();
		for (const feat of rules.class_features ?? []) {
			if (!feat.name?.trim()) continue;
			descByBase.set(feat.name.trim().toLowerCase(), {
				name: feat.name.trim(),
				description: feat.description?.trim() ?? ''
			});
		}

		// Track each unlocked non-generic progression perk, aggregating rank/tier upgrades
		const byFeatureKey = new Map<string, ResolvedClassFeatureItem>();

		for (const perkRow of rules.progression ?? []) {
			if (perkRow.level > unlockedLevel) continue;
			for (const rawPerk of perkRow.features ?? []) {
				const trimmed = rawPerk.trim();
				if (!trimmed) continue;
				if (GENERIC_PROGRESSION_PERKS.has(trimmed.toLowerCase())) continue;

				const { baseName, rank } = normalizePerkBaseName(trimmed);
				const baseKey = baseName.toLowerCase();
				const matchedDesc = descByBase.get(baseKey) ?? descByBase.get(trimmed.toLowerCase());
				const displayName = matchedDesc?.name ?? baseName;
				const description = matchedDesc?.description ?? '';
				const featureId = `class_feature:${className.toLowerCase()}:${displayName.toLowerCase()}`;

				const existing = byFeatureKey.get(featureId);
				if (existing) {
					if (rank !== null && (existing.currentRank === null || rank > existing.currentRank)) {
						existing.currentRank = rank;
					}
				} else {
					byFeatureKey.set(featureId, {
						id: featureId,
						name: displayName,
						className,
						classTier,
						unlockedAtLevel: perkRow.level,
						currentRank: rank,
						description,
						detectedUses: detectUsageRuleFromText(description),
						mpCost: detectMpCostFromText(description)
					});
				}
			}
		}

		// Include any declared class_features that weren't explicitly named in progression rows
		for (const feat of rules.class_features ?? []) {
			const cleanName = feat.name?.trim();
			if (!cleanName) continue;
			const featureId = `class_feature:${className.toLowerCase()}:${cleanName.toLowerCase()}`;
			if (byFeatureKey.has(featureId)) continue;
			// Only surface class_features without level mentions or already reached
			const lvlGateMatch = feat.description?.match(/\bAt\s+(\d+)(?:st|nd|rd|th)\s+level\b/i);
			const requiredLvl = lvlGateMatch ? Number.parseInt(lvlGateMatch[1], 10) : 1;
			if (requiredLvl > unlockedLevel) continue;
			byFeatureKey.set(featureId, {
				id: featureId,
				name: cleanName,
				className,
				classTier,
				unlockedAtLevel: requiredLvl,
				currentRank: null,
				description: feat.description?.trim() ?? '',
				detectedUses: detectUsageRuleFromText(feat.description),
				mpCost: detectMpCostFromText(feat.description)
			});
		}

		results.push(
			...[...byFeatureKey.values()].sort(
				(a, b) => a.unlockedAtLevel - b.unlockedAtLevel || a.name.localeCompare(b.name)
			)
		);
	}

	return results;
}

/**
 * Reset tracked feature uses matching the requested rest scope (`encounter` or `day`).
 * A `day` reset (Long/Full Rest) resets both `encounter` and `day` abilities while
 * preserving `custom` manual trackers.
 */
export function resetFeatureUsesForRest(
	current: Record<string, CharacterFeatureUseState> | undefined,
	scope: 'encounter' | 'day'
): Record<string, CharacterFeatureUseState> {
	if (!current) return {};
	const next: Record<string, CharacterFeatureUseState> = {};
	for (const [key, entry] of Object.entries(current)) {
		const shouldReset =
			scope === 'day'
				? entry.reset === 'encounter' || entry.reset === 'day'
				: entry.reset === 'encounter';
		next[key] = shouldReset ? { ...entry, used: 0 } : { ...entry };
	}
	return next;
}

export function buildUnifiedSheetFeatures(params: {
	classFeatures: readonly ResolvedClassFeatureItem[];
	talents: readonly { name: string; treeName: string; description?: string }[];
	technicks: readonly {
		name: string;
		count: number;
		isStarting: boolean;
		description: string;
		special: string;
	}[];
	race: RaceOption | null;
}): UnifiedSheetFeature[] {
	const list: UnifiedSheetFeature[] = [];
	for (const cf of params.classFeatures) {
		const rankLabel = cf.currentRank != null ? ` (Rank ${cf.currentRank})` : '';
		list.push({
			id: cf.id,
			kind: 'class_feature',
			name: `${cf.name}${rankLabel}`,
			subtitle: `${cf.className} · Lv ${cf.unlockedAtLevel}`,
			description: cf.description,
			detectedUses: cf.detectedUses,
			mpCost: cf.mpCost
		});
	}
	for (const tal of params.talents) {
		const text = tal.description ?? '';
		list.push({
			id: `talent:${tal.name.trim().toLowerCase()}`,
			kind: 'talent',
			name: tal.name,
			subtitle: `${tal.treeName} Tree`,
			description: text,
			detectedUses: detectUsageRuleFromText(text),
			mpCost: detectMpCostFromText(text)
		});
	}
	for (const tech of params.technicks) {
		const combinedText = [tech.description, tech.special].filter(Boolean).join(' ');
		list.push({
			id: `technick:${tech.name.trim().toLowerCase()}`,
			kind: 'technick',
			name: tech.count > 1 ? `${tech.name} (×${tech.count})` : tech.name,
			subtitle: tech.isStarting ? 'Starting Technick' : 'Technick',
			description: tech.description,
			detectedUses: detectUsageRuleFromText(combinedText),
			mpCost: detectMpCostFromText(combinedText)
		});
	}
	for (const trait of params.race?.traits ?? []) {
		const text = trait.description ?? '';
		list.push({
			id: `racial:${trait.name.trim().toLowerCase()}`,
			kind: 'racial_trait',
			name: trait.name,
			subtitle: params.race?.name ?? 'Racial Trait',
			description: text,
			detectedUses: detectUsageRuleFromText(text),
			mpCost: detectMpCostFromText(text)
		});
	}
	return list;
}

/**
 * Resolve an Aeon's stat progression row for a given Summoner class level (clamped to available rows),
 * plus parsed numeric max HP/MP and summoning MP cost.
 */
export function resolveAeonStatsForLevel(
	aeon: AeonOption,
	summonerLevel: number,
	mndMod: number
): {
	effectiveLevel: number;
	row: AeonStatRow | null;
	maxHp: number;
	maxMp: number;
	summonMpCost: number | null;
	durationTurns: number;
} {
	const rows = [...(aeon.stat_progression ?? [])].sort((a, b) => a.level - b.level);
	const clampedLevel = Math.max(1, Math.min(10, Math.trunc(summonerLevel || 1)));
	let row: AeonStatRow | null = null;
	if (rows.length > 0) {
		row = rows.find((r) => r.level === clampedLevel) ?? null;
		if (!row) {
			const lower = rows.filter((r) => r.level <= clampedLevel);
			row = lower.length > 0 ? lower[lower.length - 1] : rows[0];
		}
	}

	const parseStatInt = (val: string | undefined): number => {
		if (!val) return 0;
		const m = String(val).match(/\d+/);
		return m ? Number.parseInt(m[0], 10) : 0;
	};

	const maxHp = parseStatInt(row?.hp);
	const maxMp = parseStatInt(row?.mp);

	let summonMpCost: number | null = null;
	const costText = aeon.summon_cost ?? '';
	const multMatch = costText.match(/(\d+)\s*[x×]\s*summoner/i);
	if (multMatch) {
		summonMpCost = Number.parseInt(multMatch[1], 10) * clampedLevel;
	} else {
		const flatMatch = costText.match(/(\d+)\s*MP/i);
		if (flatMatch) {
			summonMpCost = Number.parseInt(flatMatch[1], 10);
		}
	}

	const durationTurns = Math.max(1, 5 + Math.trunc(mndMod || 0));

	return {
		effectiveLevel: row?.level ?? clampedLevel,
		row,
		maxHp,
		maxMp,
		summonMpCost,
		durationTurns
	};
}
