<script lang="ts">
	import { goto } from '$app/navigation';
	import {
		formatQuizNumber,
		readQuizApiError,
		type QuizDefinition,
		type QuizQuestion
	} from '$lib/utils/quiz';
	import { m } from '$paraglide/messages';
	import { onMount } from 'svelte';

	type ParticipantRow = {
		user: {
			id: string;
			email: string;
			first_name: string;
			last_name: string;
			is_third_party: boolean;
			roles: string[];
		};
		status: 'not_started' | 'in_progress' | 'completed';
		attempt_id: string | null;
		started_at: string | null;
		last_saved_at: string | null;
		submitted_at: string | null;
		score: string | null;
		max_score: string | null;
		percentage: string | null;
		passed: boolean | null;
	};

	let { data } = $props();
	function initialQuizId() {
		return data.initialQuiz;
	}
	let quizId = $state(initialQuizId());
	let rows = $state<ParticipantRow[]>([]);
	let count = $state(0);
	let search = $state('');
	let statusFilter = $state('');
	let passedFilter = $state('');
	let minimumScore = $state('');
	let maximumScore = $state('');
	let ordering = $state('email');
	let limit = $state(10);
	let offset = $state(0);
	let busy = $state(false);
	let errorMessage = $state('');
	let detail = $state<any | null>(null);
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let participantRequestId = 0;

	const pageNumber = $derived(Math.floor(offset / limit) + 1);
	const pageCount = $derived(Math.max(1, Math.ceil(count / limit)));

	async function loadParticipants(reset = false) {
		const requestId = ++participantRequestId;
		if (!quizId) {
			rows = [];
			count = 0;
			return;
		}
		if (reset) offset = 0;
		busy = true;
		errorMessage = '';
		const params = new URLSearchParams({
			limit: String(limit),
			offset: String(offset),
			ordering
		});
		const normalizedSearch = search.trim();
		if (normalizedSearch) params.set('participant_search', normalizedSearch);
		if (statusFilter) params.set('status', statusFilter);
		if (passedFilter) params.set('passed', passedFilter);
		if (minimumScore) params.set('score_min', minimumScore);
		if (maximumScore) params.set('score_max', maximumScore);
		try {
			const response = await fetch(
				`/quiz/api/admin/quizzes/${quizId}/participants?${params.toString()}`
			);
			if (requestId !== participantRequestId) return;
			if (response.ok) {
				const payload = await response.json();
				rows = payload.results;
				count = payload.count;
			} else errorMessage = await readQuizApiError(response);
		} finally {
			if (requestId === participantRequestId) busy = false;
		}
	}

	function scheduleParticipantLoad() {
		if (searchTimer) clearTimeout(searchTimer);
		searchTimer = setTimeout(() => loadParticipants(true), 350);
	}

	function updateSearch(searchValue: string) {
		search = searchValue;
		scheduleParticipantLoad();
	}

	function statusLabel(status: ParticipantRow['status']) {
		if (status === 'completed') return m.quizCompleted();
		if (status === 'in_progress') return m.quizInProgress();
		return m.quizNotStarted();
	}

	function statusClasses(status: ParticipantRow['status']) {
		if (status === 'completed') return 'bg-success-100-900 text-success-700-300';
		if (status === 'in_progress') return 'bg-warning-100-900 text-warning-700-300';
		return 'bg-surface-200-800 text-surface-700-300';
	}

	function displayDate(value: string | null) {
		return value ? new Date(value).toLocaleString(data.locale) : '--';
	}

	async function openDetails(row: ParticipantRow) {
		if (!row.attempt_id) {
			detail = { participant: row, noAttempt: true };
			return;
		}
		busy = true;
		const response = await fetch(`/quiz/api/admin/attempts/${row.attempt_id}`);
		if (response.ok) detail = await response.json();
		else errorMessage = await readQuizApiError(response);
		busy = false;
	}

	async function exportResults() {
		if (!quizId) return;
		const params = new URLSearchParams({ ordering });
		const normalizedSearch = search.trim();
		if (normalizedSearch) params.set('participant_search', normalizedSearch);
		if (statusFilter) params.set('status', statusFilter);
		if (passedFilter) params.set('passed', passedFilter);
		if (minimumScore) params.set('score_min', minimumScore);
		if (maximumScore) params.set('score_max', maximumScore);
		const response = await fetch(`/quiz/api/admin/quizzes/${quizId}/export-results?${params}`);
		if (!response.ok) {
			errorMessage = await readQuizApiError(response);
			return;
		}
		const blob = await response.blob();
		const url = URL.createObjectURL(blob);
		const anchor = document.createElement('a');
		anchor.href = url;
		anchor.download = `quiz-results.xlsx`;
		anchor.click();
		URL.revokeObjectURL(url);
	}

	function selectedText(question: QuizQuestion) {
		if (question.choices.some((choice) => choice.is_selected !== undefined)) {
			return (
				question.choices
					.filter((choice) => choice.is_selected)
					.map((choice) => choice.text)
					.join(', ') || '--'
			);
		}
		const selected = new Set(question.selected_choices ?? []);
		return (
			question.choices
				.filter((choice) => selected.has(choice.id))
				.map((choice) => choice.text)
				.join(', ') || '--'
		);
	}

	function correctText(question: QuizQuestion) {
		return (
			question.choices
				.filter((choice) => choice.is_correct)
				.map((choice) => choice.text)
				.join(', ') || '--'
		);
	}

	onMount(() => loadParticipants(true));
</script>

<div class="mx-auto w-full max-w-7xl space-y-4 p-4 md:p-6">
	<header
		class="flex flex-wrap items-start justify-between gap-3 border-b border-surface-300-700 pb-4"
	>
		<div>
			<button
				class="mb-2 text-sm text-primary-700-300 hover:underline"
				onclick={() => goto('/quiz/admin')}
				><i class="fa-solid fa-arrow-left"></i> {m.quizAdministration()}</button
			>
			<h1 class="text-2xl font-bold text-primary-700-300">{m.quizResults()}</h1>
			<p class="mt-1 text-sm text-surface-600-400">{m.quizResultsTracking()}</p>
		</div>
		<button class="btn preset-filled-primary" disabled={!quizId} onclick={exportResults}
			><i class="fa-solid fa-file-excel"></i> {m.quizExportResults()}</button
		>
	</header>

	{#if errorMessage}<div
			class="rounded-base border border-error-300 bg-error-50-950 p-3 text-error-700-300"
			role="alert"
		>
			{errorMessage}
		</div>{/if}

	<section class="border border-surface-300-700 bg-surface-50-950 shadow-sm">
		<div class="border-b border-surface-300-700 p-4">
			<label class="label mx-auto block w-full max-w-2xl">
				<span class="sr-only">{m.search()}</span>
				<span class="relative block">
					<i
						class="fa-solid fa-magnifying-glass pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-surface-500"
					></i>
					<input
						class="input w-full pl-10"
						placeholder={m.quizSearchParticipants()}
						value={search}
						oninput={(event) => updateSearch(event.currentTarget.value)}
					/>
				</span>
			</label>

			<div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
				<label class="label flex h-full flex-col"
					><span>{m.quizSelectVersion()}</span><select
						class="select mt-auto w-full"
						bind:value={quizId}
						onchange={() => loadParticipants(true)}
						>{#each data.quizzes as quiz}<option value={quiz.id}
								>{quiz.title} ({quiz.version})</option
							>{/each}</select
					></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.status()}</span><select
						class="select mt-auto w-full"
						bind:value={statusFilter}
						onchange={() => loadParticipants(true)}
						><option value="">{m.quizAllStatuses()}</option><option value="not_started"
							>{m.quizNotStarted()}</option
						><option value="in_progress">{m.quizInProgress()}</option><option value="completed"
							>{m.quizCompleted()}</option
						></select
					></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.quizResults()}</span><select
						class="select mt-auto w-full"
						bind:value={passedFilter}
						onchange={() => loadParticipants(true)}
						><option value="">{m.quizAllOutcomes()}</option><option value="true"
							>{m.quizPassedOnly()}</option
						><option value="false">{m.quizFailedOnly()}</option></select
					></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.quizMinimumScore()}</span><input
						class="input mt-auto w-full"
						type="number"
						min="0"
						max="100"
						step="0.01"
						bind:value={minimumScore}
						oninput={scheduleParticipantLoad}
					/></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.quizMaximumScore()}</span><input
						class="input mt-auto w-full"
						type="number"
						min="0"
						max="100"
						step="0.01"
						bind:value={maximumScore}
						oninput={scheduleParticipantLoad}
					/></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.quizSortBy()}</span><select
						class="select mt-auto w-full"
						bind:value={ordering}
						onchange={() => loadParticipants(true)}
						><option value="email">{m.quizParticipant()}</option><option value="status"
							>{m.status()}</option
						><option value="-percentage">{m.quizScore()}</option><option value="-submitted_at"
							>{m.quizSubmittedAt()}</option
						></select
					></label
				>
				<label class="label flex h-full flex-col"
					><span>{m.show()}</span><select
						class="select mt-auto w-full"
						bind:value={limit}
						onchange={() => loadParticipants(true)}
						><option value={10}>10</option><option value={25}>25</option><option value={50}
							>50</option
						></select
					></label
				>
			</div>
		</div>

		<div class="overflow-x-auto">
			<table class="table min-w-[1200px]">
				<thead
					><tr
						><th>{m.quizParticipant()}</th>
						<!-- Roles are intentionally hidden from the quiz results table. -->
						<!-- <th>{m.quizRoles()}</th> -->
						<th>{m.quizThirdParty()}</th><th>{m.status()}</th><th>{m.quizStartedAt()}</th><th
							>{m.quizLastActivity()}</th
						><th>{m.quizSubmittedAt()}</th><th>{m.quizScore()}</th><th>{m.quizResults()}</th><th
							class="text-right">{m.actions()}</th
						></tr
					></thead
				>
				<tbody>
					{#each rows as row}
						<tr>
							<td
								><strong>{row.user.email}</strong
								>{#if row.user.first_name || row.user.last_name}<div
										class="text-xs text-surface-600-400"
									>
										{row.user.first_name}
										{row.user.last_name}
									</div>{/if}</td
							>
							<!-- <td>{row.user.roles.join(', ') || '--'}</td> -->
							<td>{row.user.is_third_party ? m.yes() : m.no()}</td>
							<td
								><span class="rounded px-2 py-1 text-xs font-semibold {statusClasses(row.status)}"
									>{statusLabel(row.status)}</span
								></td
							>
							<td>{displayDate(row.started_at)}</td><td>{displayDate(row.last_saved_at)}</td><td
								>{displayDate(row.submitted_at)}</td
							>
							<td>
								{row.score ?? '--'}{#if row.max_score}
									/ {row.max_score}{/if}
								{#if row.percentage !== null}<div class="text-xs text-surface-600-400">
										{formatQuizNumber(row.percentage, data.locale)}%
									</div>{/if}
							</td>
							<td
								>{#if row.passed === true}<span class="text-success-600"
										><i class="fa-solid fa-check"></i> {m.quizPassed()}</span
									>{:else if row.passed === false}<span class="text-error-600"
										><i class="fa-solid fa-xmark"></i> {m.quizFailed()}</span
									>{:else}--{/if}</td
							>
							<td class="text-right"
								><button
									class="btn-icon preset-tonal-primary"
									title={m.quizViewAnswers()}
									onclick={() => openDetails(row)}><i class="fa-solid fa-eye"></i></button
								></td
							>
						</tr>
					{/each}
				</tbody>
			</table>
			{#if !busy && rows.length === 0}<p class="p-8 text-center text-surface-600-400">
					{m.quizEmptyResults()}
				</p>{/if}
		</div>
		<footer
			class="flex flex-wrap items-center justify-between gap-3 border-t border-surface-300-700 p-3"
		>
			<span class="text-sm">{m.showingCount({ count })}</span>
			<div class="flex items-center border border-surface-300-700">
				<button
					class="btn rounded-none"
					title={m.previous()}
					disabled={offset === 0 || busy}
					onclick={() => {
						offset = Math.max(0, offset - limit);
						loadParticipants();
					}}><i class="fa-solid fa-chevron-left"></i></button
				>
				<span class="border-x border-surface-300-700 px-4 py-2 text-sm"
					>{pageNumber} / {pageCount}</span
				>
				<button
					class="btn rounded-none"
					title={m.next()}
					disabled={offset + limit >= count || busy}
					onclick={() => {
						offset += limit;
						loadParticipants();
					}}><i class="fa-solid fa-chevron-right"></i></button
				>
			</div>
		</footer>
	</section>
</div>

{#if detail}
	<div
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
		role="presentation"
		onclick={(event) => event.currentTarget === event.target && (detail = null)}
	>
		<div
			class="max-h-[90vh] w-full max-w-3xl overflow-y-auto bg-surface-50-950 p-5 shadow-xl"
			role="dialog"
			aria-modal="true"
			aria-label={m.quizViewAnswers()}
		>
			<div class="flex items-start justify-between gap-3 border-b border-surface-300-700 pb-4">
				<div>
					<h2 class="text-xl font-bold">{detail.user?.email ?? detail.participant?.user.email}</h2>
					{#if detail.quiz}<p class="text-sm text-surface-600-400">
							{detail.quiz.title} ({detail.quiz.version})
						</p>{/if}
				</div>
				<button
					class="btn-icon preset-tonal-surface"
					title={m.close()}
					onclick={() => (detail = null)}><i class="fa-solid fa-xmark"></i></button
				>
			</div>
			{#if detail.noAttempt}<p class="py-10 text-center text-surface-600-400">
					{m.quizNoAttemptDetails()}
				</p>{:else if detail.answers?.length}
				<div class="mt-4 space-y-4">
					{#each detail.answers as question, index}
						<article
							class="border-l-4 {question.is_correct === false
								? 'border-error-500'
								: question.is_correct === true
									? 'border-success-500'
									: 'border-primary-500'} bg-surface-100-900 p-4"
						>
							<h3 class="font-semibold">{index + 1}. {question.text}</h3>
							<p class="mt-2 text-sm">
								<strong>{m.quizChoices()}:</strong>
								{selectedText(question)}
							</p>
							<p class="mt-1 text-sm">
								<strong>{m.quizCorrectAnswers()}:</strong>
								{correctText(question)}
							</p>
							<p class="mt-1 text-sm">
								<strong>{m.quizPoints()}:</strong>
								{formatQuizNumber(question.awarded_points ?? '0', data.locale)} / {formatQuizNumber(
									question.points,
									data.locale
								)}
							</p>
							{#if question.explanation}<p class="mt-2 text-sm text-surface-600-400">
									<strong>{m.quizExplanation()}:</strong>
									{question.explanation}
								</p>{/if}
						</article>
					{/each}
				</div>
			{:else}<p class="py-10 text-center text-surface-600-400">{m.quizNoResultsYet()}</p>{/if}
		</div>
	</div>
{/if}
