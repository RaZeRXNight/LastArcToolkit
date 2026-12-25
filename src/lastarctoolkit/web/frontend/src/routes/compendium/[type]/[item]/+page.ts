import {
	fetchCompendiumItemDetail,
	isElementType,
	type CompendiumItemDetailResponse,
	type ElementType
} from '#lib/compendium/types.js';
import type { PageLoad } from './$types';

export interface CompendiumItemLoadData {
	rawType: string;
	rawIdentifier: string;
	resolvedType: ElementType | null;
	detail: CompendiumItemDetailResponse | null;
	notFound: boolean;
	errorMessage: string | null;
}

export const load: PageLoad = async ({ params, url, fetch }): Promise<CompendiumItemLoadData> => {
	const rawType = params.type ?? '';
	const rawIdentifier = params.item?.trim() ?? '';
	const resolvedType: ElementType | null = isElementType(rawType) ? rawType : null;

	if (!resolvedType || !rawIdentifier) {
		return {
			rawType,
			rawIdentifier,
			resolvedType,
			detail: null,
			notFound: true,
			errorMessage: null
		};
	}

	try {
		const detail = await fetchCompendiumItemDetail(resolvedType, rawIdentifier, {
			source_id: url.searchParams.get('source_id'),
			fetch
		});
		return {
			rawType,
			rawIdentifier,
			resolvedType,
			detail,
			notFound: false,
			errorMessage: null
		};
	} catch (err) {
		const status = (err as { status?: number })?.status;
		if (status === 404) {
			return {
				rawType,
				rawIdentifier,
				resolvedType,
				detail: null,
				notFound: true,
				errorMessage: null
			};
		}
		return {
			rawType,
			rawIdentifier,
			resolvedType,
			detail: null,
			notFound: false,
			errorMessage: err instanceof Error ? err.message : 'Unable to load compendium entry.'
		};
	}
};
