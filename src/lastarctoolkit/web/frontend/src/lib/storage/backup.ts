import type { CharacterFullRecord } from '#lib/characters/types.js';
import type { SavedSourcesPreference } from '#lib/compendium/url-state.js';
import {
	VAULT_SCHEMA_VERSION,
	type LocalCharacterEnvelope,
	type SingleCharacterExport,
	type VaultBackupBundle
} from './types.js';

export function nowIsoString(): string {
	return new Date().toISOString();
}

export function nextMonotonicIsoString(previousIso?: string | null): string {
	const nowMs = Date.now();
	if (previousIso) {
		const prevMs = Date.parse(previousIso);
		if (Number.isFinite(prevMs) && nowMs <= prevMs) {
			return new Date(prevMs + 1).toISOString();
		}
	}
	return new Date(nowMs).toISOString();
}

export function normalizeIsoTimestamp(value: string | null | undefined): string {
	if (!value) return '';
	const trimmed = value.trim();
	if (!trimmed) return '';
	const parsed = Date.parse(trimmed);
	return Number.isFinite(parsed) ? new Date(parsed).toISOString() : trimmed;
}

export function generateLocalId(): string {
	if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
		return crypto.randomUUID();
	}
	return `local-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function createVaultBackupBundle(
	characters: readonly LocalCharacterEnvelope[],
	sourcesPreference?: SavedSourcesPreference
): VaultBackupBundle {
	return {
		format: 'lastarc-vault-backup',
		schemaVersion: VAULT_SCHEMA_VERSION,
		exportedAt: new Date().toISOString(),
		characters: characters.map((env) => ({
			...env,
			record: JSON.parse(JSON.stringify(env.record)) as CharacterFullRecord
		})),
		...(sourcesPreference ? { sourcesPreference } : {}),
		encounters: []
	};
}

export function createSingleCharacterExport(
	envelope: LocalCharacterEnvelope
): SingleCharacterExport {
	return {
		format: 'lastarc-character',
		schemaVersion: VAULT_SCHEMA_VERSION,
		exportedAt: new Date().toISOString(),
		localId: envelope.localId,
		cloudId: envelope.cloudId,
		cloudUpdatedAt: envelope.cloudUpdatedAt,
		character: JSON.parse(JSON.stringify(envelope.record)) as CharacterFullRecord
	};
}

function sanitizeCharacterRecord(
	raw: Record<string, unknown>,
	fallbackId: string
): CharacterFullRecord {
	const name = String(raw.name ?? '').trim() || 'Imported Adventurer';
	const rawLevel = Number(raw.level ?? 1);
	const level = Number.isFinite(rawLevel) ? Math.min(25, Math.max(1, Math.trunc(rawLevel))) : 1;
	const data =
		raw.data && typeof raw.data === 'object' && !Array.isArray(raw.data)
			? (raw.data as Record<string, unknown>)
			: {};

	return {
		id: typeof raw.id === 'string' && raw.id.trim() ? raw.id.trim() : fallbackId,
		user_id: typeof raw.user_id === 'string' ? raw.user_id : 'local',
		name,
		level,
		race_id: typeof raw.race_id === 'number' ? raw.race_id : null,
		race_name: typeof raw.race_name === 'string' ? raw.race_name : null,
		class_id: typeof raw.class_id === 'number' ? raw.class_id : null,
		class_name: typeof raw.class_name === 'string' ? raw.class_name : null,
		max_hp: typeof raw.max_hp === 'number' ? raw.max_hp : null,
		max_mp: typeof raw.max_mp === 'number' ? raw.max_mp : null,
		init_bonus: typeof raw.init_bonus === 'string' ? raw.init_bonus : null,
		data,
		computed: undefined,
		campaigns: Array.isArray(raw.campaigns)
			? (raw.campaigns as CharacterFullRecord['campaigns'])
			: [],
		can_edit: true,
		created_at: typeof raw.created_at === 'string' ? raw.created_at : new Date().toISOString(),
		updated_at: typeof raw.updated_at === 'string' ? raw.updated_at : new Date().toISOString()
	};
}

function normalizeEnvelope(raw: Record<string, unknown>): LocalCharacterEnvelope {
	const nowIso = new Date().toISOString();
	const localId =
		typeof raw.localId === 'string' && raw.localId.trim() ? raw.localId.trim() : generateLocalId();
	const cloudId = typeof raw.cloudId === 'string' && raw.cloudId.trim() ? raw.cloudId.trim() : null;
	const rawRecord =
		raw.record && typeof raw.record === 'object' && !Array.isArray(raw.record)
			? (raw.record as Record<string, unknown>)
			: raw;
	const record = sanitizeCharacterRecord(rawRecord, cloudId ?? localId);
	const localUpdatedAt =
		typeof raw.localUpdatedAt === 'string' && raw.localUpdatedAt.trim()
			? raw.localUpdatedAt
			: (record.updated_at ?? nowIso);
	const cloudUpdatedAt =
		typeof raw.cloudUpdatedAt === 'string' && raw.cloudUpdatedAt.trim() ? raw.cloudUpdatedAt : null;

	return {
		localId,
		cloudId,
		schemaVersion: typeof raw.schemaVersion === 'number' ? raw.schemaVersion : VAULT_SCHEMA_VERSION,
		syncStatus: cloudId ? 'local_modified' : 'local_only',
		localUpdatedAt,
		cloudUpdatedAt,
		record: {
			...record,
			id: cloudId ?? localId,
			can_edit: true
		}
	};
}

export interface ParsedBackupPayload {
	kind: 'vault' | 'character';
	characters: LocalCharacterEnvelope[];
	sourcesPreference?: SavedSourcesPreference;
}

export function parseBackupPayload(rawText: string): ParsedBackupPayload {
	let parsed: unknown;
	try {
		parsed = JSON.parse(rawText);
	} catch {
		throw new Error('Invalid JSON file. Please select a valid .lastarc.json or character .json.');
	}

	if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
		throw new Error('Unrecognized backup format.');
	}

	const obj = parsed as Record<string, unknown>;

	if (obj.format === 'lastarc-vault-backup' && Array.isArray(obj.characters)) {
		const characters = obj.characters
			.filter((item): item is Record<string, unknown> =>
				Boolean(item && typeof item === 'object' && !Array.isArray(item))
			)
			.map((item) => normalizeEnvelope(item));
		const sourcesPreference =
			obj.sourcesPreference &&
			typeof obj.sourcesPreference === 'object' &&
			!Array.isArray(obj.sourcesPreference)
				? (obj.sourcesPreference as SavedSourcesPreference)
				: undefined;
		return { kind: 'vault', characters, sourcesPreference };
	}

	if (
		obj.format === 'lastarc-character' &&
		obj.character &&
		typeof obj.character === 'object' &&
		!Array.isArray(obj.character)
	) {
		const env = normalizeEnvelope({
			localId: obj.localId,
			cloudId: obj.cloudId,
			cloudUpdatedAt: obj.cloudUpdatedAt,
			schemaVersion: obj.schemaVersion,
			record: obj.character
		});
		return { kind: 'character', characters: [env] };
	}

	// Fallback: accept a raw CharacterFullRecord or { name, data } JSON
	if (
		typeof obj.name === 'string' ||
		(obj.data && typeof obj.data === 'object' && !Array.isArray(obj.data))
	) {
		return {
			kind: 'character',
			characters: [normalizeEnvelope({ record: obj })]
		};
	}

	throw new Error('This JSON file does not contain a Last Arc character or vault backup.');
}

export function mergeImportedCharacters(
	existing: readonly LocalCharacterEnvelope[],
	incoming: readonly LocalCharacterEnvelope[],
	mode: 'merge' | 'replace' = 'merge'
): {
	merged: LocalCharacterEnvelope[];
	addedCount: number;
	updatedCount: number;
} {
	if (mode === 'replace') {
		const byLocalId = new Map<string, LocalCharacterEnvelope>();
		for (const item of incoming) {
			const prev = byLocalId.get(item.localId);
			if (!prev) {
				byLocalId.set(item.localId, { ...item });
			} else {
				const prevTime = Date.parse(prev.localUpdatedAt) || 0;
				const incTime = Date.parse(item.localUpdatedAt) || 0;
				if (incTime >= prevTime) {
					byLocalId.set(item.localId, { ...item });
				}
			}
		}
		const merged = [...byLocalId.values()];
		return {
			merged,
			addedCount: merged.length,
			updatedCount: 0
		};
	}

	const byLocalId = new Map<string, LocalCharacterEnvelope>();
	const cloudToLocal = new Map<string, string>();
	for (const env of existing) {
		byLocalId.set(env.localId, env);
		if (env.cloudId) cloudToLocal.set(env.cloudId, env.localId);
	}

	let addedCount = 0;
	let updatedCount = 0;

	for (const inc of incoming) {
		const matchedLocalId =
			(byLocalId.has(inc.localId) ? inc.localId : undefined) ??
			(inc.cloudId ? cloudToLocal.get(inc.cloudId) : undefined);

		if (matchedLocalId) {
			const prev = byLocalId.get(matchedLocalId)!;
			const prevTime = Date.parse(prev.localUpdatedAt) || 0;
			const incTime = Date.parse(inc.localUpdatedAt) || 0;
			if (incTime >= prevTime) {
				const nextCloudId = inc.cloudId ?? prev.cloudId;
				byLocalId.set(matchedLocalId, {
					...inc,
					localId: matchedLocalId,
					cloudId: nextCloudId,
					cloudUpdatedAt: inc.cloudUpdatedAt ?? prev.cloudUpdatedAt,
					syncStatus: nextCloudId ? 'local_modified' : 'local_only',
					record: {
						...inc.record,
						id: nextCloudId ?? matchedLocalId
					}
				});
				updatedCount += 1;
			}
		} else {
			byLocalId.set(inc.localId, inc);
			if (inc.cloudId) cloudToLocal.set(inc.cloudId, inc.localId);
			addedCount += 1;
		}
	}

	return {
		merged: [...byLocalId.values()],
		addedCount,
		updatedCount
	};
}

export function slugifyFilename(name: string): string {
	return (
		name
			.trim()
			.toLowerCase()
			.replace(/[^a-z0-9]+/g, '-')
			.replace(/^-+|-+$/g, '') || 'character'
	);
}

export function triggerJsonDownload(filename: string, payload: unknown): void {
	if (typeof document === 'undefined' || typeof URL === 'undefined') return;
	const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
	const url = URL.createObjectURL(blob);
	const anchor = document.createElement('a');
	anchor.href = url;
	anchor.download = filename;
	document.body.appendChild(anchor);
	anchor.click();
	anchor.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
