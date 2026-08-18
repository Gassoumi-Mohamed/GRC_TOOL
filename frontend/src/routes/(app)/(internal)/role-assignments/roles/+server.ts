import { BASE_API_URL } from '$lib/utils/constants';
import { error, type NumericRange, type RequestHandler } from '@sveltejs/kit';

export const GET: RequestHandler = async ({ fetch }) => {
	const response = await fetch(`${BASE_API_URL}/role-assignments/roles/`);

	if (!response.ok) {
		error(response.status as NumericRange<400, 599>, await response.json());
	}

	return new Response(JSON.stringify(await response.json()), {
		status: response.status,
		headers: { 'Content-Type': 'application/json' }
	});
};
