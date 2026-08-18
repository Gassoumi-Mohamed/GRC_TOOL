import { defaultDeleteFormAction, defaultWriteFormAction } from '$lib/utils/actions';
import { BASE_API_URL } from '$lib/utils/constants';
import {
	getModelInfo,
	urlParamModelForeignKeyFields,
	urlParamModelSelectFields
} from '$lib/utils/crud';
import { formatSelectFieldData } from '$lib/utils/load';
import { modelSchema } from '$lib/utils/schemas';
import type { ModelInfo, urlModel } from '$lib/utils/types';
import { type Actions } from '@sveltejs/kit';
import { fail, superValidate, withFiles, setError, message } from 'sveltekit-superforms';
import { zod4 as zod } from 'sveltekit-superforms/adapters';
import { z } from 'zod';
import type { PageServerLoad } from './$types';
import { setFlash } from 'sveltekit-flash-message/server';
import { m } from '$paraglide/messages';
import { safeTranslate } from '$lib/utils/i18n';

type ListPageModelInfo = ModelInfo & {
	selectOptions: Record<string, any>;
	folderImportForm?: any;
	folderImportModel?: { urlModel: 'folders-import' };
};

export const load: PageServerLoad = async ({ params, fetch }) => {
	const schema = z.object({ id: z.string().uuid() });
	const deleteForm = await superValidate(zod(schema));
	const URLModel = params.model as urlModel;
	const createSchema = modelSchema(URLModel);
	const createForm = await superValidate(zod(createSchema));
	const model = getModelInfo(URLModel) as ListPageModelInfo;
	const selectFields = urlParamModelSelectFields(URLModel);

	const selectOptions: Record<string, any> = {};

	for (const selectField of selectFields) {
		if (selectField.detail) continue;
		const url = model.endpointUrl
			? `${BASE_API_URL}/${model.endpointUrl}/${selectField.field}/`
			: `${BASE_API_URL}/${params.model}/${selectField.field}/`;

		const response = await fetch(url);
		if (response.ok) {
			const responseData = await response.json();
			selectOptions[selectField.field] = formatSelectFieldData(responseData, selectField);
		} else {
			console.error(`Failed to fetch data for ${selectField.field}: ${response.statusText}`);
		}
	}

	model.selectOptions = selectOptions;

	if (model.urlModel === 'folders') {
		const folderImportForm = await superValidate(zod(modelSchema('folders-import')), {
			errors: false
		});
		model.folderImportForm = folderImportForm;
		model.folderImportModel = { urlModel: 'folders-import' };
	}

	return { createForm, deleteForm, model, URLModel };
};

export const actions: Actions = {
	create: async (event) => {
		const redirectToWrittenObject = Boolean(
			event.params.model === 'entity-assessments' ||
				event.params.model === 'quantitative-risk-hypotheses' ||
				event.params.model === 'quantitative-risk-studies' ||
				event.params.model === 'quantitative-risk-scenarios' ||
				event.params.model === 'risk-assessments'
		);
		return defaultWriteFormAction({
			event,
			urlModel: event.params.model!,
			action: 'create',
			redirectToWrittenObject: redirectToWrittenObject
		});
	},
	delete: async (event) => {
		return defaultDeleteFormAction({ event, urlModel: event.params.model! });
	},
	importAssets: async (event) => {
		if (event.params.model !== 'assets') {
			return fail(400, { error: 'Invalid import target' });
		}

		const formData = await event.request.formData();
		const file = formData.get('file');
		const folderId = formData.get('folder')?.toString() || event.locals.user?.root_folder_id;

		if (!(file instanceof File) || file.size === 0) {
			setFlash({ type: 'error', message: 'No Excel file selected' }, event);
			return fail(400, { error: 'No Excel file selected' });
		}

		const response = await event.fetch(`${BASE_API_URL}/data-wizard/load-file/`, {
			method: 'POST',
			headers: {
				'Content-Disposition': `attachment; filename="${file.name}"`,
				'Content-Type': 'application/octet-stream',
				'X-Model-Type': 'Asset',
				...(folderId ? { 'X-Folder-Id': folderId } : {})
			},
			body: file
		});
		const res = await response.json().catch(() => ({}));

		if (!response.ok) {
			setFlash(
				{ type: 'error', message: safeTranslate(res.error || res.detail || 'Import failed') },
				event
			);
			return fail(response.status, { error: res.error || res.detail || 'Import failed' });
		}

		const results = res.results ?? {};
		const created = results.created ?? results.successful ?? 0;
		const updated = results.updated ?? 0;
		const failed = results.failed ?? 0;
		setFlash(
			{
				type: failed > 0 ? 'warning' : 'success',
				message: `Assets import finished: ${created} created, ${updated} updated, ${failed} failed`
			},
			event
		);

		return { imported: true, results };
	},
	importFolder: async (event) => {
		const formData = await event.request.formData();
		if (!formData) return fail(400, { error: 'No form data' });

		const form = await superValidate(formData, zod(modelSchema('folders-import')));
		if (!form.valid) {
			return fail(400, withFiles({ form }));
		}

		const { file } = Object.fromEntries(formData) as { file: File };

		const endpoint = `${BASE_API_URL}/folders/import/${form.data.load_missing_libraries ? '?load_missing_libraries=true' : ''}`;

		const response = await event.fetch(endpoint, {
			method: 'POST',
			headers: {
				'Content-Disposition': `attachment; filename="${file.name}"`,
				'Content-Type': file.type,
				'X-CISOAssistantDomainName': String(form.data.name ?? '')
			},
			body: file
		});
		const res = await response.json();

		if (!response.ok && res.missing_libraries) {
			setError(form, 'file', m.missingLibrariesInImport());
			for (let i = 0; i < res.missing_libraries.length; i += 2) {
				const urn = res.missing_libraries[i];
				const version = res.missing_libraries[i + 1];
				setError(form, 'non_field_errors', `${urn} v${version}`);
			}
			return message(form, { status: response.status });
		}

		if (!response.ok) {
			if (res.error) {
				setFlash({ type: 'error', message: safeTranslate(res.error) }, event);
				return withFiles({ form });
			}
			Object.entries(res).forEach(([key, value]) => {
				const errorMessage = Array.isArray(value) ? value.join(', ') : String(value);
				setError(form, key, safeTranslate(errorMessage));
			});
			return fail(400, withFiles({ form }));
		}

		setFlash(
			{
				type: 'success',
				message: m.successfullyImportedFolder()
			},
			event
		);

		return withFiles({ form });
	}
};
