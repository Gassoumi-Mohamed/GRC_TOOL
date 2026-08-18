import { BASE_API_URL } from '$lib/utils/constants';
import type { RequestHandler } from './$types';

const proxy: RequestHandler = async ({ fetch, params, request, url }) => {
	const endpoint = `${BASE_API_URL}/quiz/${params.path}/${url.search}`;
	const headers = new Headers();
	const contentType = request.headers.get('content-type');
	if (contentType) headers.set('content-type', contentType);

	const hasBody = !['GET', 'HEAD'].includes(request.method);
	const response = await fetch(endpoint, {
		method: request.method,
		headers,
		body: hasBody ? await request.arrayBuffer() : undefined
	});
	const responseHeaders = new Headers();
	for (const name of ['content-type', 'content-disposition']) {
		const value = response.headers.get(name);
		if (value) responseHeaders.set(name, value);
	}
	return new Response(response.body, {
		status: response.status,
		headers: responseHeaders
	});
};

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
