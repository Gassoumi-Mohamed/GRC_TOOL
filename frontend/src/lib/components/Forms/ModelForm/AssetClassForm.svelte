<script lang="ts">
	import AutocompleteSelect from '../AutocompleteSelect.svelte';
	import type { SuperValidated } from 'sveltekit-superforms';
	import type { CacheLock, ModelInfo } from '$lib/utils/types';

	interface Props {
		form: SuperValidated<any>;
		model: ModelInfo;
		cacheLocks?: Record<string, CacheLock>;
		formDataCache?: Record<string, any>;
		object?: Record<string, any>;
	}

	let {
		form,
		model,
		cacheLocks = {},
		formDataCache = $bindable({}),
		object = {}
	}: Props = $props();
</script>

<AutocompleteSelect
	{form}
	optionsEndpoint="asset-class"
	optionsLabelField="full_path"
	optionsSelf={object}
	field="parent"
	cacheLock={cacheLocks['parent']}
	bind:cachedValue={formDataCache['parent']}
	label="Parent class"
/>
