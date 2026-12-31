import { MAX_BUILDER_LEVEL, matchesClassEntry } from '#lib/characters/calculator.js';
import type {
	CharacterBuildData,
	CharacterClassEntry,
	ClassOption
} from '#lib/characters/types.js';

export interface ClassAllocationState {
	classes: CharacterClassEntry[];
	class_id: number | null;
	class_name: string | null;
	level: number;
}

/**
 * Returns a cloned, normalized list of active class entries from build data,
 * falling back to legacy single-class fields when `build.classes` is empty.
 */
export function normalizeBuildClasses(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>
): CharacterClassEntry[] {
	if (build.classes.length > 0) {
		return build.classes.map((entry) => ({
			...entry,
			level: Math.max(1, Math.trunc(entry.level || 1))
		}));
	}
	if (build.class_id != null || build.class_name) {
		return [
			{
				class_id: build.class_id,
				class_name: build.class_name,
				level: Math.max(1, Math.trunc(build.level || 1)),
				starting_technick_choice: null
			}
		];
	}
	return [];
}

function finalizeAllocation(nextClasses: CharacterClassEntry[]): ClassAllocationState {
	if (nextClasses.length === 0) {
		return {
			classes: [],
			class_id: null,
			class_name: null,
			level: 1
		};
	}

	const primary = { ...nextClasses[0], starting_technick_choice: null };
	const normalized = [primary, ...nextClasses.slice(1).map((c) => ({ ...c }))];
	const totalLevel = normalized.reduce((sum, entry) => sum + entry.level, 0);

	return {
		classes: normalized,
		class_id: primary.class_id,
		class_name: primary.class_name,
		level: Math.min(MAX_BUILDER_LEVEL, Math.max(1, totalLevel))
	};
}

export function applySelectStartingClass(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	cls: Pick<ClassOption, 'id' | 'name'>
): ClassAllocationState {
	const current = normalizeBuildClasses(build);
	const existingIdx = current.findIndex((entry) => matchesClassEntry(entry, cls));

	let nextClasses: CharacterClassEntry[];
	if (existingIdx === 0) {
		nextClasses = current;
	} else if (existingIdx > 0) {
		const promoted: CharacterClassEntry = {
			...current[existingIdx],
			starting_technick_choice: null
		};
		nextClasses = [promoted, ...current.filter((_, idx) => idx !== existingIdx)];
	} else if (current.length > 0) {
		nextClasses = [
			{
				class_id: cls.id,
				class_name: cls.name,
				level: current[0].level,
				starting_technick_choice: null
			},
			...current.slice(1)
		];
	} else {
		nextClasses = [
			{
				class_id: cls.id,
				class_name: cls.name,
				level: Math.min(MAX_BUILDER_LEVEL, Math.max(1, Math.trunc(build.level || 1))),
				starting_technick_choice: null
			}
		];
	}

	return finalizeAllocation(nextClasses);
}

export function applyAddMulticlass(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	cls: Pick<ClassOption, 'id' | 'name'>
): ClassAllocationState | null {
	const current = normalizeBuildClasses(build);
	if (current.some((entry) => matchesClassEntry(entry, cls))) {
		return null;
	}
	if (current.length === 0) {
		return applySelectStartingClass(build, cls);
	}

	const currentTotal = current.reduce((sum, entry) => sum + entry.level, 0);
	if (currentTotal >= MAX_BUILDER_LEVEL) {
		const donor = current.find((entry) => entry.level > 1);
		if (!donor) return null;
		donor.level -= 1;
	}

	const nextClasses: CharacterClassEntry[] = [
		...current,
		{
			class_id: cls.id,
			class_name: cls.name,
			level: 1,
			starting_technick_choice: null
		}
	];

	return finalizeAllocation(nextClasses);
}

export function applyAdjustClassLevel(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	index: number,
	delta: number,
	maxClassLevel: number = MAX_BUILDER_LEVEL
): ClassAllocationState | null {
	const current = normalizeBuildClasses(build);
	if (index < 0 || index >= current.length) return null;

	const currentTotal = current.reduce((sum, entry) => sum + entry.level, 0);
	const target = current[index];
	const cappedMax = Math.max(1, Math.min(MAX_BUILDER_LEVEL, maxClassLevel));
	if (delta > 0 && (currentTotal >= MAX_BUILDER_LEVEL || target.level >= cappedMax)) return null;
	if (delta < 0 && target.level <= 1) return null;

	const nextLevel = Math.min(cappedMax, Math.max(1, target.level + delta));
	if (nextLevel === target.level) return null;

	const nextClasses = current.map((entry, idx) =>
		idx === index ? { ...entry, level: nextLevel } : entry
	);

	return finalizeAllocation(nextClasses);
}

export function applyRemoveClass(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	index: number
): ClassAllocationState | null {
	const current = normalizeBuildClasses(build);
	if (index < 0 || index >= current.length) return null;

	const nextClasses = current.filter((_, idx) => idx !== index);
	return finalizeAllocation(nextClasses);
}

export function applySetMulticlassStartingTechnick(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	index: number,
	technickName: string
): CharacterClassEntry[] | null {
	const current = normalizeBuildClasses(build);
	if (index <= 0 || index >= current.length) return null;

	return current.map((entry, idx) =>
		idx === index ? { ...entry, starting_technick_choice: technickName } : entry
	);
}

export function applyTotalLevel(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level'>,
	rawLevel: number
): ClassAllocationState | null {
	if (Number.isNaN(rawLevel)) return null;
	const nextTotal = Math.min(MAX_BUILDER_LEVEL, Math.max(1, Math.trunc(rawLevel)));
	const current = normalizeBuildClasses(build);

	if (current.length === 0) {
		return {
			classes: [],
			class_id: null,
			class_name: null,
			level: nextTotal
		};
	}

	if (current.length === 1) {
		return finalizeAllocation([{ ...current[0], level: nextTotal }]);
	}

	const currentTotal = current.reduce((sum, entry) => sum + entry.level, 0);
	const diff = nextTotal - currentTotal;
	const updated = current.map((entry) => ({ ...entry }));

	if (diff > 0) {
		updated[updated.length - 1].level += diff;
	} else if (diff < 0) {
		let toRemove = -diff;
		for (let i = updated.length - 1; i >= 0 && toRemove > 0; i -= 1) {
			const reducible = Math.max(0, updated[i].level - 1);
			const take = Math.min(reducible, toRemove);
			updated[i].level -= take;
			toRemove -= take;
		}
	}

	return finalizeAllocation(updated);
}

export interface ClassTalentMutationResult {
	classes: CharacterClassEntry[];
	talents: string[];
	clearedTalents: string[];
}

function findTargetClassIndex(
	classes: readonly CharacterClassEntry[],
	classKey: { classId?: number | null; className?: string | null }
): number {
	if (classKey.classId != null) {
		const byId = classes.findIndex((c) => c.class_id === classKey.classId);
		if (byId >= 0) return byId;
	}
	const targetName = classKey.className?.trim().toLowerCase();
	if (targetName) {
		const byName = classes.findIndex(
			(c) => (c.class_name ?? '').trim().toLowerCase() === targetName
		);
		if (byName >= 0) return byName;
	}
	return classes.length === 1 ? 0 : -1;
}

function attributeTalentsAcrossClasses(
	classes: readonly CharacterClassEntry[],
	classesCatalog: readonly ClassOption[],
	selectedTalents: readonly string[]
): string[][] {
	const classTreeMaps = classes.map((entry) => {
		const opt = classesCatalog.find((o) => matchesClassEntry(entry, o)) ?? null;
		return (opt?.talent_trees ?? [])
			.map((tr) => ({
				name: tr.name.trim(),
				talents: new Set(tr.talents.map((t) => t.name.trim().toLowerCase()).filter(Boolean))
			}))
			.filter((tr) => tr.name.length > 0);
	});
	const explicitTrees = classes.map((entry, idx) => {
		if (!entry.talent_tree) return null;
		const expLow = entry.talent_tree.trim().toLowerCase();
		return classTreeMaps[idx].find((tr) => tr.name.toLowerCase() === expLow)?.name ?? null;
	});

	const assigned: string[][] = classes.map(() => []);
	const claimed = new Set<number>();
	const primaryClaimedTree = [...explicitTrees];

	for (let idx = 0; idx < classes.length; idx += 1) {
		const slots = Math.floor((classes[idx].level + 1) / 2);
		const treePairs = classTreeMaps[idx];
		const expTree = explicitTrees[idx];
		let targetTreeLows: Set<string> | null = null;
		if (expTree) {
			targetTreeLows = treePairs.find((tr) => tr.name === expTree)?.talents ?? null;
		} else {
			for (const tr of treePairs) {
				if (
					selectedTalents.some((t, i) => !claimed.has(i) && tr.talents.has(t.trim().toLowerCase()))
				) {
					primaryClaimedTree[idx] = tr.name;
					targetTreeLows = tr.talents;
					break;
				}
			}
		}
		if (targetTreeLows) {
			for (let i = 0; i < selectedTalents.length; i += 1) {
				if (assigned[idx].length >= slots) break;
				if (!claimed.has(i) && targetTreeLows.has(selectedTalents[i].trim().toLowerCase())) {
					assigned[idx].push(selectedTalents[i]);
					claimed.add(i);
				}
			}
		}
	}

	for (let i = 0; i < selectedTalents.length; i += 1) {
		if (claimed.has(i)) continue;
		const talLow = selectedTalents[i].trim().toLowerCase();
		let ownerIdx = classes.findIndex(
			(_, idx) =>
				primaryClaimedTree[idx] != null &&
				classTreeMaps[idx].some(
					(tr) => tr.name === primaryClaimedTree[idx] && tr.talents.has(talLow)
				)
		);
		if (ownerIdx < 0) {
			ownerIdx = classes.findIndex((_, idx) =>
				classTreeMaps[idx].some((tr) => tr.talents.has(talLow))
			);
		}
		if (ownerIdx >= 0) {
			assigned[ownerIdx].push(selectedTalents[i]);
			claimed.add(i);
		}
	}

	return assigned;
}

function resolveActiveTreeForClass(
	entry: CharacterClassEntry,
	classOption: ClassOption | null,
	ownedTalents: readonly string[]
): string | null {
	const trees = classOption?.talent_trees ?? [];
	if (entry.talent_tree) {
		const expLow = entry.talent_tree.trim().toLowerCase();
		const matched = trees.find((tr) => tr.name.trim().toLowerCase() === expLow);
		if (matched) return matched.name.trim();
	}
	const ownedLows = new Set(ownedTalents.map((t) => t.trim().toLowerCase()));
	for (const tree of trees) {
		if (tree.talents.some((t) => ownedLows.has(t.name.trim().toLowerCase()))) {
			return tree.name.trim();
		}
	}
	return null;
}

/**
 * Choose or clear the single allowed talent tree for a class.
 * Switching to a different tree (or clearing) removes any previously selected
 * talents that belonged exclusively to other talent trees of that same class.
 */
export function applySelectClassTalentTree(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level' | 'talents'>,
	classesCatalog: readonly ClassOption[],
	classKey: { classId?: number | null; className?: string | null },
	treeName: string | null
): ClassTalentMutationResult | null {
	const current = normalizeBuildClasses(build);
	const targetIdx = findTargetClassIndex(current, classKey);
	if (targetIdx < 0) return null;

	const targetEntry = current[targetIdx];
	const targetOption = classesCatalog.find((o) => matchesClassEntry(targetEntry, o)) ?? null;
	const trees = targetOption?.talent_trees ?? [];
	const normalizedTreeName = treeName?.trim() || null;
	const matchedTree = normalizedTreeName
		? (trees.find((tr) => tr.name.trim().toLowerCase() === normalizedTreeName.toLowerCase()) ??
			null)
		: null;
	const canonicalTreeName = matchedTree?.name.trim() ?? normalizedTreeName;

	// Talents owned by other classes the character holds must not be cleared.
	const otherClassTalentLows = new Set<string>();
	for (let i = 0; i < current.length; i += 1) {
		if (i === targetIdx) continue;
		const otherOpt = classesCatalog.find((o) => matchesClassEntry(current[i], o));
		for (const tr of otherOpt?.talent_trees ?? []) {
			for (const tal of tr.talents) {
				otherClassTalentLows.add(tal.name.trim().toLowerCase());
			}
		}
	}

	const keepInTargetTreeLows = new Set<string>(
		(matchedTree?.talents ?? []).map((t) => t.name.trim().toLowerCase())
	);
	const allTargetClassTalentLows = new Set<string>(
		trees.flatMap((tr) => tr.talents.map((t) => t.name.trim().toLowerCase()))
	);

	const clearedTalents: string[] = [];
	const nextTalents: string[] = [];
	for (const tal of build.talents ?? []) {
		const low = tal.trim().toLowerCase();
		const belongsToTargetClass = allTargetClassTalentLows.has(low);
		const allowedByChosenTree = canonicalTreeName != null && keepInTargetTreeLows.has(low);
		if (belongsToTargetClass && !allowedByChosenTree && !otherClassTalentLows.has(low)) {
			clearedTalents.push(tal);
		} else {
			nextTalents.push(tal);
		}
	}

	const nextClasses = current.map((entry, idx) =>
		idx === targetIdx ? { ...entry, talent_tree: canonicalTreeName } : entry
	);

	return {
		classes: nextClasses,
		talents: nextTalents,
		clearedTalents
	};
}

/**
 * Toggle a talent within a specific class + talent tree while enforcing the
 * Last Arc rule of at most 1 talent tree per class.
 * Returns `null` when attempting to select a talent from a different tree than
 * the class's currently locked tree.
 */
export function applyToggleClassTalent(
	build: Pick<CharacterBuildData, 'classes' | 'class_id' | 'class_name' | 'level' | 'talents'>,
	classesCatalog: readonly ClassOption[],
	classKey: { classId?: number | null; className?: string | null },
	treeName: string,
	talentName: string
): ClassTalentMutationResult | null {
	const current = normalizeBuildClasses(build);
	const targetIdx = findTargetClassIndex(current, classKey);
	if (targetIdx < 0) return null;

	const cleanTalent = talentName.trim();
	const cleanTree = treeName.trim();
	if (!cleanTalent || !cleanTree) return null;

	const targetEntry = current[targetIdx];
	const targetOption = classesCatalog.find((o) => matchesClassEntry(targetEntry, o)) ?? null;
	const existingTalents = [...(build.talents ?? [])];
	const existingIdx = existingTalents.findIndex(
		(t) => t.trim().toLowerCase() === cleanTalent.toLowerCase()
	);

	if (existingIdx >= 0) {
		const nextTalents = existingTalents.filter((_, idx) => idx !== existingIdx);
		// If no talents owned by this class remain, unlock the class tree so the user can freely pick another
		const nextOwnedByClass = attributeTalentsAcrossClasses(current, classesCatalog, nextTalents);
		const remainingInClass = (nextOwnedByClass[targetIdx] ?? []).length > 0;
		const nextClasses = current.map((entry, idx) =>
			idx === targetIdx
				? { ...entry, talent_tree: remainingInClass ? (entry.talent_tree ?? cleanTree) : null }
				: entry
		);
		return {
			classes: nextClasses,
			talents: nextTalents,
			clearedTalents: []
		};
	}

	const ownedByClass = attributeTalentsAcrossClasses(current, classesCatalog, existingTalents);
	const activeTree = resolveActiveTreeForClass(
		targetEntry,
		targetOption,
		ownedByClass[targetIdx] ?? []
	);
	if (activeTree && activeTree.toLowerCase() !== cleanTree.toLowerCase()) {
		return null;
	}

	const nextClasses = current.map((entry, idx) =>
		idx === targetIdx ? { ...entry, talent_tree: activeTree ?? cleanTree } : entry
	);

	return {
		classes: nextClasses,
		talents: [...existingTalents, cleanTalent],
		clearedTalents: []
	};
}
