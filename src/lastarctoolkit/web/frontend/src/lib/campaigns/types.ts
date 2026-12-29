import { authFetch } from '#lib/auth/client.svelte.js';
import {
	invalidateCampaignCharacterOptions,
	type CharacterCampaignSummary,
	type ComputedCharacterSheet
} from '#lib/characters/types.js';
import { invalidateCampaignBuilderMonsters } from '#lib/encounters/calculator.js';

export interface CharacterRecord {
	id: string;
	user_id: string;
	name: string;
	level: number;
	race_id: number | null;
	race_name: string | null;
	class_id: number | null;
	class_name: string | null;
	max_hp: number | null;
	max_mp: number | null;
	init_bonus: string | null;
	data: Record<string, unknown>;
	computed?: ComputedCharacterSheet;
	campaigns?: CharacterCampaignSummary[];
	can_edit?: boolean;
	created_at: string | null;
	updated_at: string | null;
}

export interface CampaignSourceItem {
	campaign_id: string;
	book_id: string;
	book_name: string | null;
	enabled: boolean;
}

export interface CampaignCharacterItem {
	campaign_id: string;
	character_id: string;
	user_id: string;
	active: boolean;
	character: CharacterRecord | null;
	created_at: string | null;
	updated_at: string | null;
}

export interface CampaignEncounterItem {
	campaign_id: string;
	encounter_id: string;
	name: string | null;
	summary: string | null;
	player_count: number | null;
	status: string;
	total_monsters: number;
	created_at: string | null;
	updated_at: string | null;
}

export interface CampaignRecord {
	campaign_id: string;
	creator_id: string;
	creator_name: string | null;
	name: string;
	description: string;
	public: boolean;
	sources: CampaignSourceItem[];
	characters: CampaignCharacterItem[];
	encounters: CampaignEncounterItem[];
	created_at: string | null;
	updated_at: string | null;
}

export async function fetchCampaigns(
	includePublic = true,
	signal?: AbortSignal
): Promise<CampaignRecord[]> {
	const res = await authFetch(`/v1/api/campaigns?include_public=${includePublic}`, { signal });
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to load campaigns.');
	}
	const data = payload as { count?: number; results?: CampaignRecord[] };
	return data.results ?? [];
}

export async function fetchCampaignById(campaignId: string): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}`);
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Campaign not found.');
	}
	return payload as CampaignRecord;
}

export async function createCampaignApi(data: {
	name: string;
	description?: string;
	public?: boolean;
	sources?: ({ book_id: string; enabled: boolean } | string)[];
}): Promise<CampaignRecord> {
	const res = await authFetch('/v1/api/campaigns', {
		method: 'POST',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to create campaign.');
	}
	return payload as CampaignRecord;
}

export async function updateCampaignApi(
	campaignId: string,
	data: {
		name?: string;
		description?: string;
		public?: boolean;
		sources?: ({ book_id: string; enabled: boolean } | string)[];
	}
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}`, {
		method: 'PATCH',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to update campaign.');
	}
	return payload as CampaignRecord;
}

export async function deleteCampaignApi(campaignId: string): Promise<void> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}`, {
		method: 'DELETE'
	});
	if (!res.ok) {
		const payload = await res.json().catch(() => ({}));
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to delete campaign.');
	}
}

export async function updateCampaignSourcesApi(
	campaignId: string,
	sources: { book_id: string; enabled: boolean }[]
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}/sources`, {
		method: 'PUT',
		body: JSON.stringify({ sources })
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to update campaign sources.'
		);
	}
	const updated = payload as CampaignRecord;
	invalidateCampaignCharacterOptions(campaignId);
	invalidateCampaignBuilderMonsters(campaignId);
	return updated;
}

export async function upsertCampaignCharacterApi(
	campaignId: string,
	characterId: string,
	active = true
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}/characters`, {
		method: 'POST',
		body: JSON.stringify({ character_id: characterId, active })
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to update campaign character.'
		);
	}
	return payload as CampaignRecord;
}

export async function removeCampaignCharacterApi(
	campaignId: string,
	characterId: string
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}/characters/${characterId}`, {
		method: 'DELETE'
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to remove character from campaign.'
		);
	}
	return payload as CampaignRecord;
}

export async function attachOrCreateCampaignEncounterApi(
	campaignId: string,
	data: {
		encounter_id?: string;
		name?: string;
		summary?: string;
		player_count?: number;
		player_levels?: number[];
		monsters?: { monster_id: number; count: number }[];
	}
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}/encounters`, {
		method: 'POST',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to attach encounter to campaign.'
		);
	}
	return payload as CampaignRecord;
}

export async function detachCampaignEncounterApi(
	campaignId: string,
	encounterId: string
): Promise<CampaignRecord> {
	const res = await authFetch(`/v1/api/campaigns/${campaignId}/encounters/${encounterId}`, {
		method: 'DELETE'
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(
			payload?.detail ? String(payload.detail) : 'Failed to detach encounter from campaign.'
		);
	}
	return payload as CampaignRecord;
}

export async function fetchUserCharacters(signal?: AbortSignal): Promise<CharacterRecord[]> {
	const res = await authFetch('/v1/api/characters', { signal });
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to load characters.');
	}
	const data = payload as { count?: number; results?: CharacterRecord[] };
	return data.results ?? [];
}

export async function createCharacterApi(data: {
	name: string;
	level: number;
	max_hp?: number | null;
	max_mp?: number | null;
	init_bonus?: string | null;
}): Promise<CharacterRecord> {
	const res = await authFetch('/v1/api/characters', {
		method: 'POST',
		body: JSON.stringify(data)
	});
	const payload = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to create character.');
	}
	return payload as CharacterRecord;
}

export async function deleteCharacterApi(characterId: string): Promise<void> {
	const res = await authFetch(`/v1/api/characters/${characterId}`, {
		method: 'DELETE'
	});
	if (!res.ok) {
		const payload = await res.json().catch(() => ({}));
		throw new Error(payload?.detail ? String(payload.detail) : 'Failed to delete character.');
	}
}
