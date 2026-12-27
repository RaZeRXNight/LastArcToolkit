import type { CompendiumBook } from '#lib/compendium/types.js';
import { collapseAllSourcesSelection, normalizeSourceIds } from '#lib/compendium/url-state.js';

/**
 * Extract the character's raw `enabled_source_ids` limitation from `character.data`.
 *
 * - `null`: All available sources enabled (unrestricted)
 * - `[]`: Explicitly zero sources enabled
 * - `string[]`: Restricted to the listed Book UUIDs
 */
export function extractCharacterSourceIds(
	rawData: Record<string, unknown> | null | undefined
): string[] | null {
	const raw = rawData?.enabled_source_ids;
	if (!Array.isArray(raw)) {
		return null;
	}
	return normalizeSourceIds(raw.filter((s): s is string => typeof s === 'string'));
}

/**
 * Intersect character-level source restrictions with optional campaign-level enabled sources,
 * mirroring the backend `/v1/api/characters/options` scoping logic.
 */
export function resolveSheetSourceIds(
	characterSourceIds: readonly string[] | null,
	campaignSourceIds: readonly string[] | null = null
): string[] | null {
	const charNormalized =
		characterSourceIds === null ? null : normalizeSourceIds(characterSourceIds);
	const campNormalized = campaignSourceIds === null ? null : normalizeSourceIds(campaignSourceIds);

	if (charNormalized === null && campNormalized === null) {
		return null;
	}
	if (charNormalized === null) {
		return campNormalized;
	}
	if (campNormalized === null) {
		return charNormalized;
	}

	const allowedByCampaign = new Set(campNormalized);
	return charNormalized.filter((id) => allowedByCampaign.has(id));
}

/**
 * Returns true when the effective source selection restricts the character to a subset
 * (including zero) of the available rulebooks.
 */
export function isSourceScopeRestricted(
	effectiveSourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): boolean {
	if (effectiveSourceIds === null) return false;
	if (effectiveSourceIds.length === 0) return true;
	if (books.length === 0) return true;
	return collapseAllSourcesSelection(effectiveSourceIds, books) !== null;
}

/**
 * Resolve human-readable source book names for an effective source selection.
 */
export function getEnabledSourceNames(
	effectiveSourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): string[] {
	if (books.length === 0) return [];
	if (effectiveSourceIds === null) {
		return books.map((b) => b.name);
	}
	const allowed = new Set(effectiveSourceIds);
	return books.filter((b) => allowed.has(b.uuid)).map((b) => b.name);
}

/**
 * Format a compact badge label summarizing an active source restriction.
 * Returns `null` when all sources are enabled (no restriction).
 */
export function formatSourceScopeLabel(
	effectiveSourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): string | null {
	if (!isSourceScopeRestricted(effectiveSourceIds, books)) {
		return null;
	}
	const ids = effectiveSourceIds ?? [];
	if (ids.length === 0) {
		return 'Sources: 0 books';
	}
	const names = getEnabledSourceNames(ids, books);
	if (names.length === 1) {
		return `Source: ${names[0]}`;
	}
	const count = names.length > 0 ? names.length : ids.length;
	return `Sources: ${count} ${count === 1 ? 'book' : 'books'}`;
}
