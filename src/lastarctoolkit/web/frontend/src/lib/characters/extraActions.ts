import type { ComputedSkillEntry, SkillOption } from './types.js';

export interface AvailableSkillAction {
	id: string;
	name: string;
	description: string;
	skillName: string;
	attribute: string;
	modifier: number;
	trained: boolean;
	focused: boolean;
	actionTrainedOnly: boolean;
	skillTrainedOnly: boolean;
	time: string;
	retry: string;
}

export interface SkillActionGroup {
	skill: ComputedSkillEntry;
	time: string;
	retry: string;
	actions: AvailableSkillAction[];
}

function findMatchingSkillOption(
	skillName: string,
	catalogByName: Map<string, SkillOption>
): SkillOption | undefined {
	const exact = catalogByName.get(skillName.trim().toLowerCase());
	if (exact) return exact;
	const base = skillName.split('(')[0]?.trim().toLowerCase();
	if (base) {
		return catalogByName.get(base);
	}
	return undefined;
}

/**
 * Extract all skill actions currently usable by a character:
 * - Includes every action from skills the character is trained in (provided `can_use` is true).
 * - Includes actions that do not require training (`!action.trained_only`) from skills
 *   the character can use untrained (`computedSkill.can_use === true`, such as untrained-OK
 *   skills or talent-unlocked skills like Bard's Educated Lore).
 */
export function extractAvailableSkillActions(
	skillsList: readonly ComputedSkillEntry[],
	skillsCatalog: readonly SkillOption[]
): SkillActionGroup[] {
	const catalogByName = new Map<string, SkillOption>();
	for (const opt of skillsCatalog) {
		const key = opt.name.trim().toLowerCase();
		if (key && !catalogByName.has(key)) {
			catalogByName.set(key, opt);
		}
	}

	const groups: SkillActionGroup[] = [];

	for (const skill of skillsList) {
		if (!skill.can_use) continue;
		const option = findMatchingSkillOption(skill.name, catalogByName);
		const rawActions = option?.actions ?? [];
		if (rawActions.length === 0) continue;

		const available: AvailableSkillAction[] = [];
		const seenActionNames = new Set<string>();

		for (const action of rawActions) {
			const cleanName = action.name?.trim();
			if (!cleanName) continue;
			const actionKey = cleanName.toLowerCase();
			if (seenActionNames.has(actionKey)) continue;

			const requiresTraining = Boolean(action.trained_only);
			if (requiresTraining && !skill.trained) continue;

			seenActionNames.add(actionKey);
			available.push({
				id: `${skill.name.toLowerCase()}::${actionKey}`,
				name: cleanName,
				description: action.description?.trim() ?? '',
				skillName: skill.name,
				attribute: skill.attribute,
				modifier: skill.modifier,
				trained: skill.trained,
				focused: skill.focused,
				actionTrainedOnly: requiresTraining,
				skillTrainedOnly: skill.trained_only,
				time: option?.time?.trim() ?? '',
				retry: option?.retry?.trim() ?? ''
			});
		}

		if (available.length > 0) {
			groups.push({
				skill,
				time: option?.time?.trim() ?? '',
				retry: option?.retry?.trim() ?? '',
				actions: available
			});
		}
	}

	// Put trained/focused skills first, then untrained-accessible skills, alphabetically within each tier.
	groups.sort((a, b) => {
		if (a.skill.trained !== b.skill.trained) {
			return Number(b.skill.trained) - Number(a.skill.trained);
		}
		return a.skill.name.localeCompare(b.skill.name);
	});

	return groups;
}

export function countAvailableSkillActions(groups: readonly SkillActionGroup[]): number {
	return groups.reduce((sum, group) => sum + group.actions.length, 0);
}

export const SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT = 200;

export interface TruncatedDescriptionResult {
	text: string;
	isTruncated: boolean;
}

/**
 * Truncate long skill action descriptions (over ~200 characters) cleanly on a word boundary
 * with an ellipsis so long rules text can expand behind a "Read more" toggle.
 */
export function truncateSkillActionDescription(
	description: string,
	maxLength = SKILL_ACTION_DESCRIPTION_PREVIEW_LIMIT
): TruncatedDescriptionResult {
	const trimmed = description.trim();
	if (trimmed.length <= maxLength) {
		return { text: trimmed, isTruncated: false };
	}

	const slice = trimmed.slice(0, maxLength);
	const lastSpace = slice.lastIndexOf(' ');
	const cutIndex = lastSpace >= Math.floor(maxLength * 0.75) ? lastSpace : maxLength;
	const truncated = slice
		.slice(0, cutIndex)
		.replace(/[\s.,;:!?-]+$/, '')
		.trimEnd();

	return {
		text: `${truncated || slice.trimEnd()}...`,
		isTruncated: true
	};
}
