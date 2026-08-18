<script lang="ts">
	import { enhance } from '$app/forms';
	import { goto, invalidateAll } from '$app/navigation';
	import { buildNvdCveUrl } from '$lib/utils/cisa-kev';
	import { m } from '$paraglide/messages';
	import type { ActionData, PageData } from './$types';

	interface Props {
		data: PageData;
		form: ActionData;
	}

	let { data, form }: Props = $props();
	let syncing = $state(false);
	let creatingId = $state<string | null>(null);
	let selectedEntry = $state<any | null>(null);
	let searchTimeout: ReturnType<typeof setTimeout>;

	const folderResults = $derived(data.folders?.results ?? data.folders ?? []);
	const totalPages = $derived(Math.max(1, Math.ceil((data.entries?.count ?? 0) / data.pageSize)));
	const firstShown = $derived(
		(data.entries?.count ?? 0) === 0 ? 0 : (data.page - 1) * data.pageSize + 1
	);
	const lastShown = $derived(
		Math.min(data.page * data.pageSize, data.entries?.count ?? 0)
	);
	const paginationPages = $derived.by(() => {
		const visiblePages = new Set<number>();
		for (let page = 1; page <= Math.min(5, totalPages); page += 1) visiblePages.add(page);
		for (let page = data.page - 1; page <= data.page + 1; page += 1) {
			if (page >= 1 && page <= totalPages) visiblePages.add(page);
		}
		visiblePages.add(totalPages);
		return [...visiblePages].sort((a, b) => a - b);
	});
	const selectedEntryNvdUrl = $derived(
		selectedEntry ? buildNvdCveUrl(selectedEntry.cve_id) : null
	);

	function formatDate(value?: string | null) {
		if (!value) return 'N/A';
		const date = new Date(value);
		if (Number.isNaN(date.getTime())) return 'N/A';
		return new Intl.DateTimeFormat(undefined, {
			year: 'numeric',
			month: '2-digit',
			day: '2-digit'
		}).format(date);
	}

	function formatDateTime(value?: string | null) {
		if (!value) return 'N/A';
		const date = new Date(value);
		if (Number.isNaN(date.getTime())) return 'N/A';
		return new Intl.DateTimeFormat(undefined, {
			year: 'numeric',
			month: '2-digit',
			day: '2-digit',
			hour: '2-digit',
			minute: '2-digit'
		}).format(date);
	}

	function pageUrl(page: number) {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(data.filters)) {
			if (value) params.set(key, String(value));
		}
		params.set('page', String(page));
		params.set('page_size', String(data.pageSize));
		return `?${params.toString()}`;
	}

	function submitSearch(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		clearTimeout(searchTimeout);
		searchTimeout = setTimeout(() => {
			const formData = new FormData(input.form ?? undefined);
			const params = new URLSearchParams();
			for (const [key, value] of formData.entries()) {
				if (value.toString()) params.set(key, value.toString());
			}
			params.set('page', '1');
			goto(`?${params.toString()}`, {
				replaceState: true,
				noScroll: true,
				keepFocus: true
			});
		}, 400);
	}

	function buildDescription(entry: any) {
		return [
			entry.short_description,
			entry.required_action ? `Required action: ${entry.required_action}` : '',
			entry.due_date ? `Due date: ${entry.due_date}` : '',
			entry.source_url ? `Source: ${entry.source_url}` : '',
			entry.notes ? `Notes: ${entry.notes}` : ''
		]
			.filter(Boolean)
			.join('\n\n');
	}

	function ransomwareBadgeClass(value?: string | null) {
		return value === 'Known'
			? 'bg-blue-100 text-blue-700 ring-blue-200'
			: 'bg-slate-100 text-slate-600 ring-slate-200';
	}

</script>

<div class="space-y-4">
	<div class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-blue-100 bg-gradient-to-r from-blue-50 to-white p-4 shadow-sm">
		<div>
			<h1 class="text-2xl font-bold text-blue-600">{m.vulnerabilityZeroDay()}</h1>
			<p class="text-sm text-surface-600-400">
				{m.cisaKevLastSync()}:
				{formatDateTime(data.syncState?.synced_at)}
				{#if data.syncState?.catalog_version}
					<span class="ml-2">v{data.syncState.catalog_version}</span>
				{/if}
			</p>
		</div>
		<form
			method="POST"
			action="?/sync"
			use:enhance={() => {
				syncing = true;
				return async ({ update }) => {
					await update();
					syncing = false;
					await invalidateAll();
				};
			}}
		>
			<button class="btn btn-sm bg-blue-600 text-white hover:bg-blue-700" type="submit" disabled={syncing}>
				<i class="fa-solid fa-arrows-rotate mr-2"></i>
				{syncing ? m.cisaKevSyncing() : m.cisaKevSync()}
			</button>
		</form>
	</div>

	{#if form?.syncError}
		<div class="alert variant-filled-error">{form.syncError}</div>
	{:else if form?.syncResult}
		<div class="alert variant-filled-success">
			{m.cisaKevSyncSuccess({
				created: form.syncResult.created,
				updated: form.syncResult.updated,
				unchanged: form.syncResult.unchanged
			})}
		</div>
	{/if}
	{#if form?.createError}
		<div class="alert variant-filled-error">
			{form.createError}
			{#if form.existing}
				<a class="underline ml-2" href={`/vulnerabilities/${form.existing.id}`}>
					{m.openExistingObject()}
				</a>
			{/if}
		</div>
	{:else if form?.createdVulnerability}
		<div class="alert variant-filled-success">
			{m.cisaKevCreatedInternalVulnerability()}
			<a class="underline ml-2" href={`/vulnerabilities/${form.createdVulnerability.id}`}>
				{m.openObject()}
			</a>
		</div>
	{/if}
	{#if data.loadError}
		<div class="alert variant-filled-error">{data.loadError}</div>
	{/if}

	<form method="GET" class="card border border-surface-200-800 bg-surface-50-950 p-3 shadow-sm">
		<div class="grid items-center gap-3 lg:grid-cols-[auto_minmax(0,1fr)_220px_220px_260px_auto]">
			<button class="btn bg-blue-600 text-white hover:bg-blue-700" type="submit">
				<i class="fa-solid fa-filter mr-2"></i>{m.filters()}
			</button>
			<input
				class="input border-surface-300 focus:border-blue-500 focus:ring-blue-500"
				name="search"
				placeholder={m.searchPlaceholder()}
				value={data.filters.search}
				oninput={submitSearch}
			/>
			<select class="select" name="known_ransomware_campaign_use" value={data.filters.known_ransomware_campaign_use}>
				<option value="">{m.cisaKevAllRansomwareUse()}</option>
				<option value="Known">{m.cisaKevKnownRansomwareUse()}</option>
				<option value="Unknown">{m.cisaKevUnknownRansomwareUse()}</option>
			</select>
			<select class="select" name="ordering" value={data.filters.ordering}>
				<option value="-date_added">{m.cisaKevNewestFirst()}</option>
				<option value="date_added">{m.cisaKevOldestFirst()}</option>
				<option value="cve_id">CVE</option>
				<option value="vendor_project">{m.vendor()}</option>
				<option value="due_date">{m.dueDate()}</option>
			</select>
			<select
				class="select"
				name="imported_as_internal_vulnerability"
				value={data.filters.imported_as_internal_vulnerability}
			>
				<option value="">Imported internal: All</option>
				<option value="yes">Imported internal: Oui</option>
				<option value="no">Imported internal: Non</option>
			</select>
			<input type="hidden" name="page" value="1" />
			<label class="flex items-center gap-2">
				<span>Show</span>
				<select
					class="select w-24"
					name="page_size"
					value={data.pageSize}
					onchange={(event) => event.currentTarget.form?.requestSubmit()}
				>
					{#each data.pageSizeOptions ?? [10, 25, 50, 100] as option}
						<option value={option}>{option}</option>
					{/each}
				</select>
			</label>
		</div>
	</form>

	<div class="card overflow-hidden border border-surface-200-800 bg-surface-50-950 shadow-lg">
		<table class="table w-full">
			<thead class="bg-blue-50 text-blue-900">
				<tr>
					<th>CVE</th>
					<th>{m.vulnerabilityName()}</th>
					<th>{m.vendor()}</th>
					<th>{m.dateAdded()}</th>
					<th>{m.dueDate()}</th>
					<th>{m.ransomwareUse()}</th>
					<th>Imported as internal vulnerability</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each data.entries?.results ?? [] as entry}
					<tr class="odd:bg-white even:bg-surface-100-900 hover:bg-blue-50/60">
						<td>
							<span class="rounded bg-blue-100 px-2 py-1 font-semibold text-blue-700">{entry.cve_id}</span>
						</td>
						<td>{entry.vulnerability_name || '--'}</td>
						<td>{entry.vendor_project || '--'}</td>
						<td>{formatDate(entry.date_added)}</td>
						<td>{formatDate(entry.due_date)}</td>
						<td>
							<span class={`inline-flex rounded-full px-2 py-1 text-xs font-semibold ring-1 ${ransomwareBadgeClass(entry.known_ransomware_campaign_use)}`}>
								{entry.known_ransomware_campaign_use || '--'}
							</span>
						</td>
						<td class="text-center">
							{#if entry.imported_as_internal_vulnerability}
								<span class="inline-flex h-7 w-7 items-center justify-center rounded-full bg-green-100 text-green-700 ring-1 ring-green-200">
									<i class="fa-solid fa-check"></i>
								</span>
							{:else}
								<span class="text-surface-400">--</span>
							{/if}
						</td>
						<td class="text-right">
							<button
								class="btn btn-sm btn-icon bg-slate-100 text-slate-700 hover:bg-blue-100 hover:text-blue-700"
								type="button"
								onclick={() => (selectedEntry = entry)}
								aria-label={m.details()}
							>
								<i class="fa-solid fa-eye"></i>
							</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
		<div class="flex items-center justify-between border-t border-surface-200-800 bg-surface-50-950 p-3">
			<p>Showing {firstShown} to {lastShown} of {data.entries?.count ?? 0}</p>
			<div class="inline-flex overflow-hidden rounded-md border border-surface-200-800 bg-white">
				<a
					class="flex h-9 items-center border-r border-surface-200-800 px-4 text-sm hover:bg-blue-50"
					class:pointer-events-none={data.page <= 1}
					class:text-surface-400={data.page <= 1}
					href={pageUrl(data.page - 1)}
				>
					{m.previous()}
				</a>
				{#each paginationPages as page, index}
					{#if index > 0 && page - paginationPages[index - 1] > 1}
						<span class="flex h-9 w-10 items-center justify-center border-r border-surface-200-800 text-sm">...</span>
					{/if}
					<a
						class="flex h-9 w-10 items-center justify-center border-r border-surface-200-800 text-sm hover:bg-blue-50"
						class:bg-blue-50={page === data.page}
						class:font-bold={page === data.page}
						class:text-blue-700={page === data.page}
						href={pageUrl(page)}
					>
						{page}
					</a>
				{/each}
				<a
					class="flex h-9 items-center px-4 text-sm hover:bg-blue-50"
					class:pointer-events-none={data.page >= totalPages}
					class:text-surface-400={data.page >= totalPages}
					href={pageUrl(data.page + 1)}
				>
					{m.next()}
				</a>
			</div>
		</div>
	</div>
</div>

{#if selectedEntry}
	<div class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
		<div class="card max-h-[90vh] w-full max-w-5xl overflow-auto border border-blue-100 bg-surface-50-950 p-0 shadow-xl">
			<div class="border-b border-blue-100 bg-gradient-to-r from-blue-50 to-white p-5">
				<div class="flex items-start justify-between gap-4">
					<div class="space-y-2">
						<div class="flex flex-wrap items-center gap-2">
							<span class="rounded bg-blue-600 px-3 py-1 text-sm font-bold text-white">
								{selectedEntry.cve_id}
							</span>
							<span class={`inline-flex rounded-full px-2 py-1 text-xs font-semibold ring-1 ${ransomwareBadgeClass(selectedEntry.known_ransomware_campaign_use)}`}>
								{selectedEntry.known_ransomware_campaign_use || 'N/A'}
							</span>
						</div>
						<h2 class="text-xl font-bold text-blue-700">{selectedEntry.vulnerability_name || '--'}</h2>
						<p class="text-sm text-surface-600-400">
							{selectedEntry.vendor_project || 'N/A'} / {selectedEntry.product || 'N/A'}
						</p>
					</div>
					<button
						class="btn btn-sm btn-icon bg-white hover:bg-blue-100"
						type="button"
						onclick={() => (selectedEntry = null)}
						aria-label="Close"
					>
						<i class="fa-solid fa-xmark"></i>
					</button>
				</div>
			</div>

			<div class="grid gap-4 p-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)]">
				<div>
					<div class="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
						<div class="rounded-md border border-blue-100 bg-blue-50 p-3">
							<p class="text-xs font-semibold uppercase text-blue-700">{m.dateAdded()}</p>
							<p class="mt-1 font-semibold">{formatDate(selectedEntry.date_added)}</p>
						</div>
						<div class="rounded-md border border-amber-100 bg-amber-50 p-3">
							<p class="text-xs font-semibold uppercase text-amber-700">{m.dueDate()}</p>
							<p class="mt-1 font-semibold">{formatDate(selectedEntry.due_date)}</p>
						</div>
						<div class="rounded-md border border-slate-200 bg-slate-50 p-3">
							<p class="text-xs font-semibold uppercase text-slate-600">{m.cwes()}</p>
							<p class="mt-1 font-semibold">{(selectedEntry.cwes ?? []).join(', ') || 'N/A'}</p>
						</div>
						<div class="rounded-md border border-slate-200 bg-slate-50 p-3">
							<p class="text-xs font-semibold uppercase text-slate-600">{m.ransomwareUse()}</p>
							<p class="mt-1 font-semibold">{selectedEntry.known_ransomware_campaign_use || 'N/A'}</p>
						</div>
					</div>

					<div class="space-y-4">
						<section class="rounded-md border border-surface-200-800 bg-white p-4">
							<h3 class="mb-2 font-bold text-blue-700">{m.description()}</h3>
							<p class="leading-relaxed">{selectedEntry.short_description || 'N/A'}</p>
						</section>
						<section class="rounded-md border border-surface-200-800 bg-white p-4">
							<h3 class="mb-2 font-bold text-blue-700">{m.requiredAction()}</h3>
							<p class="leading-relaxed">{selectedEntry.required_action || 'N/A'}</p>
						</section>
						<section class="rounded-md border border-surface-200-800 bg-white p-4">
							<h3 class="mb-2 font-bold text-blue-700">{m.notes()}</h3>
							<p class="leading-relaxed">{selectedEntry.notes || 'N/A'}</p>
						</section>
						{#if selectedEntryNvdUrl}
							<a
								class="btn btn-sm bg-blue-100 text-blue-700 hover:bg-blue-200"
								href={selectedEntryNvdUrl}
								target="_blank"
								rel="noopener noreferrer"
								title={m.openCveSourceHelp()}
							>
								<i class="fa-solid fa-arrow-up-right-from-square mr-2"></i>
								{m.openCveSource()}
							</a>
						{:else}
							<button
								class="btn btn-sm bg-slate-100 text-slate-400"
								type="button"
								disabled
								title={m.invalidCveSourceHelp()}
							>
								<i class="fa-solid fa-circle-exclamation mr-2"></i>
								{m.openCveSource()}
							</button>
							<p class="text-sm text-red-600">{m.invalidCveSourceHelp()}</p>
						{/if}
					</div>
				</div>

				<form
					method="POST"
					action="?/createInternalVulnerability"
					class="h-fit space-y-3 rounded-md border border-blue-100 bg-blue-50/60 p-4"
					use:enhance={() => {
						creatingId = selectedEntry.id;
						return async ({ update }) => {
							await update();
							creatingId = null;
							await invalidateAll();
						};
					}}
				>
					<div class="mb-2">
						<h3 class="font-bold text-blue-700">{m.createInternalVulnerability()}</h3>
						<p class="text-xs text-surface-600-400">{m.cisaKevManualAssociationsHelp()}</p>
					</div>
					<input type="hidden" name="kev_id" value={selectedEntry.id} />
					<input type="hidden" name="name" value={selectedEntry.vulnerability_name || selectedEntry.cve_id} />
					<input type="hidden" name="description" value={buildDescription(selectedEntry)} />
					<label class="label">
						<span>{m.domain()}</span>
						<select class="select" name="folder" required>
							<option value="">{m.selectAnOption()}</option>
							{#each folderResults as folder}
								<option value={folder.id}>{folder.name}</option>
							{/each}
						</select>
					</label>
					<label class="label">
						<span>{m.severity()}</span>
						<select class="select" name="severity">
							<option value="">{m.selectAnOption()}</option>
							{#each Object.entries(data.severityOptions ?? {}) as [value, label]}
								<option value={value}>{label}</option>
							{/each}
						</select>
					</label>
					<button
						class="btn btn-sm w-full bg-blue-600 text-white hover:bg-blue-700"
						type="submit"
						disabled={creatingId === selectedEntry.id}
					>
						<i class="fa-solid fa-file-circle-plus mr-2"></i>
						{m.createInternalVulnerability()}
					</button>
				</form>
			</div>
		</div>
	</div>
{/if}
