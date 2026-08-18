import { BASE_API_URL } from '$lib/utils/constants';
import { m } from '$paraglide/messages';
import type { PageServerLoad } from './$types';

export const load = (async ({ fetch, locals, url }) => {
	const selectedQuizId = url.searchParams.get('quiz');
	const [listResponse, quizResponse] = await Promise.all([
		fetch(`${BASE_API_URL}/quiz/mine/`),
		selectedQuizId
			? fetch(`${BASE_API_URL}/quiz/active/?quiz=${encodeURIComponent(selectedQuizId)}`)
			: Promise.resolve(null)
	]);
	const quizList = listResponse.ok ? (await listResponse.json()).results : [];
	const quizData = quizResponse
		? quizResponse.ok
			? await quizResponse.json()
			: { quiz: null, attempt: null, loadError: true }
		: { quiz: null, attempt: null };

	return {
		quizData,
		quizList,
		selectedQuizId,
		isAdmin: Boolean(locals.user?.is_admin || locals.user?.is_superuser),
		locale: locals.user?.preferences?.lang ?? 'en',
		title: m.securityAwarenessQuiz()
	};
}) satisfies PageServerLoad;
