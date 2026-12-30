import {
	createApiError,
	formatOfflineErrorMessage,
	isOfflineHttpStatus,
	serverStatus
} from '#lib/api/status.svelte.js';
import { QueryCache } from '#lib/cache/queryCache.js';
import {
	CATEGORY_ICONS,
	CATEGORY_MAP,
	COMPENDIUM_CATEGORIES,
	COMPENDIUM_DOMAINS,
	DOMAIN_ICONS
} from '#lib/constants.js';

export { CATEGORY_ICONS, CATEGORY_MAP, COMPENDIUM_CATEGORIES, COMPENDIUM_DOMAINS, DOMAIN_ICONS };

export type ElementType =
	| 'monsters'
	| 'aeons'
	| 'classes'
	| 'talents'
	| 'races'
	| 'equipage'
	| 'magick'
	| 'high_arcana'
	| 'performances'
	| 'skills'
	| 'technicks';

export interface MonsterHeader {
	cr?: string;
	xp?: string;
	hp?: string;
	mp?: string;
	init?: string;
	speed?: string;
	senses?: string;
	alignment?: string;
	size?: string;
	type?: string;
	level?: string;
	behavior?: string;
	languages?: string;
	description?: string;
}

export interface MonsterDefence {
	ref?: string;
	fort?: string;
	will?: string;
	dr?: string;
	threshold?: string;
	fast_healing?: string;
	block?: string;
	parry?: string;
	dodge?: string;
	immunity?: string[];
	resistance?: string[];
	weakness?: string[];
	[key: string]: unknown;
}

export interface MonsterAttack {
	type?: string;
	name?: string;
	bonus?: string;
	damage?: string;
	notes?: string;
}

export type MonsterAttackEntry = string | MonsterAttack;

export interface MonsterOffence {
	attacks?: MonsterAttackEntry[];
	space?: string;
	reach?: string;
	spells?: string[];
	spell_check?: string;
	high_arcana?: string[];
	performances?: string[];
	performance_check?: string;
	[key: string]: unknown;
}

export interface MonsterStatistics {
	attributes?: Record<string, string | number>;
	class_features?: string[];
	talents?: string[];
	technicks?: string[];
	skills?: Record<string, string>;
}

export interface CompendiumEntryMeta {
	id?: number;
	source_id?: string;
	slug?: string;
}

export interface CompendiumNavEntry {
	id: number;
	name: string;
	slug: string;
	subtitle?: string;
	category?: string;
}

export interface MagickSiblingEntry {
	id: number;
	name: string;
	slug: string;
	mp_cost: number;
	school: string;
}

export interface HighArcanaCompatibilityItem {
	id?: number;
	name: string;
	slug: string;
	description?: string;
	compatible: boolean;
	reason: string;
	effect_summary?: string;
	note?: string;
}

export interface CompatibleSpellItem {
	id?: number;
	name: string;
	slug: string;
	school: string;
	mp_cost: number;
	time: string;
	target: string;
	compatible: boolean;
	reason: string;
	effect_summary?: string;
	note?: string;
}

export interface CompendiumLinkedEntry {
	type: 'magick' | 'performances';
	id?: number;
	name: string;
	slug: string;
	school?: string;
	mp_cost?: number;
	check?: string;
}

export interface SupplementalTalentTreeDetail extends SupplementalTalentTreeEntry {
	id: number;
	slug: string;
	source?: { uuid: string; name: string } | null;
}

export interface TalentTargetClassEntry {
	id: number;
	name: string;
	slug: string;
	class_tier?: 'base' | 'advanced';
	source_id?: string;
}

export interface EquipageCraftingRecipe {
	raw?: string;
	skill?: string | null;
	dc?: number | null;
	materials: EquipageCraftingMaterialEntry[];
}

export interface EquipageCraftedUsageEntry {
	id: number;
	name: string;
	slug: string;
	category: string;
	cost?: string;
	availability?: string;
	quantity: number;
	craft_skill?: string | null;
	craft_dc?: number | null;
	source_id?: string;
}

export interface EquipageDroppedByMonsterEntry {
	id: number;
	name: string;
	slug: string;
	cr?: string;
	level?: string;
	monster_type?: string;
	drop_type: 'equipped' | 'loot' | 'steal' | string;
	drop_rate?: string;
	quantity?: string;
	notes?: string;
	source_id?: string;
}

export interface CompendiumItemDetailResponse<T = CompendiumEntry> {
	type: ElementType;
	item: T;
	source: { uuid: string; name: string } | null;
	previous: CompendiumNavEntry | null;
	next: CompendiumNavEntry | null;
	related: CompendiumNavEntry[];
	siblings?: MagickSiblingEntry[];
	compatible_high_arcana?: HighArcanaCompatibilityItem[];
	compatible_spells?: CompatibleSpellItem[];
	linked_entry?: CompendiumLinkedEntry | null;
	supplemental_talent_trees?: SupplementalTalentTreeDetail[];
	target_class_entry?: TalentTargetClassEntry | null;
	crafting_recipe?: EquipageCraftingRecipe | null;
	used_to_craft?: EquipageCraftedUsageEntry[];
	dropped_by_monsters?: EquipageDroppedByMonsterEntry[];
}

export interface CompendiumBook {
	uuid: string;
	name: string;
	created_at?: string | null;
	last_updated?: string | null;
}

export interface NamedDescription {
	name: string;
	description: string;
}

export interface MonsterLootItem {
	name: string;
	quantity?: string;
	drop_rate?: string;
	notes?: string;
	equipage_id?: number;
	equipage_name?: string;
	equipage_slug?: string;
	equipage_category?: string;
	equipage_source_id?: string;
}

export interface MonsterItems {
	equipped?: MonsterLootItem[];
	loot?: MonsterLootItem[];
	steal?: MonsterLootItem[];
}

export interface MonsterEntry extends CompendiumEntryMeta {
	name: string;
	header?: MonsterHeader;
	defence?: MonsterDefence;
	offence?: MonsterOffence;
	statistics?: MonsterStatistics;
	abilities?: NamedDescription[];
	items?: MonsterItems;
}

export interface ClassLevelPerk {
	level: number;
	features: string[];
}

export interface ClassTalent {
	name: string;
	description: string;
	prerequisites?: string[];
}

export interface ClassTalentTree {
	name: string;
	description?: string;
	talents: ClassTalent[];
}

export interface SupplementalTalentTreeEntry extends CompendiumEntryMeta {
	name: string;
	target_class: string;
	target_class_tier?: 'base' | 'advanced' | 'general';
	description?: string;
	talents: ClassTalent[];
}

export interface ClassRequirements {
	min_level?: number | null;
	trained_skills?: string[];
	technicks?: string[];
	talents?: string;
	special?: NamedDescription[];
	raw?: string[];
}

export interface ClassExtraSection {
	title: string;
	content: string;
}

export interface ClassEntry extends CompendiumEntryMeta {
	name: string;
	class_tier?: 'base' | 'advanced';
	description?: string;
	requirements?: ClassRequirements | null;
	progression?: ClassLevelPerk[];
	class_features?: NamedDescription[];
	class_skills?: {
		trained?: string;
		skills?: string[];
	};
	hit_points?: string;
	mana_points?: string;
	defence_bonuses?: string;
	initiative?: string;
	starting_technicks?: string[];
	bonus_technicks?: string[];
	available_talent_trees?: string[];
	talent_trees?: ClassTalentTree[];
	starting_gold?: string;
	extra_sections?: ClassExtraSection[];
}

export interface RaceEntry extends CompendiumEntryMeta {
	name: string;
	metadata?: Record<string, string>;
	traits?: NamedDescription[];
	technicks?: string[];
}

export interface EquipageCraftingMaterialEntry {
	name: string;
	quantity: number;
	craft_skill?: string;
	craft_dc?: number;
	equipage_id?: number;
	equipage_name?: string;
	equipage_slug?: string;
	equipage_category?: string;
	equipage_source_id?: string;
}

export interface EquipageEntry extends CompendiumEntryMeta {
	name: string;
	category: string;
	cost?: string;
	availability?: string;
	description?: string;
	crafting?: string | null;
	crafting_materials?: EquipageCraftingMaterialEntry[];
	cursed_item?: string | null;
	bulk?: string | null;
	magicks?: string[];
	performances?: string[];
	[key: string]: unknown;
}

export interface AeonAbilityEntry {
	name: string;
	description: string;
	is_ultimate: boolean;
}

export interface AeonSpellTier {
	level: number;
	spells: string[];
	text: string;
}

export interface AeonTechnickTier {
	level: number;
	technicks: string[];
	text: string;
}

export interface AeonStatRow {
	level: number;
	hp: string;
	mp: string;
	attack: string;
	damage: string;
	ref: string;
	fort: string;
	will: string;
	dr: string;
	skills: string;
}

export interface AeonEntry extends CompendiumEntryMeta {
	name: string;
	title?: string | null;
	category: 'primal' | 'special_summon';
	affinity?: string | null;
	idol_name?: string | null;
	idol_availability?: string | null;
	idol_description?: string | null;
	summon_cost?: string | null;
	description?: string;
	speed?: string;
	size?: string;
	spells?: AeonSpellTier[];
	technicks?: AeonTechnickTier[];
	abilities?: AeonAbilityEntry[];
	stat_progression?: AeonStatRow[];
	table_notes?: string[];
}

export interface DCEffect {
	dc: number;
	description: string;
}

export interface MagickEntry extends CompendiumEntryMeta {
	name: string;
	school?: string;
	mp_cost?: number;
	description?: string;
	time?: string;
	target?: string;
	check?: string;
	dc_effects?: DCEffect[];
	special?: string;
}

export type HighArcanaEntry = NamedDescription & CompendiumEntryMeta;

export interface PerformanceEntry extends CompendiumEntryMeta {
	name: string;
	description?: string;
	check?: string;
	dc_effects?: DCEffect[];
	special?: string;
}

export interface SkillAction {
	name: string;
	trained_only?: boolean;
	description?: string;
}

export interface SkillEntry extends CompendiumEntryMeta {
	name: string;
	attribute?: string;
	trained_only?: boolean;
	armour_check_penalty?: boolean;
	classes?: string[];
	description?: string;
	actions?: SkillAction[];
	additional?: string;
	time?: string;
	retry?: string;
}

export interface TechnickEntry extends CompendiumEntryMeta {
	name: string;
	description?: string;
	prerequisites?: string[];
	special?: string;
}

export type CompendiumEntry =
	| MonsterEntry
	| AeonEntry
	| ClassEntry
	| SupplementalTalentTreeEntry
	| RaceEntry
	| EquipageEntry
	| MagickEntry
	| HighArcanaEntry
	| PerformanceEntry
	| SkillEntry
	| TechnickEntry;

export interface QueryResponse<T = CompendiumEntry> {
	type: ElementType;
	count: number;
	results: T[];
}

export interface QuerySchemaResponse {
	elements: Record<
		ElementType,
		{
			allowed_filters: string[];
			sort_fields: string[];
		}
	>;
}

export interface FilterOption {
	value: string;
	label: string;
}

export interface FilterFieldDef {
	key: string;
	label: string;
	placeholder: string;
	kind?: 'text' | 'number' | 'boolean' | 'select';
	options?: FilterOption[];
}

export interface CategoryMeta {
	type: ElementType;
	label: string;
	singular: string;
	domain: 'character' | 'equipment' | 'bestiary';
	subtitle: string;
	blurb: string;
	sortFields: { value: string; label: string }[];
	filters: FilterFieldDef[];
}

export interface DomainGroup {
	id: CategoryMeta['domain'];
	title: string;
	subtitle: string;
}

export function isElementType(val: string | null | undefined): val is ElementType {
	return Boolean(val && val in CATEGORY_MAP);
}

export function formatMonsterAttack(attack: MonsterAttackEntry): string {
	if (typeof attack === 'string') {
		return attack.trim();
	}
	const parts: string[] = [];
	if (attack.type?.trim()) parts.push(attack.type.trim());
	if (attack.name?.trim()) parts.push(attack.name.trim());
	if (attack.bonus?.trim()) parts.push(attack.bonus.trim());
	if (attack.damage?.trim()) parts.push(`(${attack.damage.trim()})`);
	if (attack.notes?.trim()) parts.push(attack.notes.trim());
	return parts.join(' ');
}

export interface ParsedReflexDefence {
	value: string;
	flatFooted: string | null;
	note: string | null;
}

export function parseReflexDefence(raw: string | number | undefined | null): ParsedReflexDefence {
	if (raw === undefined || raw === null) {
		return { value: '—', flatFooted: null, note: null };
	}
	const trimmed = String(raw).trim();
	if (!trimmed) {
		return { value: '—', flatFooted: null, note: null };
	}

	const parenMatch = /^(.+?)\s*\(([^)]+)\)\s*$/.exec(trimmed);
	if (!parenMatch) {
		return { value: trimmed, flatFooted: null, note: null };
	}

	const baseValue = parenMatch[1].trim() || trimmed;
	const inner = parenMatch[2].trim();

	const ffPrefix = /^(?:flat[\s-]?footed|ff)\s*[:=]?\s*(.+)$/i.exec(inner);
	if (ffPrefix) {
		return { value: baseValue, flatFooted: ffPrefix[1].trim(), note: null };
	}
	const ffSuffix = /^(.+?)\s+(?:flat[\s-]?footed|ff)$/i.exec(inner);
	if (ffSuffix) {
		return { value: baseValue, flatFooted: ffSuffix[1].trim(), note: null };
	}

	return { value: baseValue, flatFooted: null, note: inner };
}

export type CompendiumItemTarget = string | { id?: number | null; name: string; slug?: string };

export interface ResolvedCompendiumLink {
	label: string;
	target: string;
}

const SKILL_LINK_ALIASES: Record<string, string> = {
	'light wpn': 'Light Weapon'
};

const PARENTHETICAL_STRIP_TYPES = new Set<ElementType>([
	'technicks',
	'skills',
	'magick',
	'high_arcana',
	'performances',
	'classes'
]);

const ARMOUR_PROFICIENCY_PATTERN = /^armou?r\s+proficiency\s*\(([^)]+)\)$/i;
const TRAILING_FOOTNOTE_PATTERN = /[*†]+$/;
const TRAILING_PARENTHETICAL_PATTERN = /^(.+?)\s*\(([^)]+)\)$/;

export function formatCommaSpacing(value: string): string {
	return value.replace(/,(?=\S)(?!\d{3}\b)/g, ', ');
}

export function normalizeCompendiumReferenceName(type: ElementType, rawName: string): string {
	const trimmed = rawName.trim();
	if (!trimmed) return trimmed;
	if (!PARENTHETICAL_STRIP_TYPES.has(type)) {
		return trimmed;
	}

	const withoutFootnote = trimmed.replace(TRAILING_FOOTNOTE_PATTERN, '').trim();
	if (!withoutFootnote) return trimmed;

	if (type === 'technicks') {
		const armourMatch = ARMOUR_PROFICIENCY_PATTERN.exec(withoutFootnote);
		if (armourMatch) {
			const qualifiers = armourMatch[1]
				.split(/\s*(?:,|\/|\band\b|&)\s*/i)
				.map((part) => part.trim())
				.filter(Boolean);
			if (qualifiers.length > 0) {
				return `Armour Proficiency (${qualifiers[0].toLowerCase()})`;
			}
		}
	}

	const parenMatch = TRAILING_PARENTHETICAL_PATTERN.exec(withoutFootnote);
	const baseName = parenMatch ? parenMatch[1].trim() : withoutFootnote;

	if (type === 'skills') {
		const alias = SKILL_LINK_ALIASES[baseName.toLowerCase()];
		if (alias) return alias;
	}

	if (type === 'technicks') {
		return baseName.replace(/\barmor\b/gi, 'Armour');
	}

	return baseName || withoutFootnote;
}

export function expandCompendiumEntityLinks(
	type: ElementType,
	rawName: string
): ResolvedCompendiumLink[] {
	const trimmed = rawName.trim();
	if (!trimmed) return [];

	if (type === 'technicks') {
		const withoutFootnote = trimmed.replace(TRAILING_FOOTNOTE_PATTERN, '').trim();
		const footnote = trimmed.slice(withoutFootnote.length);
		const armourMatch = ARMOUR_PROFICIENCY_PATTERN.exec(withoutFootnote);
		if (armourMatch) {
			const qualifiers = armourMatch[1]
				.split(/\s*(?:,|\/|\band\b|&)\s*/i)
				.map((part) => part.trim())
				.filter(Boolean);
			if (qualifiers.length > 1) {
				return qualifiers.map((qualifier) => ({
					label: `Armour Proficiency (${qualifier})${footnote}`,
					target: `Armour Proficiency (${qualifier.toLowerCase()})`
				}));
			}
			if (qualifiers.length === 1) {
				return [
					{
						label: trimmed,
						target: `Armour Proficiency (${qualifiers[0].toLowerCase()})`
					}
				];
			}
		}
	}

	return [
		{
			label: formatCommaSpacing(trimmed),
			target: normalizeCompendiumReferenceName(type, trimmed)
		}
	];
}

export function slugifyEntryName(name: string): string {
	return (
		name
			.trim()
			.toLowerCase()
			.replace(/[^a-z0-9]+/g, '-')
			.replace(/^-+|-+$/g, '') || 'item'
	);
}

export function getCompendiumItemSegment(target: CompendiumItemTarget): string {
	if (typeof target === 'string') {
		return slugifyEntryName(target);
	}
	return (
		target.slug?.trim() ||
		(target.id != null
			? `${target.id}-${slugifyEntryName(target.name)}`
			: slugifyEntryName(target.name))
	);
}

const ID_SLUG_PATTERN = /^\d+(?:-.+)?$/;

export function isNameBasedCompendiumTarget(
	target: CompendiumItemTarget,
	segment?: string
): boolean {
	if (typeof target === 'string') {
		return true;
	}
	if (target.id != null) {
		return false;
	}
	const resolvedSegment = segment ?? getCompendiumItemSegment(target);
	return !ID_SLUG_PATTERN.test(resolvedSegment);
}

export function buildCompendiumItemSourceQuery(
	target: CompendiumItemTarget,
	sourceId?: string | null,
	segment?: string
): string {
	const trimmedSourceId = sourceId?.trim();
	if (!trimmedSourceId || !isNameBasedCompendiumTarget(target, segment)) {
		return '';
	}
	return `?source_id=${encodeURIComponent(trimmedSourceId)}`;
}

export function buildCompendiumItemPath(
	type: ElementType,
	target: CompendiumItemTarget,
	sourceId?: string | null
): string {
	const resolved =
		typeof target === 'string' ? normalizeCompendiumReferenceName(type, target) : target;
	const segment = getCompendiumItemSegment(resolved);
	const sourceQuery = buildCompendiumItemSourceQuery(resolved, sourceId, segment);
	return `/compendium/${type}/${encodeURIComponent(segment)}${sourceQuery}`;
}

export const COMPATIBLE_SPELLS_BATCH_SIZE = 24;

export function resolveNextVisibleSpellCount(
	currentVisible: number,
	totalFiltered: number,
	batchSize: number = COMPATIBLE_SPELLS_BATCH_SIZE
): number {
	const safeTotal = Math.max(0, Math.floor(totalFiltered));
	const safeBatch = Math.max(1, Math.floor(batchSize));
	const safeCurrent = Math.max(0, Math.floor(currentVisible));
	if (safeTotal === 0) return 0;
	return Math.min(safeTotal, Math.max(safeBatch, safeCurrent + safeBatch));
}

export function resolveEffectiveSpellSchoolFilter(
	selectedSchool: string,
	availableSchools: readonly string[]
): string {
	if (selectedSchool === 'all') return 'all';
	return availableSchools.includes(selectedSchool) ? selectedSchool : 'all';
}

export function filterCompatibleSpells(
	spells: readonly CompatibleSpellItem[],
	searchQuery: string,
	selectedSchool: string,
	availableSchools: readonly string[]
): CompatibleSpellItem[] {
	const effectiveSchool = resolveEffectiveSpellSchoolFilter(selectedSchool, availableSchools);
	const q = searchQuery.trim().toLowerCase();
	return spells.filter((sp) => {
		if (effectiveSchool !== 'all' && sp.school !== effectiveSchool) return false;
		if (q) {
			const haystack = `${sp.name} ${sp.school} ${sp.effect_summary ?? ''}`.toLowerCase();
			if (!haystack.includes(q)) return false;
		}
		return true;
	});
}

export function getEntryKey(type: ElementType, entry: CompendiumEntry): string {
	if (entry.id != null) {
		return `${type}:id:${entry.id}`;
	}
	const sourcePrefix = entry.source_id ? `${entry.source_id}:` : '';
	if (type === 'equipage') {
		const eq = entry as EquipageEntry;
		return `${type}:${sourcePrefix}${eq.category ?? ''}:${eq.name}`;
	}
	if (type === 'talents') {
		const tree = entry as SupplementalTalentTreeEntry;
		return `${type}:${sourcePrefix}${tree.target_class ?? ''}:${tree.name}`;
	}
	return `${type}:${sourcePrefix}${entry.name}`;
}

const BOOKS_CACHE_TTL_MS = 10 * 60 * 1000;
const COMPENDIUM_QUERY_CACHE_TTL_MS = 5 * 60 * 1000;
const COMPENDIUM_ITEM_CACHE_TTL_MS = 10 * 60 * 1000;

const booksCache = new QueryCache<CompendiumBook[]>({
	ttlMs: BOOKS_CACHE_TTL_MS,
	maxEntries: 1
});
const compendiumQueryCache = new QueryCache<QueryResponse>({
	ttlMs: COMPENDIUM_QUERY_CACHE_TTL_MS,
	maxEntries: 100
});
const compendiumItemCache = new QueryCache<CompendiumItemDetailResponse>({
	ttlMs: COMPENDIUM_ITEM_CACHE_TTL_MS,
	maxEntries: 150
});

export function clearCompendiumCache(): void {
	booksCache.clear();
	compendiumQueryCache.clear();
	compendiumItemCache.clear();
}

export interface CompendiumFetchOptions {
	signal?: AbortSignal;
	fetch?: typeof fetch;
	bypassCache?: boolean;
}

function normalizeFetchOptions(
	signalOrOptions?: AbortSignal | CompendiumFetchOptions
): CompendiumFetchOptions {
	if (!signalOrOptions) return {};
	if (typeof AbortSignal !== 'undefined' && signalOrOptions instanceof AbortSignal) {
		return { signal: signalOrOptions };
	}
	return signalOrOptions as CompendiumFetchOptions;
}

async function fetchJsonWithOfflineCheck<T>(
	fetchFn: typeof fetch,
	url: string,
	fallbackLabel: string,
	signal?: AbortSignal
): Promise<T> {
	let response: Response;
	try {
		response = await fetchFn(url, { signal });
	} catch (err) {
		if (err instanceof DOMException && err.name === 'AbortError') {
			throw err;
		}
		const msg = formatOfflineErrorMessage(fallbackLabel);
		serverStatus.markOffline(msg);
		throw createApiError(msg, { offline: true });
	}

	if (!response.ok) {
		let detail: string | null = null;
		try {
			const payload = await response.json();
			if (payload?.detail) detail = String(payload.detail);
		} catch {
			// non-JSON body (e.g. proxy 500/502/503/504)
		}
		const offline = isOfflineHttpStatus(response.status, Boolean(detail));
		if (offline) {
			const msg = formatOfflineErrorMessage(fallbackLabel);
			serverStatus.markOffline(msg);
			throw createApiError(msg, { status: response.status, offline: true });
		}
		serverStatus.reportResponse(response, Boolean(detail));
		throw createApiError(detail ?? `${fallbackLabel} (${response.status})`, {
			status: response.status,
			offline: false
		});
	}

	serverStatus.markOnline();
	return response.json() as Promise<T>;
}

export function fetchCompendiumBooks(
	signalOrOptions?: AbortSignal | CompendiumFetchOptions
): Promise<CompendiumBook[]> {
	const opts = normalizeFetchOptions(signalOrOptions);
	const fetchFn = opts.fetch ?? fetch;
	return booksCache.getOrFetch(
		'books',
		async (signal) => {
			const payload = await fetchJsonWithOfflineCheck<{
				count?: number;
				results?: CompendiumBook[];
			}>(fetchFn, '/v1/api/books', 'Failed to load source books', signal);
			return payload.results ?? [];
		},
		{ signal: opts.signal, bypassCache: opts.bypassCache }
	);
}

export function fetchCompendium(
	params: {
		type: ElementType;
		query?: string;
		name?: string;
		source_id?: string | string[];
		filters?: Record<string, string>;
		sort_by?: string;
		sort_order?: 'asc' | 'desc';
		limit?: number;
		offset?: number;
	},
	signalOrOptions?: AbortSignal | CompendiumFetchOptions
): Promise<QueryResponse> {
	const opts = normalizeFetchOptions(signalOrOptions);
	const fetchFn = opts.fetch ?? fetch;
	const search = new URLSearchParams();
	search.set('type', params.type);

	if (params.query?.trim()) search.set('query', params.query.trim());
	if (params.name?.trim()) search.set('name', params.name.trim());
	if (Array.isArray(params.source_id)) {
		const cleanedIds = [
			...new Set(params.source_id.map((rawId) => rawId.trim()).filter(Boolean))
		].sort();
		for (const cleaned of cleanedIds) {
			search.append('source_id', cleaned);
		}
	} else if (params.source_id?.trim()) {
		search.set('source_id', params.source_id.trim());
	}
	if (params.sort_by) search.set('sort_by', params.sort_by);
	if (params.sort_order) search.set('sort_order', params.sort_order);
	if (params.limit != null) search.set('limit', String(params.limit));
	if (params.offset != null && params.offset > 0) search.set('offset', String(params.offset));

	if (params.filters) {
		for (const key of Object.keys(params.filters).sort()) {
			const value = params.filters[key];
			if (value && value.trim()) {
				search.set(key, value.trim());
			}
		}
	}

	const url = `/v1/api/query?${search.toString()}`;
	return compendiumQueryCache.getOrFetch(
		url,
		(signal) =>
			fetchJsonWithOfflineCheck<QueryResponse>(
				fetchFn,
				url,
				`Failed to load ${params.type}`,
				signal
			),
		{ signal: opts.signal, bypassCache: opts.bypassCache }
	);
}

export function fetchCompendiumItemDetail<T = CompendiumEntry>(
	type: ElementType,
	identifier: string,
	options: {
		source_id?: string | null;
		signal?: AbortSignal;
		fetch?: typeof fetch;
		bypassCache?: boolean;
	} = {}
): Promise<CompendiumItemDetailResponse<T>> {
	const fetchFn = options.fetch ?? fetch;
	const search = new URLSearchParams();
	if (options.source_id?.trim()) {
		search.set('source_id', options.source_id.trim());
	}
	const qs = search.toString();
	const url = `/v1/api/compendium/${encodeURIComponent(type)}/${encodeURIComponent(identifier)}${qs ? `?${qs}` : ''}`;
	return compendiumItemCache.getOrFetch(
		url,
		(signal) =>
			fetchJsonWithOfflineCheck<CompendiumItemDetailResponse>(
				fetchFn,
				url,
				`Failed to load ${type} entry`,
				signal
			),
		{ signal: options.signal, bypassCache: options.bypassCache }
	) as Promise<CompendiumItemDetailResponse<T>>;
}
