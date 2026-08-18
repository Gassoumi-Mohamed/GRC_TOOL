<script lang="ts">
	import AutocompleteSelect from '../AutocompleteSelect.svelte';
	import Checkbox from '$lib/components/Forms/Checkbox.svelte';
	import type { CacheLock, ModelInfo } from '$lib/utils/types';
	import type { SuperForm } from 'sveltekit-superforms';
	import * as m from '$paraglide/messages';

	interface Props {
		form: SuperForm<any>;
		model: ModelInfo;
		cacheLocks?: Record<string, CacheLock>;
		formDataCache?: Record<string, any>;
	}

	let { form, cacheLocks = {}, formDataCache = $bindable({}) }: Props = $props();

	function clearPrincipal(field: 'user' | 'user_group') {
		form.form.update((data) => ({ ...data, [field]: null }));
	}
</script>

<p class="text-sm text-surface-600-400">{m.roleAssignmentPrincipalHelp()}</p>

<div class="grid grid-cols-1 gap-4 md:grid-cols-2">
	<AutocompleteSelect
		{form}
		optionsEndpoint="users"
		optionsLabelField="email"
		field="user"
		cacheLock={cacheLocks['user']}
		bind:cachedValue={formDataCache['user']}
		label={m.user()}
		onChange={(value) => value && clearPrincipal('user_group')}
	/>
	<AutocompleteSelect
		{form}
		optionsEndpoint="user-groups"
		pathField="path"
		field="user_group"
		cacheLock={cacheLocks['user_group']}
		bind:cachedValue={formDataCache['user_group']}
		label={m.userGroup()}
		onChange={(value) => value && clearPrincipal('user')}
	/>
</div>

<AutocompleteSelect
	{form}
	optionsEndpoint="role-assignments/roles"
	field="role"
	cacheLock={cacheLocks['role']}
	bind:cachedValue={formDataCache['role']}
	label={m.role()}
/>

<AutocompleteSelect
	{form}
	multiple
	optionsEndpoint="folders?content_type=DO"
	optionsLabelField="name"
	pathField="path"
	field="perimeter_folders"
	cacheLock={cacheLocks['perimeter_folders']}
	bind:cachedValue={formDataCache['perimeter_folders']}
	label={m.domains()}
	helpText={m.roleAssignmentDomainsHelp()}
/>

<Checkbox
	{form}
	field="is_recursive"
	label={m.recursiveRoleAssignment()}
	helpText={m.recursiveRoleAssignmentHelp()}
/>
