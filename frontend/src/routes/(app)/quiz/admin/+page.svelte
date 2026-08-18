<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import PromptConfirmModal from '$lib/components/Modals/PromptConfirmModal.svelte';
	import { getModalStore, type ModalStore } from '$lib/components/Modals/stores';
	import { readQuizApiError, type QuizDefinition } from '$lib/utils/quiz';
	import { m } from '$paraglide/messages';

	let { data } = $props();
	const modalStore: ModalStore = getModalStore();
	let quizzes = $derived<QuizDefinition[]>(data.quizzes);
	let creating = $derived(data.createMode);
	let busy = $state(false);
	let errorMessage = $state('');
	let draft = $state({
		title: '',
		description: '',
		version: '1.0',
		passing_score: '80',
		success_message: m.quizDefaultSuccessMessage(),
		failure_message: m.quizDefaultFailureMessage()
	});

	function statusLabel(status?: string) {
		if (status === 'published') return m.quizStatusPublished();
		if (status === 'archived') return m.quizStatusArchived();
		return m.quizStatusDraft();
	}

	function statusClasses(status?: string) {
		if (status === 'published') return 'bg-success-100-900 text-success-700-300';
		if (status === 'archived') return 'bg-surface-200-800 text-surface-700-300';
		return 'bg-warning-100-900 text-warning-700-300';
	}

	async function refresh() {
		await invalidateAll();
	}

	async function createQuiz() {
		busy = true;
		errorMessage = '';
		const response = await fetch('/quiz/api/admin/quizzes', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				...draft,
				passing_score: draft.passing_score === '' ? null : draft.passing_score
			})
		});
		if (response.ok) {
			const quiz = await response.json();
			await goto(`/quiz/admin/${quiz.id}`);
		} else {
			errorMessage = await readQuizApiError(response);
		}
		busy = false;
	}

	async function runAction(quiz: QuizDefinition, action: 'publish' | 'archive' | 'clone') {
		busy = true;
		errorMessage = '';
		const response = await fetch(`/quiz/api/admin/quizzes/${quiz.id}/${action}`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: '{}'
		});
		if (response.ok) {
			if (action === 'clone') {
				const cloned = await response.json();
				await goto(`/quiz/admin/${cloned.id}`);
			} else await refresh();
		} else errorMessage = await readQuizApiError(response);
		busy = false;
	}

	function confirmAction(quiz: QuizDefinition, action: 'publish' | 'archive') {
		modalStore.trigger({
			type: 'component',
			title: action === 'publish' ? m.quizPublish() : m.quizArchive(),
			body: action === 'publish' ? m.quizPublishConfirm() : m.quizArchiveConfirm(),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: async (confirmed: boolean) => {
				if (confirmed) await runAction(quiz, action);
			}
		});
	}

	function confirmDelete(quiz: QuizDefinition) {
		modalStore.trigger({
			type: 'component',
			title: m.quizDelete(),
			body: m.quizDeleteConfirm(),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: async (confirmed: boolean) => {
				if (!confirmed) return;
				const response = await fetch(`/quiz/api/admin/quizzes/${quiz.id}`, { method: 'DELETE' });
				if (response.ok) await refresh();
				else errorMessage = await readQuizApiError(response);
			}
		});
	}
</script>

<div class="mx-auto w-full max-w-7xl space-y-4 p-4 md:p-6">
	<header
		class="flex flex-wrap items-start justify-between gap-3 border-b border-surface-300-700 pb-4"
	>
		<div>
			<h1 class="text-2xl font-bold text-primary-700-300">{m.quizAdministration()}</h1>
			<p class="mt-1 text-sm text-surface-600-400">{m.quizCreateDescription()}</p>
		</div>
		<div class="flex gap-2">
			<button class="btn preset-tonal-surface" onclick={() => goto('/quiz')}>
				<i class="fa-solid fa-arrow-left"></i>
				{m.quizBackToQuiz()}
			</button>
			<!-- The global results button is hidden because results are opened from each quiz row. -->
			<!-- <button class="btn preset-tonal-primary" onclick={() => goto('/quiz/admin/results')}>
				<i class="fa-solid fa-chart-column"></i>
				{m.quizResults()}
			</button> -->
			{#if !creating}
				<button class="btn preset-filled-primary" onclick={() => goto('/quiz/admin?create=true')}>
					<i class="fa-solid fa-plus"></i>
					{m.quizCreate()}
				</button>
			{/if}
		</div>
	</header>

	{#if errorMessage}
		<div
			class="rounded-base border border-error-300 bg-error-50-950 p-3 text-error-700-300"
			role="alert"
		>
			{errorMessage}
		</div>
	{/if}

	{#if creating}
		<section class="border border-surface-300-700 bg-surface-50-950 p-5 shadow-sm">
			<h2 class="text-lg font-semibold">{m.quizCreate()}</h2>
			<div class="mt-4 grid gap-4 md:grid-cols-2">
				<label class="label">
					<span>{m.quizTitle()} *</span>
					<input class="input" bind:value={draft.title} maxlength="200" />
				</label>
				<label class="label">
					<span>{m.version()} *</span>
					<input class="input" bind:value={draft.version} maxlength="32" />
				</label>
				<label class="label md:col-span-2">
					<span>{m.description()}</span>
					<textarea class="textarea" rows="3" bind:value={draft.description}></textarea>
				</label>
				<label class="label">
					<span>{m.quizPassingScore()}</span>
					<input
						class="input"
						type="number"
						min="0"
						max="100"
						step="0.01"
						bind:value={draft.passing_score}
					/>
				</label>
			</div>
			<div class="mt-4 flex justify-end gap-2">
				<button class="btn preset-tonal-surface" onclick={() => goto('/quiz/admin')}
					>{m.cancel()}</button
				>
				<button
					class="btn preset-filled-primary"
					disabled={busy || !draft.title || !draft.version}
					onclick={createQuiz}
				>
					<i class="fa-solid fa-check"></i>
					{m.create()}
				</button>
			</div>
		</section>
	{/if}

	{#if !creating}
		<section class="overflow-x-auto border border-surface-300-700 bg-surface-50-950 shadow-sm">
			<table class="table min-w-[900px]">
				<thead>
					<tr>
						<th>{m.quizTitle()}</th>
						<th>{m.version()}</th>
						<th>{m.status()}</th>
						<th>{m.quizQuestions()}</th>
						<th>{m.quizAttempts()}</th>
						<th>{m.updatedAt()}</th>
						<th class="w-64 text-right">{m.actions()}</th>
					</tr>
				</thead>
				<tbody>
					{#each quizzes as quiz}
						<tr>
							<td>
								<button
									class="font-semibold text-primary-700-300 hover:underline"
									onclick={() => goto(`/quiz/admin/${quiz.id}`)}
								>
									{quiz.title}
								</button>
							</td>
							<td>{quiz.version}</td>
							<td
								><span class="rounded px-2 py-1 text-xs font-semibold {statusClasses(quiz.status)}"
									>{statusLabel(quiz.status)}</span
								></td
							>
							<td>{quiz.question_count}</td>
							<td>{quiz.attempt_count ?? 0}</td>
							<td
								>{quiz.updated_at
									? new Date(quiz.updated_at).toLocaleString(data.locale)
									: '--'}</td
							>
							<td>
								<div class="flex justify-end gap-1">
									<button
										class="btn-icon preset-tonal-primary"
										title={m.quizResults()}
										onclick={() => goto(`/quiz/admin/results?quiz=${quiz.id}`)}
										><i class="fa-solid fa-chart-column"></i></button
									>
									<button
										class="btn-icon preset-tonal-surface"
										title={m.quizEdit()}
										onclick={() => goto(`/quiz/admin/${quiz.id}`)}
										><i class="fa-solid fa-pen"></i></button
									>
									{#if quiz.status === 'draft'}
										<button
											class="btn-icon preset-tonal-success"
											title={m.quizPublish()}
											disabled={busy}
											onclick={() => confirmAction(quiz, 'publish')}
											><i class="fa-solid fa-upload"></i></button
										>
										<button
											class="btn-icon preset-tonal-error"
											title={m.quizDelete()}
											disabled={busy}
											onclick={() => confirmDelete(quiz)}><i class="fa-solid fa-trash"></i></button
										>
									{:else}
										<button
											class="btn-icon preset-tonal-primary"
											title={m.quizCloneVersion()}
											disabled={busy}
											onclick={() => runAction(quiz, 'clone')}
											><i class="fa-solid fa-copy"></i></button
										>
										{#if quiz.status === 'published'}
											<button
												class="btn-icon preset-tonal-warning"
												title={m.quizArchive()}
												disabled={busy}
												onclick={() => confirmAction(quiz, 'archive')}
												><i class="fa-solid fa-box-archive"></i></button
											>
										{/if}
									{/if}
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
			{#if quizzes.length === 0}
				<p class="p-8 text-center text-surface-600-400">{m.quizNoQuestions()}</p>
			{/if}
		</section>
	{/if}
</div>
