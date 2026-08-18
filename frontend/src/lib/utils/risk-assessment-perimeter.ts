export function relatedObjectId(value: unknown): string | undefined {
	if (typeof value === 'string' || typeof value === 'number') {
		const id = String(value);
		return id || undefined;
	}

	if (value && typeof value === 'object') {
		const object = value as Record<string, unknown>;
		return relatedObjectId(object.id ?? object.value ?? object.uuid);
	}

	return undefined;
}

export function perimeterBelongsToFolder(perimeter: unknown, folder: unknown): boolean {
	const folderId = relatedObjectId(folder);
	if (!folderId || !perimeter || typeof perimeter !== 'object') return false;

	return relatedObjectId((perimeter as Record<string, unknown>).folder) === folderId;
}

export function filterPerimetersByFolder<T>(perimeters: T[], folder: unknown): T[] {
	if (!relatedObjectId(folder)) return [];
	return perimeters.filter((perimeter) => perimeterBelongsToFolder(perimeter, folder));
}

export function shouldClearPerimeter(
	previousFolder: unknown,
	nextFolder: unknown,
	perimeter: unknown
): boolean {
	const hasPerimeter = Array.isArray(perimeter)
		? perimeter.some((value) => Boolean(relatedObjectId(value)))
		: Boolean(relatedObjectId(perimeter));

	return hasPerimeter && relatedObjectId(previousFolder) !== relatedObjectId(nextFolder);
}
