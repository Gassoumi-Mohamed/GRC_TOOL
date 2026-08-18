<script lang="ts">
	import type { PageData, ActionData } from './$types';
	import DetailView from '$lib/components/DetailView/DetailView.svelte';
	import MetricSampleChart from '$lib/components/Chart/MetricSampleChart.svelte';
	import MetricDeviationChart from '$lib/components/Chart/MetricDeviationChart.svelte';
	import { m } from '$paraglide/messages';
	import { getLocale } from '$paraglide/runtime';
	import { invalidate } from '$app/navigation';
	import { getModalStore } from '$lib/components/Modals/stores';
	import { onMount } from 'svelte';
	import {
		buildMetricDeviationPoints,
		formatMetricDeviation,
		getLatestMetricDeviation
	} from '$lib/utils/metric-deviation';

	interface Props {
		data: PageData;
		form: ActionData;
	}

	let { data, form }: Props = $props();
	const metricInstance = $derived(data.data);
	const metricDefinition = $derived(metricInstance?.metric_definition);
	const isQualitative = $derived(metricDefinition?.category === 'qualitative');
	const samples = $derived(data.samples || []);
	const targetValue = $derived(metricInstance?.target_value);
	const unitName = $derived(metricDefinition?.unit?.name || '');
	const higherIsBetter = $derived(metricDefinition?.higher_is_better ?? true);
	const canCalculateDeviation = $derived(
		!isQualitative && targetValue !== null && targetValue !== undefined
	);
	const deviationPoints = $derived(
		canCalculateDeviation ? buildMetricDeviationPoints(samples, targetValue, higherIsBetter) : []
	);
	const latestDeviation = $derived(
		canCalculateDeviation ? getLatestMetricDeviation(samples, targetValue, higherIsBetter) : null
	);
	const formattedDeviation = $derived(
		formatMetricDeviation(latestDeviation, unitName, getLocale())
	);

	const modalStore = getModalStore();

	// Watch for modal close and refresh data
	let previousModalCount = 0;
	onMount(() => {
		const unsubscribe = modalStore.subscribe((modals) => {
			// Only invalidate when modal is closed (going from 1+ to 0)
			if (previousModalCount > 0 && modals.length === 0) {
				invalidate('metric-instance:samples');
			}
			previousModalCount = modals.length;
		});

		return unsubscribe;
	});
</script>

<DetailView {data} {form}>
	{#snippet widgets()}
		<div class="h-full flex flex-col space-y-4">
			<!-- Current Value -->
			<div class="card p-4 bg-surface-50-950 shadow-sm">
				<h3 class="text-lg font-semibold mb-3">{m.currentValue()}</h3>
				<div class="text-3xl font-bold text-primary-600">
					{metricInstance?.current_value || 'N/A'}
				</div>
				<div class="mt-4 border-t border-surface-200-800 pt-3">
					<p class="text-sm text-surface-600-400">{m.deviationFromTarget()}</p>
					<p
						class="text-xl font-semibold {latestDeviation === null
							? 'text-surface-600-400'
							: latestDeviation >= 0
								? 'text-green-600'
								: 'text-red-600'}"
					>
						{formattedDeviation}
					</p>
				</div>
			</div>

			<!-- Sample Timeline Chart -->
			<div class="card p-4 bg-surface-50-950 shadow-sm">
				<h3 class="text-lg font-semibold mb-3">{m.sampleTimeline()}</h3>
				{#key samples.length}
					<MetricSampleChart {samples} {metricDefinition} height="h-80" />
				{/key}
			</div>

			<!-- Deviation Evolution Chart -->
			<div class="card p-4 bg-surface-50-950 shadow-sm">
				<h3 class="text-lg font-semibold mb-3">{m.deviationEvolution()}</h3>
				{#key `${deviationPoints.length}-${targetValue}-${higherIsBetter}`}
					<MetricDeviationChart points={deviationPoints} {unitName} height="h-80" />
				{/key}
			</div>
		</div>
	{/snippet}
</DetailView>
