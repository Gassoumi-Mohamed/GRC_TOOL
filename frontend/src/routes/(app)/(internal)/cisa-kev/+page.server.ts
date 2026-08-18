import { BASE_API_URL } from '$lib/utils/constants';
import { fail, type Actions } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

const DEFAULT_PAGE_SIZE = 10;
const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

async function loadJson(response: Response) {
	return await response.json().catch(() => ({}));
}

function formList(formData: FormData, field: string) {
	const values = formData.getAll(field).map((value) => value.toString()).filter(Boolean);
	return values.flatMap((value) => value.split(',').map((part) => part.trim()).filter(Boolean));
}

export const load: PageServerLoad = async ({ fetch, url }) => {
	const page = Number(url.searchParams.get('page') ?? '1');
	const safePage = Number.isFinite(page) && page > 0 ? page : 1;
	const requestedPageSize = Number(url.searchParams.get('page_size') ?? DEFAULT_PAGE_SIZE);
	const pageSize = PAGE_SIZE_OPTIONS.includes(requestedPageSize)
		? requestedPageSize
		: DEFAULT_PAGE_SIZE;
	const filters = {
		search: url.searchParams.get('search') ?? '',
		ordering: url.searchParams.get('ordering') ?? '-date_added',
		known_ransomware_campaign_use: url.searchParams.get('known_ransomware_campaign_use') ?? '',
		imported_as_internal_vulnerability:
			url.searchParams.get('imported_as_internal_vulnerability') ?? ''
	};

	try {
		const params = new URLSearchParams();
		params.set('limit', String(pageSize));
		params.set('offset', String((safePage - 1) * pageSize));

		for (const [key, value] of Object.entries(filters)) {
			if (value) params.set(key, value);
		}

		const [entriesResponse, syncStateResponse, foldersResponse, severityResponse] = await Promise.all([
			fetch(`${BASE_API_URL}/cisa-kev-entries/?${params.toString()}`),
			fetch(`${BASE_API_URL}/cisa-kev-entries/sync-state/`),
			fetch(`${BASE_API_URL}/folders/?content_type=DO&content_type=GL&limit=500`),
			fetch(`${BASE_API_URL}/vulnerabilities/severity/`)
		]);

		return {
			entries: entriesResponse.ok ? await entriesResponse.json() : { count: 0, results: [] },
			syncState: syncStateResponse.ok ? await syncStateResponse.json() : null,
			folders: foldersResponse.ok ? await foldersResponse.json() : { results: [] },
			severityOptions: severityResponse.ok ? await severityResponse.json() : {},
			page: safePage,
			pageSize,
			pageSizeOptions: PAGE_SIZE_OPTIONS,
			filters
		};
	} catch (error) {
		return {
			entries: { count: 0, results: [] },
			syncState: null,
			folders: { results: [] },
			severityOptions: {},
			loadError:
				error instanceof Error ? error.message : 'Unable to load CISA KEV vulnerability catalog',
			page: safePage,
			pageSize,
			pageSizeOptions: PAGE_SIZE_OPTIONS,
			filters
		};
	}
};

export const actions: Actions = {
	sync: async ({ fetch }) => {
		try {
			const response = await fetch(`${BASE_API_URL}/cisa-kev-entries/sync/`, { method: 'POST' });
			const body = await loadJson(response);
			if (!response.ok) {
				return fail(response.status, { syncError: body.error ?? 'CISA KEV synchronization failed' });
			}
			return { syncResult: body };
		} catch (error) {
			return fail(503, {
				syncError:
					error instanceof Error
						? `CISA KEV synchronization failed: ${error.message}`
						: 'CISA KEV synchronization failed'
			});
		}
	},
	createInternalVulnerability: async ({ request, fetch }) => {
		const formData = await request.formData();
		const kevId = formData.get('kev_id');
		const folder = formData.get('folder');

		if (!kevId || !folder) {
			return fail(400, { createError: 'A CISA entry and a domain are required' });
		}

		const payload = {
			folder,
			name: formData.get('name')?.toString(),
			description: formData.get('description')?.toString(),
			severity: formData.get('severity') ? Number(formData.get('severity')) : undefined,
			assets: formList(formData, 'assets'),
			applied_controls: formList(formData, 'applied_controls'),
			security_exceptions: formList(formData, 'security_exceptions')
		};

		const response = await fetch(
			`${BASE_API_URL}/cisa-kev-entries/${kevId}/create-internal-vulnerability/`,
			{
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(payload)
			}
		);
		const body = await loadJson(response);
		if (!response.ok) {
			return fail(response.status, {
				createError: body.error ?? body.detail ?? 'Internal vulnerability creation failed',
				existing: body.existing
			});
		}
		return { createdVulnerability: body };
	}
};
