import { BASE_API_URL } from '$lib/utils/constants';
import { m } from '$paraglide/messages';
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load = (async ({ fetch, locals, url }) => {
	if (!locals.user?.is_admin && !locals.user?.is_superuser) {
		error(403, m.quizAdminOnly());
	}
	const response = await fetch(`${BASE_API_URL}/quiz/admin/quizzes/?limit=100`);
	if (!response.ok) error(response.status, m.quizLoadError());
	const payload = await response.json();
	const quizzes = payload.results ?? payload;
	return {
		quizzes,
		initialQuiz: url.searchParams.get('quiz') ?? quizzes[0]?.id ?? '',
		locale: locals.user?.preferences?.lang ?? 'en',
		title: m.quizResults()
	};
}) satisfies PageServerLoad;
