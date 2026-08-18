<script lang="ts">
	import { onMount } from 'svelte';
	import { getLocale } from '$paraglide/runtime';
	import { m } from '$paraglide/messages';
	import { formatMetricDeviation, type MetricDeviationPoint } from '$lib/utils/metric-deviation';
	import { formatDate } from '$lib/utils/datetime';

	interface Props {
		points?: MetricDeviationPoint[];
		unitName?: string;
		width?: string;
		height?: string;
		classesContainer?: string;
	}

	let {
		points = [],
		unitName = '',
		width = 'w-full',
		height = 'h-80',
		classesContainer = ''
	}: Props = $props();

	const chart_id = `metric-deviation-chart-${crypto.randomUUID()}`;
	const locale = $derived(getLocale());

	onMount(async () => {
		if (points.length === 0) return;

		const echarts = await import('echarts');
		const chart = echarts.init(
			document.getElementById(chart_id),
			document.documentElement.classList.contains('dark') ? 'dark' : null,
			{ renderer: 'svg' }
		);

		const chartData = points.map((point) => [
			point.timestamp,
			point.deviation,
			point.measuredValue,
			point.targetValue
		]);

		const option = {
			backgroundColor: 'transparent',
			grid: {
				top: 40,
				right: 40,
				bottom: 60,
				left: 60
			},
			tooltip: {
				trigger: 'axis',
				formatter: function (params) {
					const value = params[0].value;
					const date = formatDate(new Date(value[0]), true, locale);
					const measured = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(
						value[2]
					);
					const target = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(
						value[3]
					);
					const deviation = formatMetricDeviation(value[1], unitName, locale);

					return `${date}<br/>${m.measuredValue()}: ${measured}<br/>${m.target()}: ${target}<br/>${m.deviation()}: ${deviation}`;
				}
			},
			xAxis: {
				type: 'time',
				axisLabel: {
					formatter: function (value) {
						return formatDate(new Date(value), false, locale);
					}
				}
			},
			yAxis: {
				type: 'value',
				name: unitName === 'percentage' ? m.percentagePoint() : unitName,
				nameLocation: 'middle',
				nameGap: 50
			},
			series: [
				{
					name: m.deviation(),
					type: 'line',
					smooth: true,
					symbol: 'circle',
					symbolSize: 8,
					lineStyle: {
						width: 2,
						color: 'rgb(59, 130, 246)'
					},
					itemStyle: {
						color: function (params) {
							return params.value[1] >= 0 ? 'rgb(22, 163, 74)' : 'rgb(220, 38, 38)';
						}
					},
					markLine: {
						symbol: 'none',
						lineStyle: {
							color: 'rgb(100, 116, 139)',
							type: 'dashed'
						},
						label: {
							formatter: '0'
						},
						data: [{ yAxis: 0 }]
					},
					data: chartData
				}
			]
		};

		chart.setOption(option);

		const handleResize = () => chart.resize();
		window.addEventListener('resize', handleResize);

		return () => {
			window.removeEventListener('resize', handleResize);
			chart.dispose();
		};
	});
</script>

{#if points.length > 0}
	<div id={chart_id} class="{height} {width} {classesContainer}"></div>
{:else}
	<div class="flex items-center justify-center {height} {width} bg-surface-50-950 rounded-lg">
		<p class="text-surface-600-400 text-sm">{m.noDeviationDataAvailable()}</p>
	</div>
{/if}
