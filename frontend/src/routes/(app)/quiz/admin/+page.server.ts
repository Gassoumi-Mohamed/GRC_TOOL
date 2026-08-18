import { BASE_API_URL } from '$lib/utils/constants';
import { m } from '$paraglide/messages';
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load = (async ({ fetch, locals, url }) => {
	if (!locals.user?.is_admin && !locals.user?.is_superuser) {
		error(403, m.quizAdminOnly());
	}
	const createMode = url.searchParams.get('create') === 'true';
	let quizzes = [];
	if (!createMode) {
		const response = await fetch(`${BASE_API_URL}/quiz/admin/quizzes/?limit=100`);
		if (!response.ok) error(response.status, m.quizLoadError());
		const payload = await response.json();
		quizzes = payload.results ?? payload;
	}
	return {
		quizzes,
		createMode,
		locale: locals.user?.preferences?.lang ?? 'en',
		title: m.quizAdministration()
	};
}) satisfies PageServerLoad;
