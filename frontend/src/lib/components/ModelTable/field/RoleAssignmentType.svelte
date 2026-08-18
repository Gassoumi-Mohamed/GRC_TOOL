<script lang="ts">
	import { m } from '$paraglide/messages';

	let { cell }: { cell: boolean | string } = $props();
	let isSystem = $derived(cell === true || cell === 'true');
</script>

<span
	class="inline-flex items-center px-2 py-0.5 rounded-sm text-xs font-semibold {isSystem
		? 'bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200'
		: 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200'}"
>
	{isSystem ? m.system() : m.custom()}
</span>
