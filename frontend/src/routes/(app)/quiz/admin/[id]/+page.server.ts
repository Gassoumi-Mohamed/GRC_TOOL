import { BASE_API_URL } from '$lib/utils/constants';
import { m } from '$paraglide/messages';
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load = (async ({ fetch, locals, params }) => {
	if (!locals.user?.is_admin && !locals.user?.is_superuser) {
		error(403, m.quizAdminOnly());
	}
	const response = await fetch(`${BASE_API_URL}/quiz/admin/quizzes/${params.id}/`);
	if (!response.ok) error(response.status, m.quizLoadError());
	const quiz = await response.json();
	return { quiz, title: quiz.title };
}) satisfies PageServerLoad;
