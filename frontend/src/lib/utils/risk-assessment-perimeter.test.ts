import { describe, expect, it } from 'vitest';
import {
	filterPerimetersByFolder,
	perimeterBelongsToFolder,
	shouldClearPerimeter
} from './risk-assessment-perimeter';

const TUNIS_ID = '11111111-1111-4111-8111-111111111111';
const DEMO_ID = '22222222-2222-4222-8222-222222222222';

const perimeters = [
	{
		id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
		name: 'Shared perimeter name',
		folder: { id: TUNIS_ID, name: 'Tunis' }
	},
	{
		id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
		name: 'Shared perimeter name',
		folder: { id: DEMO_ID, name: 'DEMO' }
	}
];

describe('domain perimeter filtering', () => {
	it('returns only perimeters whose folder id is Tunis', () => {
		expect(filterPerimetersByFolder(perimeters, TUNIS_ID)).toEqual([perimeters[0]]);
	});

	it('returns only perimeters whose folder id is DEMO', () => {
		expect(filterPerimetersByFolder(perimeters, DEMO_ID)).toEqual([perimeters[1]]);
	});

	it('returns no perimeter when no folder is selected', () => {
		expect(filterPerimetersByFolder(perimeters, undefined)).toEqual([]);
	});

	it('clears the current perimeter when the folder changes', () => {
		expect(shouldClearPerimeter(TUNIS_ID, DEMO_ID, perimeters[0].id)).toBe(true);
	});

	it('clears multiple selected perimeters when the folder changes', () => {
		expect(shouldClearPerimeter(TUNIS_ID, DEMO_ID, [perimeters[0].id, perimeters[1].id])).toBe(
			true
		);
	});

	it('keeps the current perimeter in edit mode when its folder is unchanged', () => {
		expect(shouldClearPerimeter(TUNIS_ID, TUNIS_ID, perimeters[0].id)).toBe(false);
		expect(perimeterBelongsToFolder(perimeters[0], TUNIS_ID)).toBe(true);
	});

	it('rejects a perimeter from a different folder even when its name is identical', () => {
		expect(perimeterBelongsToFolder(perimeters[1], TUNIS_ID)).toBe(false);
	});
});
