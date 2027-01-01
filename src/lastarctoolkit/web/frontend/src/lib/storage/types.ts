import type { CharacterFullRecord } from '#lib/characters/types.js';
import type { SavedSourcesPreference } from '#lib/compendium/url-state.js';

export const VAULT_DB_NAME = 'lastarc-vault';
export const VAULT_DB_VERSION = 1;
export const VAULT_SCHEMA_VERSION = 1;

export type CharacterSyncStatus = 'local_only' | 'synced' | 'local_modified' | 'cloud_conflict';

export interface LocalCharacterEnvelope {
	localId: string;
	cloudId: string | null;
	schemaVersion: number;
	syncStatus: CharacterSyncStatus;
	localUpdatedAt: string;
	cloudUpdatedAt: string | null;
	record: CharacterFullRecord;
}

export interface VaultMeta {
	lastFileBackupAt: string | null;
	lastCloudSyncAt: string | null;
	autoCloudBackup: boolean;
	lastAuthenticatedUserId: string | null;
	clearCloudCopiesOnSignOut: boolean;
	deletedLocalIds: Record<string, string>;
}

export const DEFAULT_VAULT_META: VaultMeta = {
	lastFileBackupAt: null,
	lastCloudSyncAt: null,
	autoCloudBackup: true,
	lastAuthenticatedUserId: null,
	clearCloudCopiesOnSignOut: false,
	deletedLocalIds: {}
};

export interface VaultBackupBundle {
	format: 'lastarc-vault-backup';
	schemaVersion: number;
	exportedAt: string;
	characters: LocalCharacterEnvelope[];
	sourcesPreference?: SavedSourcesPreference;
	encounters?: unknown[];
}

export interface SingleCharacterExport {
	format: 'lastarc-character';
	schemaVersion: number;
	exportedAt: string;
	localId?: string;
	cloudId?: string | null;
	cloudUpdatedAt?: string | null;
	character: CharacterFullRecord;
}

export interface SyncConflict {
	localId: string;
	cloudId: string;
	local: LocalCharacterEnvelope;
	cloud: CharacterFullRecord;
}

export type VaultStorageBackend = 'indexeddb' | 'localstorage' | 'memory';

export interface VaultStorageAdapter {
	listCharacters(): Promise<LocalCharacterEnvelope[]>;
	getCharacter(localId: string): Promise<LocalCharacterEnvelope | null>;
	putCharacter(envelope: LocalCharacterEnvelope): Promise<void>;
	putCharacters(envelopes: LocalCharacterEnvelope[]): Promise<void>;
	replaceCharacters?(envelopes: LocalCharacterEnvelope[]): Promise<void>;
	deleteCharacter(localId: string): Promise<void>;
	clearCharacters(): Promise<void>;
	getMeta(): Promise<VaultMeta>;
	setMeta(patch: Partial<VaultMeta>): Promise<VaultMeta>;
	getBackend?: () => VaultStorageBackend;
}
