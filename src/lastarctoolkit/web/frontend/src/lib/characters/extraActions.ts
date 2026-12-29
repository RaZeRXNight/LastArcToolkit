import { ATTRIBUTES, ATTRIBUTE_ABBR, ATTRIBUTE_NAMES, formatSignedModifier } from './calculator.js';
import type { AttributeKey, ComputedSkillEntry, ShieldBlockSummary, SkillOption } from './types.js';

export type ExtraActionsAttributeFilter = 'all' | 'general' | AttributeKey;

export type GeneralActionCost =
	| 'Primary Action'
	| 'Secondary Action'
	| 'Minor Action'
	| '2 Minor Actions'
	| '3 Minor Actions'
	| 'Primary + Secondary'
	| 'Free Action'
	| 'Reaction';

export interface GeneralCombatAction {
	id: string;
	name: string;
	actionCost: GeneralActionCost;
	category: 'combat' | 'movement' | 'recovery' | 'utility';
	description: string;
}

export interface AttributeSkillActionSection {
	attribute: AttributeKey;
	label: string;
	abbr: string;
	groups: SkillActionGroup[];
	actionCount: number;
}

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

/**
 * Group extracted skill action groups into canonical Attribute sections (`STR`, `VIT`, `AGI`,
 * `INT`, `MND`, `CHR`) so Extra Actions can be browsed and filtered by governing attribute.
 */
export function groupSkillActionGroupsByAttribute(
	groups: readonly SkillActionGroup[]
): AttributeSkillActionSection[] {
	const byAttr: Record<AttributeKey, SkillActionGroup[]> = {
		str: [],
		vit: [],
		agi: [],
		int: [],
		mnd: [],
		chr: []
	};

	for (const group of groups) {
		const key = group.skill.attribute.trim().toLowerCase() as AttributeKey;
		if (key in byAttr) {
			byAttr[key].push(group);
		}
	}

	const sections: AttributeSkillActionSection[] = [];
	for (const attr of ATTRIBUTES) {
		const attrGroups = byAttr[attr];
		if (attrGroups.length === 0) continue;
		sections.push({
			attribute: attr,
			label: ATTRIBUTE_NAMES[attr],
			abbr: ATTRIBUTE_ABBR[attr],
			groups: attrGroups,
			actionCount: countAvailableSkillActions(attrGroups)
		});
	}

	return sections;
}

/**
 * Build the Last Arc Tactics General Actions quick-reference cheat sheet, interpolating
 * live character stats (Movement Speed and Second Wind healing/uses) where relevant.
 */
export function buildGeneralCombatActions(params: {
	speed: number;
	secondWindHeal: number;
	secondWindRemaining: number;
	secondWindMax: number;
	equippedShieldName?: string | null;
	equippedShieldBlock?: ShieldBlockSummary | null;
}): GeneralCombatAction[] {
	const speedSquares = Math.max(0, Math.trunc(params.speed));
	const healAmount = Math.max(0, Math.trunc(params.secondWindHeal));
	const swRemaining = Math.max(0, Math.trunc(params.secondWindRemaining));
	const swMax = Math.max(0, Math.trunc(params.secondWindMax));
	const shdBlock = params.equippedShieldBlock ?? null;
	const shieldBlockDescription = shdBlock
		? `Block an incoming attack, ability, spell, or area effect targeting your Ref Defence using ${params.equippedShieldName ?? 'your shield'} (${shdBlock.skill_name} ${formatSignedModifier(shdBlock.block_mod)}). Beat the opposing check to negate it. Multiple blocks before your next turn take a cumulative ${shdBlock.cumulative_block_penalty} penalty${shdBlock.proficient ? '' : ' (not proficient: -5 to shield checks and -10 per prior block)'}.`
		: 'Block an incoming attack, ability, spell, or area effect targeting your Ref Defence with an opposed weapon skill check using an equipped shield. Multiple blocks before your next turn incur a cumulative -5 penalty (-5 to shield checks and -10 cumulative if not proficient).';

	return [
		{
			id: 'general::second-wind',
			name: 'Second Wind',
			actionCost: 'Minor Action',
			category: 'recovery',
			description: `Catch your breath to heal ${healAmount} HP (${swRemaining}/${swMax} uses remaining today). Normally limited to once per encounter unless modified by technicks or talents.`
		},
		{
			id: 'general::disengage',
			name: 'Disengage / Withdraw',
			actionCost: 'Secondary Action',
			category: 'movement',
			description:
				'Carefully step away from adjacent enemies to avoid provoking counterattacks while leaving threatened squares.'
		},
		{
			id: 'general::recovery-action',
			name: 'Recovery Action',
			actionCost: '3 Minor Actions',
			category: 'recovery',
			description:
				'Spend 3 minor actions (2 with Shake it Off) across your turns to move +1 step up the Break Gauge toward 0 and shake off combat penalties.'
		},
		{
			id: 'general::move',
			name: 'Move',
			actionCost: 'Secondary Action',
			category: 'movement',
			description: `Move up to your current speed (${speedSquares} ${speedSquares === 1 ? 'square' : 'squares'}). Leaving a square threatened by a hostile creature provokes a counterattack unless you disengage.`
		},
		{
			id: 'general::charge',
			name: 'Charge',
			actionCost: 'Primary + Secondary',
			category: 'combat',
			description:
				'Move at least 2 squares in a straight line toward a foe (any path with Improved Charge) and make a melee attack at the end of your movement.'
		},
		{
			id: 'general::fight-defensively',
			name: 'Fight Defensively / Guard',
			actionCost: 'Primary Action',
			category: 'combat',
			description:
				'Adopt a guarded stance to boost your Reflex Defence until the start of your next turn, sacrificing attack accuracy or foregoing attacks to prioritize defence.'
		},
		{
			id: 'general::aim',
			name: 'Aim',
			actionCost: '2 Minor Actions',
			category: 'combat',
			description:
				'Steady a ranged weapon on a target to ignore cover penalties and activate aim technicks (such as Deadly Aim or Focused Shot) on your next ranged attack.'
		},
		{
			id: 'general::aid-another',
			name: 'Aid Another',
			actionCost: 'Primary Action',
			category: 'utility',
			description:
				'Assist an ally against a shared foe or task to grant them a bonus on their next attack roll, defence, or skill check.'
		},
		{
			id: 'general::stand-up',
			name: 'Stand Up from Prone',
			actionCost: 'Secondary Action',
			category: 'movement',
			description:
				'Rise from prone to your feet. Can be reduced to a Minor Action with a successful DC 15 Acrobatics (Kip Up) check.'
		},
		{
			id: 'general::draw-sheathe-item',
			name: 'Draw / Sheathe or Use Item',
			actionCost: 'Secondary Action',
			category: 'utility',
			description:
				'Ready or stow a weapon (Minor Action with Quick Draw) or retrieve and use a consumable item from your equipage.'
		},
		{
			id: 'general::shield-block',
			name: 'Shield Block',
			actionCost: 'Reaction',
			category: 'combat',
			description: shieldBlockDescription
		},
		{
			id: 'general::counterattack',
			name: 'Counterattack',
			actionCost: 'Reaction',
			category: 'combat',
			description:
				'Make an immediate melee attack when an adjacent foe provokes a counterattack (such as moving out of a threatened square without disengaging). Limited to once per turn unless you have Rapid Counter.'
		},
		{
			id: 'general::drop-prone',
			name: 'Drop Prone / Speak',
			actionCost: 'Free Action',
			category: 'utility',
			description:
				'Drop prone to take cover against distant ranged fire, or speak brief tactical callouts during combat.'
		}
	];
}
