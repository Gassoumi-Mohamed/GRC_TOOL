<script lang="ts">
	import Anchor from '$lib/components/Anchor/Anchor.svelte';
	import AutocompleteSelect from '$lib/components/Forms/AutocompleteSelect.svelte';
	import SuperForm from '$lib/components/Forms/Form.svelte';
	import { getOptions } from '$lib/utils/crud';
	import { composerSchema } from '$lib/utils/schemas';
	import { m } from '$paraglide/messages';
	import { onMount } from 'svelte';
	import type { SuperValidated } from 'sveltekit-superforms';
	import { zod } from 'sveltekit-superforms/adapters';
	import type { z } from 'zod';

	interface Props {
		composerForm: SuperValidated<z.infer<typeof composerSchema>>;
	}

	let { composerForm }: Props = $props();

	let options: { label: string; value: string }[] | undefined = $state();

	onMount(async () => {
		const riskAssessments = await fetch('/risk-assessments')
			.then((res) => res.json())
			.then((res) => res.results);
		options = getOptions({
			objects: riskAssessments,
			label: 'str',
			extra_fields: [['perimeter', 'str']]
		});
	});
</script>

<SuperForm
	dataType="json"
	data={composerForm}
	validators={zod(composerSchema)}
	taintedMessage={null}
>
	{#snippet children({ form, data })}
		<div
			class="flex flex-col space-y-2 items-center card preset-tonal-surface border border-surface-500 p-4"
		>
			{#if options}
				<AutocompleteSelect
					multiple={true}
					{form}
					field="risk_assessments"
					placeholder={m.selectTargets()}
					{options}
				/>
				{#if data.risk_assessments && data.risk_assessments.length > 0}
					<Anchor
						href={`/analytics/composer/?risk_assessment=${data.risk_assessments}`}
						label={m.composer()}
						class="btn preset-filled-primary-500">{m.processButton()}</Anchor
					>
				{:else}
					<p class="btn-base rounded-base select-none preset-filled-surface-500 opacity-30">
						{m.processButton()}
					</p>
				{/if}
			{/if}
		</div>
	{/snippet}
</SuperForm>
