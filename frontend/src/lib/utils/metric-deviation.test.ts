import { describe, expect, test } from 'vitest';
import {
	buildMetricDeviationPoints,
	calculateMetricDeviation,
	getLatestMetricDeviation
} from './metric-deviation';

describe('metric deviation', () => {
	test('returns -0.4 for 99.5 against 99.9 when higher is better', () => {
		expect(calculateMetricDeviation(99.5, 99.9, true)).toBe(-0.4);
	});

	test('returns +0.05 for 99.95 against 99.9 when higher is better', () => {
		expect(calculateMetricDeviation(99.95, 99.9, true)).toBe(0.05);
	});

	test('inverts the calculation when lower values are better', () => {
		expect(calculateMetricDeviation(8, 10, false)).toBe(2);
		expect(calculateMetricDeviation(12, 10, false)).toBe(-2);
	});

	test('returns null or an empty list when target or samples are missing', () => {
		expect(calculateMetricDeviation(99.5, null, true)).toBeNull();
		expect(getLatestMetricDeviation([], 99.9, true)).toBeNull();
		expect(buildMetricDeviationPoints([], 99.9, true)).toEqual([]);
		expect(
			buildMetricDeviationPoints(
				[{ timestamp: '2026-07-23T09:00:00Z', value: { result: 99.5 } }],
				null,
				true
			)
		).toEqual([]);
	});

	test('sorts deviation points chronologically', () => {
		const points = buildMetricDeviationPoints(
			[
				{ timestamp: '2026-07-23T10:00:00Z', value: JSON.stringify({ result: 99.6 }) },
				{ timestamp: '2026-07-23T08:00:00Z', value: { result: 99.4 } },
				{ timestamp: '2026-07-23T09:00:00Z', raw_value: 99.5 }
			],
			99.9,
			true
		);

		expect(points.map((point) => point.timestamp)).toEqual([
			'2026-07-23T08:00:00Z',
			'2026-07-23T09:00:00Z',
			'2026-07-23T10:00:00Z'
		]);
		expect(points.map((point) => point.deviation)).toEqual([-0.5, -0.4, -0.3]);
	});
});
