import type { CharacterEquipmentItem } from '#lib/characters/types.js';

export type LearnableRepertoireKind = 'magick' | 'performances';

export interface LearnableScrollTarget {
	kind: LearnableRepertoireKind;
	name: string;
	school?: string;
}

export interface EquipageScrollLike {
	name: string;
	category?: string | null;
	effect?: string | null;
	description?: string | null;
	magicks?: readonly string[] | null;
	performances?: readonly string[] | null;
}

const LEARN_EFFECT_PATTERN = /^\s*learn\s+([^.\n]+?)\.?\s*$/i;
const SCROLL_PREFIX_PATTERN = /^(?:magick\s+|spell\s+)?scroll\s+of\s+/i;
const SCROLL_SUFFIX_PATTERN = /\s+(?:magick\s+|spell\s+)?scroll$/i;
const SCORE_PREFIX_PATTERN = /^(?:orchestral\s+)?score\s+of\s+/i;
const SCORE_SUFFIX_PATTERN = /\s+(?:orchestral\s+)?score$/i;
const MAGICK_SCROLL_SCHOOL_PATTERN = /^([a-z]+\s+magick)\s+scrolls?$/i;

export function isMagickScrollCategory(category: string | null | undefined): boolean {
	const normalized = (category ?? '').trim().toLowerCase();
	if (!normalized) return false;
	return (
		normalized.endsWith('magick scrolls') ||
		normalized.endsWith('magick scroll') ||
		normalized === 'spell scrolls' ||
		normalized === 'spell scroll'
	);
}

export function isOrchestralScoreCategory(category: string | null | undefined): boolean {
	const normalized = (category ?? '').trim().toLowerCase();
	return normalized === 'orchestral scores' || normalized === 'orchestral score';
}

export function isLearnableScrollOrScore(
	item: Pick<EquipageScrollLike, 'category'> | null | undefined
): boolean {
	if (!item) return false;
	return isMagickScrollCategory(item.category) || isOrchestralScoreCategory(item.category);
}

export function extractMagickSchoolFromScrollCategory(
	category: string | null | undefined
): string | undefined {
	const trimmed = (category ?? '').trim();
	const match = MAGICK_SCROLL_SCHOOL_PATTERN.exec(trimmed);
	return match?.[1]?.trim() || undefined;
}

export function resolveScrollOrScoreTarget(
	item: EquipageScrollLike | null | undefined
): LearnableScrollTarget | null {
	if (!item) return null;

	if (isMagickScrollCategory(item.category)) {
		const school = extractMagickSchoolFromScrollCategory(item.category);
		const explicit = item.magicks?.find((m) => m && m.trim().length > 0)?.trim();
		if (explicit) {
			return { kind: 'magick', name: explicit, school };
		}
		for (const rawText of [item.effect, item.description]) {
			if (!rawText) continue;
			const match = LEARN_EFFECT_PATTERN.exec(rawText);
			if (match?.[1]?.trim()) {
				return { kind: 'magick', name: match[1].trim(), school };
			}
		}
		const cleaned = (item.name ?? '')
			.trim()
			.replace(SCROLL_PREFIX_PATTERN, '')
			.replace(SCROLL_SUFFIX_PATTERN, '')
			.trim();
		return cleaned ? { kind: 'magick', name: cleaned, school } : null;
	}

	if (isOrchestralScoreCategory(item.category)) {
		const explicit = item.performances?.find((p) => p && p.trim().length > 0)?.trim();
		if (explicit) {
			return { kind: 'performances', name: explicit };
		}
		for (const rawText of [item.effect, item.description]) {
			if (!rawText) continue;
			const match = LEARN_EFFECT_PATTERN.exec(rawText);
			if (match?.[1]?.trim()) {
				return { kind: 'performances', name: match[1].trim() };
			}
		}
		const cleaned = (item.name ?? '')
			.trim()
			.replace(SCORE_PREFIX_PATTERN, '')
			.replace(SCORE_SUFFIX_PATTERN, '')
			.trim();
		return cleaned ? { kind: 'performances', name: cleaned } : null;
	}

	return null;
}

export function hasLearnedEntry(
	knownList: readonly string[],
	targetName: string | null | undefined
): boolean {
	const targetLow = (targetName ?? '').trim().toLowerCase();
	if (!targetLow) return false;
	return knownList.some((entry) => entry.trim().toLowerCase() === targetLow);
}

export interface LearnRepertoireMutationResult {
	entries: string[];
	equipment: CharacterEquipmentItem[];
	added: boolean;
	replacedName: string | null;
	consumedItemName: string | null;
	remainingAfterUse: number | null;
}

/**
 * Apply a confirmed spell or performance learning action (regular add or override),
 * optionally decrementing or removing the consumed scroll/score from `equipment`.
 */
export function applyLearnRepertoireEntry(params: {
	entries: readonly string[];
	newName: string;
	overrideName?: string | null;
	equipment: readonly CharacterEquipmentItem[];
	consumeEquipmentIndex?: number | null;
}): LearnRepertoireMutationResult {
	const cleanNew = params.newName.trim();
	const newLow = cleanNew.toLowerCase();
	const overrideLow = params.overrideName?.trim().toLowerCase() || null;

	const alreadyKnown = params.entries.some((e) => e.trim().toLowerCase() === newLow);
	let nextEntries = [...params.entries];
	let replacedName: string | null = null;
	let added = false;

	if (cleanNew && !alreadyKnown) {
		if (overrideLow) {
			const replaceIdx = nextEntries.findIndex((e) => e.trim().toLowerCase() === overrideLow);
			if (replaceIdx >= 0) {
				replacedName = nextEntries[replaceIdx];
				nextEntries[replaceIdx] = cleanNew;
				added = true;
			} else {
				nextEntries = [...nextEntries, cleanNew];
				added = true;
			}
		} else {
			nextEntries = [...nextEntries, cleanNew];
			added = true;
		}
	}

	let nextEquipment = [...params.equipment];
	let consumedItemName: string | null = null;
	let remainingAfterUse: number | null = null;

	const consumeIdx = params.consumeEquipmentIndex;
	if (added && consumeIdx != null && consumeIdx >= 0 && consumeIdx < nextEquipment.length) {
		const targetItem = nextEquipment[consumeIdx];
		consumedItemName = targetItem.name;
		if (targetItem.quantity > 1) {
			remainingAfterUse = targetItem.quantity - 1;
			nextEquipment[consumeIdx] = {
				...targetItem,
				quantity: remainingAfterUse
			};
		} else {
			remainingAfterUse = 0;
			nextEquipment = nextEquipment.filter((_, idx) => idx !== consumeIdx);
		}
	}

	return {
		entries: nextEntries,
		equipment: nextEquipment,
		added,
		replacedName,
		consumedItemName,
		remainingAfterUse
	};
}
