import { m } from '$paraglide/messages';
import { resolveDocumentationLocale } from '$lib/documentation-content';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals, cookies }) => {
	const platformLocale = locals.user?.preferences?.lang ?? cookies.get('LOCALE');
	const locale = resolveDocumentationLocale(platformLocale);

	return {
		title: m.documentation({}, { locale }),
		locale
	};
};
