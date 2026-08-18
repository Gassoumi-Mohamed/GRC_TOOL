import { getModelInfo } from '$lib/utils/crud';
import { loadDetail } from '$lib/utils/load';
import { type Actions } from '@sveltejs/kit';

import type { PageServerLoad } from './$types';
import { nestedDeleteFormAction } from '$lib/utils/actions';

export const load: PageServerLoad = async (event) => {
	const evidenceModel = getModelInfo('evidences');
	const model = event.locals.user.is_third_party
		? {
				...evidenceModel,
				reverseForeignKeyFields: evidenceModel.reverseForeignKeyFields?.filter(
					(relation) => relation.urlModel === 'evidence-revisions'
				)
			}
		: evidenceModel;

	return await loadDetail({ event, model, id: event.params.id });
};

export const actions: Actions = {
	delete: async (event) => {
		return nestedDeleteFormAction({ event });
	}
};
