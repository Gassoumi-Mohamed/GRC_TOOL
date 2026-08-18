<script lang="ts">
	import { page } from '$app/state';
	import { documentationContent, documentationRoleCodes } from '$lib/documentation-content';

	let { data } = $props();
	const content = $derived(documentationContent[data.locale]);
	const isThirdParty = $derived(Boolean(page.data.user?.is_third_party));
</script>

<svelte:head>
	<meta name="robots" content="noindex,nofollow" />
</svelte:head>

<div class="mx-auto max-w-screen-2xl space-y-6 text-surface-950-50" data-locale={data.locale}>
	<section class="border border-surface-300-700 bg-surface-50-950 shadow-sm">
		<div class="border-b border-surface-200-800 px-6 py-5">
			<div class="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
				<div class="max-w-4xl">
					<p class="text-xs font-semibold uppercase text-blue-600">{content.meta.eyebrow}</p>
					<h1 class="mt-1 text-2xl font-bold">{content.meta.title}</h1>
					<p class="mt-2 text-sm leading-6 text-surface-600-400">{content.meta.intro}</p>
				</div>
				<div class="space-y-2">
					<div
						class="flex items-center gap-2 border-l-4 border-blue-600 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:bg-blue-950 dark:text-blue-100"
					>
						<i class="fa-solid fa-circle-info" aria-hidden="true"></i>
						<span>{content.meta.notice}</span>
					</div>
					<div class="flex items-center justify-end gap-2 text-xs text-surface-500">
						<i class="fa-solid fa-eye" aria-hidden="true"></i>
						<span>{content.meta.readOnly}</span>
					</div>
				</div>
			</div>
		</div>

		<nav
			aria-label={data.locale === 'fr' ? 'Sommaire du guide' : 'Guide contents'}
			class="flex flex-wrap gap-x-5 gap-y-2 px-6 py-3 text-sm"
		>
			{#each content.navigation as item}
				<a class="text-blue-700 hover:underline dark:text-blue-300" href={`#${item[0]}`}
					>{item[1]}</a
				>
			{/each}
		</nav>
	</section>

	<section
		id="access"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-sitemap text-xl text-blue-600" aria-hidden="true"></i>
			<div>
				<h2 class="text-xl font-bold">{content.access.title}</h2>
				<p class="text-sm text-surface-600-400">{content.access.subtitle}</p>
			</div>
		</header>

		<div class="mt-5 grid gap-5 lg:grid-cols-3">
			{#each content.access.concepts as concept, index}
				<div
					class="border-t-4 pt-3"
					class:border-blue-600={index === 0}
					class:border-cyan-500={index === 1}
					class:border-emerald-500={index === 2}
				>
					<h3 class="font-semibold">{concept.title}</h3>
					<p class="mt-1 text-sm leading-6 text-surface-600-400">{concept.text}</p>
				</div>
			{/each}
		</div>

		<div class="mt-6 overflow-x-auto">
			<table class="w-full min-w-[760px] border-collapse text-left text-sm">
				<thead class="bg-surface-100-900">
					<tr>
						{#each content.access.headers as header}
							<th class="border border-surface-300-700 px-3 py-2">{header}</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each content.access.rows as row, index}
						<tr class={index % 2 === 1 ? 'bg-surface-100-900/50' : ''}>
							{#each row as cell, cellIndex}
								<td
									class="border border-surface-300-700 px-3 py-2"
									class:font-medium={cellIndex === 0}>{cell}</td
								>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		{#if !isThirdParty}
			<div class="mt-5 flex flex-wrap gap-2 text-sm">
				<a class="btn preset-tonal-primary" href="/folders"
					><i class="fa-solid fa-sitemap" aria-hidden="true"></i>{content.access.links.domains}</a
				>
				<a class="btn preset-tonal-primary" href="/perimeters"
					><i class="fa-solid fa-cubes" aria-hidden="true"></i>{content.access.links.perimeters}</a
				>
				<a class="btn preset-tonal-primary" href="/users"
					><i class="fa-solid fa-user" aria-hidden="true"></i>{content.access.links.users}</a
				>
				<a class="btn preset-tonal-primary" href="/user-groups"
					><i class="fa-solid fa-users" aria-hidden="true"></i>{content.access.links.groups}</a
				>
				<a class="btn preset-tonal-primary" href="/role-assignments"
					><i class="fa-solid fa-user-tag" aria-hidden="true"></i>{content.access.links
						.assignments}</a
				>
			</div>
		{/if}
	</section>

	<section
		id="roles"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-user-shield text-xl text-blue-600" aria-hidden="true"></i>
			<div>
				<h2 class="text-xl font-bold">{content.roles.title}</h2>
				<p class="text-sm text-surface-600-400">{content.roles.subtitle}</p>
			</div>
		</header>

		<div class="mt-5 overflow-x-auto">
			<table class="w-full min-w-[900px] border-collapse text-left text-sm">
				<thead class="bg-surface-100-900">
					<tr>
						{#each content.roles.headers as header}
							<th class="border border-surface-300-700 px-3 py-2">{header}</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each content.roles.items as role, index}
						<tr class:bg-surface-100-900={index % 2 === 1}>
							<td class="border border-surface-300-700 px-3 py-2">
								<div class="font-semibold">{role.name}</div>
								<code class="text-xs text-surface-500">{documentationRoleCodes[index]}</code>
							</td>
							<td class="border border-surface-300-700 px-3 py-2 leading-5">{role.purpose}</td>
							<td class="border border-surface-300-700 px-3 py-2 leading-5">{role.use}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<div
			class="mt-5 border-l-4 border-amber-500 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950 dark:bg-amber-950 dark:text-amber-100"
		>
			<strong>{data.locale === 'fr' ? 'Important :' : 'Important:'}</strong>
			{content.roles.important}
		</div>
	</section>

	<section
		id="validation"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-clipboard-check text-xl text-blue-600" aria-hidden="true"></i>
			<div>
				<h2 class="text-xl font-bold">{content.validation.title}</h2>
				<p class="text-sm text-surface-600-400">{content.validation.subtitle}</p>
			</div>
		</header>

		<div class="mt-5 divide-y divide-surface-200-800 border-y border-surface-200-800">
			{#each content.validation.flows as flow}
				<div class="grid gap-3 py-4 lg:grid-cols-[220px_1fr]">
					<h3 class="font-semibold text-blue-700 dark:text-blue-300">{flow.title}</h3>
					<p class="text-sm leading-6 text-surface-600-400">{flow.text}</p>
				</div>
			{/each}
		</div>

		<div class="mt-6 grid gap-6 xl:grid-cols-2">
			<div>
				<h3 class="font-semibold">{content.validation.cycleTitle}</h3>
				<ol class="mt-3 space-y-3 text-sm">
					{#each content.validation.steps as step, index}
						<li class="flex gap-3">
							<span
								class="flex size-6 shrink-0 items-center justify-center bg-blue-600 text-xs font-bold text-white"
								>{index + 1}</span
							>
							<span>{step}</span>
						</li>
					{/each}
				</ol>
			</div>
			<div>
				<h3 class="font-semibold">{content.validation.objectsTitle}</h3>
				<div class="mt-3 grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
					{#each content.validation.objects as item}
						<div class="flex items-center gap-2 border-b border-surface-200-800 py-2 text-sm">
							<i class="fa-solid fa-check text-emerald-600" aria-hidden="true"></i>
							<span>{item}</span>
						</div>
					{/each}
				</div>
			</div>
		</div>
		<p class="mt-5 text-xs leading-5 text-surface-500">{content.validation.lockNote}</p>
	</section>

	<section
		id="audit"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-certificate text-xl text-blue-600" aria-hidden="true"></i>
			<h2 class="text-xl font-bold">{content.audit.title}</h2>
		</header>
		<div class="mt-5 grid gap-6 lg:grid-cols-[1fr_300px]">
			<ol class="space-y-4 text-sm leading-6">
				{#each content.audit.steps as step, index}
					<li><strong>{index + 1}. {step[0]}:</strong> {step[1]}</li>
				{/each}
			</ol>
			<aside
				class="border-l-4 border-cyan-500 bg-cyan-50 px-4 py-3 text-sm leading-6 text-cyan-950 dark:bg-cyan-950 dark:text-cyan-100"
			>
				<strong>{content.audit.statusTitle}</strong><br />
				{content.audit.statusFlow}<br />
				{content.audit.statusNote}
			</aside>
		</div>
	</section>

	<section
		id="third-party"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-building-shield text-xl text-blue-600" aria-hidden="true"></i>
			<h2 class="text-xl font-bold">{content.thirdParty.title}</h2>
		</header>
		<div class="mt-5 overflow-x-auto">
			<table class="w-full min-w-[900px] border-collapse text-left text-sm">
				<thead class="bg-surface-100-900">
					<tr>
						{#each content.thirdParty.headers as header}
							<th class="border border-surface-300-700 px-3 py-2">{header}</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each content.thirdParty.rows as row, index}
						<tr class={index % 2 === 1 ? 'bg-surface-100-900/50' : ''}>
							{#each row as cell}
								<td class="border border-surface-300-700 px-3 py-2">{cell}</td>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p class="mt-4 text-sm leading-6 text-surface-600-400">{content.thirdParty.note}</p>
	</section>

	<section
		id="contract"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-file-contract text-xl text-blue-600" aria-hidden="true"></i>
			<h2 class="text-xl font-bold">{content.contract.title}</h2>
		</header>
		<div class="mt-5 grid gap-5 md:grid-cols-4">
			{#each content.contract.steps as step, index}
				<div class="border-t-2 border-blue-600 pt-3 text-sm">
					<strong>{index + 1}. {step[0]}</strong>
					<p class="mt-1 text-surface-600-400">{step[1]}</p>
				</div>
			{/each}
		</div>
		<div
			class="mt-6 border-l-4 border-emerald-500 bg-emerald-50 px-4 py-3 text-sm leading-6 text-emerald-950 dark:bg-emerald-950 dark:text-emerald-100"
		>
			{content.contract.note}
		</div>
	</section>

	<section
		id="diagnostics"
		class="scroll-mt-28 border border-surface-300-700 bg-surface-50-950 px-6 py-6 shadow-sm"
	>
		<header class="flex items-center gap-3">
			<i class="fa-solid fa-screwdriver-wrench text-xl text-blue-600" aria-hidden="true"></i>
			<h2 class="text-xl font-bold">{content.diagnostics.title}</h2>
		</header>
		<div class="mt-5 overflow-x-auto">
			<table class="w-full min-w-[760px] border-collapse text-left text-sm">
				<thead class="bg-surface-100-900">
					<tr>
						{#each content.diagnostics.headers as header}
							<th class="border border-surface-300-700 px-3 py-2">{header}</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each content.diagnostics.items as item, index}
						<tr class={index % 2 === 1 ? 'bg-surface-100-900/50' : ''}>
							<td class="border border-surface-300-700 px-3 py-2 font-medium">{item[0]}</td>
							<td class="border border-surface-300-700 px-3 py-2 leading-5">{item[1]}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<div class="mt-6 grid gap-4 lg:grid-cols-2">
			<div>
				<h3 class="font-semibold">{content.diagnostics.checklistTitle}</h3>
				<ul class="mt-2 space-y-2 text-sm text-surface-600-400">
					{#each content.diagnostics.checklist as item}
						<li>
							<i class="fa-solid fa-check mr-2 text-emerald-600" aria-hidden="true"></i>{item}
						</li>
					{/each}
				</ul>
			</div>
			<div>
				<h3 class="font-semibold">{content.diagnostics.leastPrivilegeTitle}</h3>
				<p class="mt-2 text-sm leading-6 text-surface-600-400">
					{content.diagnostics.leastPrivilege}
				</p>
			</div>
		</div>
	</section>
</div>
