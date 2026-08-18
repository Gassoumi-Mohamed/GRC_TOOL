export interface MetricDeviationSample {
	timestamp: string;
	value?: unknown;
	raw_value?: unknown;
	display_value?: string;
}

export interface MetricDeviationPoint {
	timestamp: string;
	measuredValue: number;
	targetValue: number;
	deviation: number;
}

function toFiniteNumber(value: unknown): number | null {
	if (value === null || value === undefined || value === '') return null;
	const numberValue = typeof value === 'number' ? value : Number(value);
	return Number.isFinite(numberValue) ? numberValue : null;
}

function parseSampleValue(value: unknown): unknown {
	if (typeof value !== 'string') return value;
	try {
		return JSON.parse(value);
	} catch {
		return value;
	}
}

export function extractMeasuredValue(sample: MetricDeviationSample): number | null {
	const rawValue = toFiniteNumber(sample.raw_value);
	if (rawValue !== null) return rawValue;

	const parsedValue = parseSampleValue(sample.value);
	if (typeof parsedValue === 'object' && parsedValue !== null && 'result' in parsedValue) {
		return toFiniteNumber((parsedValue as { result?: unknown }).result);
	}
	return toFiniteNumber(parsedValue);
}

export function calculateMetricDeviation(
	measuredValue: unknown,
	targetValue: unknown,
	higherIsBetter = true
): number | null {
	const measured = toFiniteNumber(measuredValue);
	const target = toFiniteNumber(targetValue);
	if (measured === null || target === null) return null;

	const deviation = higherIsBetter ? measured - target : target - measured;
	return Number(deviation.toFixed(10));
}

export function buildMetricDeviationPoints(
	samples: MetricDeviationSample[],
	targetValue: unknown,
	higherIsBetter = true
): MetricDeviationPoint[] {
	const target = toFiniteNumber(targetValue);
	if (target === null) return [];

	return samples
		.map((sample) => {
			const measuredValue = extractMeasuredValue(sample);
			const deviation = calculateMetricDeviation(measuredValue, target, higherIsBetter);
			const timestampValue = new Date(sample.timestamp).getTime();
			if (measuredValue === null || deviation === null || Number.isNaN(timestampValue)) return null;

			return {
				timestamp: sample.timestamp,
				measuredValue,
				targetValue: target,
				deviation
			};
		})
		.filter((point): point is MetricDeviationPoint => point !== null)
		.sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());
}

export function getLatestMetricDeviation(
	samples: MetricDeviationSample[],
	targetValue: unknown,
	higherIsBetter = true
): number | null {
	const points = buildMetricDeviationPoints(samples, targetValue, higherIsBetter);
	return points.at(-1)?.deviation ?? null;
}

export function formatMetricDeviation(
	deviation: number | null,
	unitName = '',
	locale = 'en'
): string {
	if (deviation === null) return 'N/A';

	const formatted = new Intl.NumberFormat(locale, {
		signDisplay: 'exceptZero',
		maximumFractionDigits: 2
	}).format(deviation);

	if (unitName === 'percentage') return `${formatted} point`;
	return unitName ? `${formatted} ${unitName}` : formatted;
}
