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
	delta: number
): ClassAllocationState | null {
	const current = normalizeBuildClasses(build);
	if (index < 0 || index >= current.length) return null;

	const currentTotal = current.reduce((sum, entry) => sum + entry.level, 0);
	const target = current[index];
	if (delta > 0 && currentTotal >= MAX_BUILDER_LEVEL) return null;
	if (delta < 0 && target.level <= 1) return null;

	const nextLevel = Math.min(MAX_BUILDER_LEVEL, Math.max(1, target.level + delta));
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
