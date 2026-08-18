<script lang="ts">
	import { goto } from '$app/navigation';
	import PromptConfirmModal from '$lib/components/Modals/PromptConfirmModal.svelte';
	import { getModalStore, type ModalStore } from '$lib/components/Modals/stores';
	import {
		answersByQuestion,
		formatQuizNumber,
		readQuizApiError,
		type QuizAttempt,
		type QuizDefinition,
		type ParticipantQuizEntry,
		type QuizQuestion,
		type QuizResult
	} from '$lib/utils/quiz';
	import { m } from '$paraglide/messages';

	let { data } = $props();
	const modalStore: ModalStore = getModalStore();

	function initialQuizData() {
		return data.quizData;
	}
	const initial = initialQuizData();
	let quiz = $state<QuizDefinition | null>(initial.quiz);
	let attempt = $state<QuizAttempt | null>(initial.attempt);
	let result = $state<QuizResult | null>(initial.result ?? null);
	let answers = $state<Record<string, string[]>>(answersByQuestion(initial.attempt));
	let currentIndex = $state(0);
	let busy = $state(false);
	let feedback = $state('');
	let errorMessage = $state(initial.loadError ? m.quizLoadError() : '');
	const quizList = $derived(data.quizList as ParticipantQuizEntry[]);

	const answeredCount = $derived(
		Object.values(answers).filter((selected) => selected.length > 0).length
	);
	const progress = $derived(
		quiz?.questions.length ? Math.round((answeredCount / quiz.questions.length) * 100) : 0
	);
	const currentQuestion = $derived(quiz?.questions[currentIndex] ?? null);
	const correctAnswerCount = $derived(
		result?.result.questions.filter((question) => question.is_correct).length ?? 0
	);

	function answerPayload() {
		return Object.entries(answers).map(([question, selected_choices]) => ({
			question,
			selected_choices
		}));
	}

	function selectChoice(question: QuizQuestion, choiceId: string) {
		if (question.question_type === 'single') {
			answers = { ...answers, [question.id]: [choiceId] };
			return;
		}
		const selected = new Set(answers[question.id] ?? []);
		if (selected.has(choiceId)) selected.delete(choiceId);
		else selected.add(choiceId);
		answers = { ...answers, [question.id]: [...selected] };
	}

	async function startQuiz() {
		if (!quiz) return;
		busy = true;
		errorMessage = '';
		const response = await fetch('/quiz/api/attempts/start', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ quiz: quiz.id })
		});
		if (response.ok) {
			attempt = await response.json();
			answers = answersByQuestion(attempt);
		} else {
			errorMessage = await readQuizApiError(response);
		}
		busy = false;
	}

	async function saveProgress(showFeedback = true) {
		if (!attempt) return false;
		busy = true;
		errorMessage = '';
		feedback = '';
		const response = await fetch(`/quiz/api/attempts/${attempt.id}/answers`, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ answers: answerPayload() })
		});
		if (!response.ok) {
			errorMessage = await readQuizApiError(response);
			busy = false;
			return false;
		}
		attempt = await response.json();
		if (showFeedback) feedback = m.quizSaved();
		busy = false;
		return true;
	}

	async function goNext() {
		if (!(await saveProgress(false))) return;
		if (quiz && currentIndex < quiz.questions.length - 1) currentIndex += 1;
	}

	function requestSubmission() {
		modalStore.trigger({
			type: 'component',
			title: m.quizSubmit(),
			body: m.quizSubmitConfirm(),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: async (confirmed: boolean) => {
				if (confirmed) await submitQuiz();
			}
		});
	}

	async function submitQuiz() {
		if (!attempt) return;
		busy = true;
		errorMessage = '';
		const response = await fetch(`/quiz/api/attempts/${attempt.id}/submit`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ answers: answerPayload() })
		});
		if (response.ok) {
			result = await response.json();
			attempt = { ...attempt, status: 'completed' };
		} else {
			errorMessage = await readQuizApiError(response);
		}
		busy = false;
	}

	function resultMessage() {
		if (!result) return '';
		if (result.passed === true)
			return result.result.quiz.success_message || m.quizDefaultSuccessMessage();
		if (result.passed === false)
			return result.result.quiz.failure_message || m.quizDefaultFailureMessage();
		return m.quizCompleted();
	}
</script>

<div class="mx-auto w-full max-w-6xl space-y-4 p-4 md:p-6">
	<header
		class="flex flex-wrap items-start justify-between gap-3 border-b border-surface-300-700 pb-4"
	>
		<div>
			<h1 class="text-2xl font-bold text-primary-700-300">{m.securityAwarenessQuiz()}</h1>
			<p class="mt-1 text-sm text-surface-600-400">{m.quizDescription()}</p>
		</div>
		<div class="flex gap-2">
			{#if data.selectedQuizId}
				<a class="btn preset-tonal-surface" href="/quiz" data-sveltekit-reload>
					<i class="fa-solid fa-arrow-left"></i>
					{m.quizBackToQuiz()}
				</a>
			{/if}
			{#if data.isAdmin}
				<!-- Results are accessed from the corresponding quiz in the administration page. -->
				<!-- <button class="btn preset-tonal-surface" onclick={() => goto('/quiz/admin/results')}>
					<i class="fa-solid fa-chart-column"></i>
					{m.quizResults()}
				</button> -->
				<button class="btn preset-filled-primary" onclick={() => goto('/quiz/admin')}>
					<i class="fa-solid fa-gear"></i>
					{m.quizManage()}
				</button>
			{/if}
		</div>
	</header>

	{#if errorMessage}
		<div
			class="rounded-base border border-error-300 bg-error-50-950 p-3 text-error-700-300"
			role="alert"
		>
			<i class="fa-solid fa-circle-exclamation mr-2"></i>{errorMessage}
		</div>
	{/if}

	{#if !data.selectedQuizId && quizList.length === 0}
		<section
			class="flex min-h-72 flex-col items-center justify-center border border-surface-300-700 bg-surface-50-950 p-8 text-center shadow-sm"
		>
			<i class="fa-solid fa-graduation-cap mb-4 text-4xl text-surface-400"></i>
			<h2 class="text-xl font-semibold">{m.quizNoActive()}</h2>
			<p class="mt-2 max-w-xl text-surface-600-400">{m.quizNoActiveDescription()}</p>
		</section>
	{:else if !data.selectedQuizId}
		<section class="overflow-hidden border border-surface-300-700 bg-surface-50-950 shadow-sm">
			<div class="border-b border-surface-300-700 px-5 py-4">
				<h2 class="text-lg font-semibold">{m.quiz()}</h2>
				<p class="mt-1 text-sm text-surface-600-400">{m.quizParticipantInstructions()}</p>
			</div>
			<div class="divide-y divide-surface-300-700">
				{#each quizList as entry}
					<article
						class="grid gap-4 px-5 py-5 transition-colors hover:bg-surface-100-900 md:grid-cols-[minmax(0,1fr)_auto] md:items-center"
					>
						<div class="min-w-0">
							<div class="flex flex-wrap items-center gap-2">
								<h3 class="text-lg font-semibold">{entry.quiz.title}</h3>
								<span class="badge preset-tonal-primary">
									{m.quizVersion({ version: entry.quiz.version })}
								</span>
								<span
									class="badge {entry.attempt?.status === 'completed'
										? entry.attempt.passed === false
											? 'preset-tonal-error'
											: 'preset-tonal-success'
										: entry.attempt?.status === 'in_progress'
											? 'preset-tonal-warning'
											: 'preset-tonal-surface'}"
								>
									{entry.attempt?.status === 'completed'
										? m.quizCompleted()
										: entry.attempt?.status === 'in_progress'
											? m.quizInProgress()
											: m.quizNotStarted()}
								</span>
							</div>
							{#if entry.quiz.description}
								<p class="mt-2 text-sm text-surface-600-400">{entry.quiz.description}</p>
							{/if}
							<div class="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-surface-600-400">
								<span>
									<i class="fa-regular fa-circle-question mr-1"></i>
									{entry.quiz.question_count}
									{m.quizQuestions().toLocaleLowerCase()}
								</span>
								{#if entry.attempt?.status === 'completed'}
									<span>
										<strong>{m.quizScore()}:</strong>
										{formatQuizNumber(entry.attempt.percentage, data.locale)}%
									</span>
								{:else if entry.attempt}
									<span>
										<strong>{m.quizLastActivity()}:</strong>
										{new Date(entry.attempt.last_saved_at).toLocaleString(data.locale)}
									</span>
								{/if}
							</div>
						</div>
						<a
							class="btn {entry.attempt?.status === 'completed'
								? 'preset-tonal-primary'
								: 'preset-filled-primary'} min-w-44"
							href={`/quiz?quiz=${entry.quiz.id}`}
							data-sveltekit-reload
						>
							<i
								class="fa-solid {entry.attempt?.status === 'completed'
									? 'fa-eye'
									: entry.attempt?.status === 'in_progress'
										? 'fa-arrow-right'
										: 'fa-play'}"
							></i>
							{entry.attempt?.status === 'completed'
								? m.quizViewAnswers()
								: entry.attempt?.status === 'in_progress'
									? m.quizResume()
									: m.quizStart()}
						</a>
					</article>
				{/each}
			</div>
		</section>
	{:else if !quiz}
		<section
			class="flex min-h-72 flex-col items-center justify-center border border-surface-300-700 bg-surface-50-950 p-8 text-center shadow-sm"
		>
			<i class="fa-solid fa-circle-exclamation mb-4 text-4xl text-error-500"></i>
			<h2 class="text-xl font-semibold">{m.quizLoadError()}</h2>
		</section>
	{:else if result}
		<section class="border border-surface-300-700 bg-surface-50-950 p-5 shadow-sm md:p-7">
			<div
				class="flex flex-wrap items-center justify-between gap-4 border-b border-surface-300-700 pb-5"
			>
				<div>
					<p class="text-sm text-surface-600-400">{m.quizVersion({ version: quiz.version })}</p>
					<h2 class="text-xl font-bold">{quiz.title}</h2>
					<p
						class="mt-2 font-medium {result.passed === false
							? 'text-error-600'
							: 'text-success-600'}"
					>
						{resultMessage()}
					</p>
				</div>
				<div class="min-w-40 text-right">
					<p class="text-sm text-surface-600-400">{m.quizScore()}</p>
					<p class="text-3xl font-bold text-primary-700-300">
						{formatQuizNumber(result.percentage, data.locale)}%
					</p>
					<p class="text-sm">
						{formatQuizNumber(result.score, data.locale)} / {formatQuizNumber(
							result.max_score,
							data.locale
						)}
					</p>
				</div>
			</div>
			<div class="mt-4 grid gap-3 text-sm sm:grid-cols-2">
				<p>
					<strong>{m.quizCorrectAnswers()}:</strong>
					{correctAnswerCount} / {result.result.questions.length}
				</p>
				<p class="sm:text-right">
					<strong>{m.quizSubmittedAt()}:</strong>
					{new Date(result.submitted_at).toLocaleString(data.locale)}
				</p>
			</div>

			<div class="mt-5 space-y-4">
				{#each result.result.questions as question, index}
					<article
						class="border-l-4 {question.is_correct
							? 'border-success-500'
							: 'border-error-500'} bg-surface-100-900 p-4"
					>
						<div class="flex items-start justify-between gap-3">
							<h3 class="font-semibold">{index + 1}. {question.text}</h3>
							<span
								class="whitespace-nowrap text-sm {question.is_correct
									? 'text-success-600'
									: 'text-error-600'}"
							>
								<i class="fa-solid {question.is_correct ? 'fa-check' : 'fa-xmark'}"></i>
								{question.is_correct ? m.quizAnswerCorrect() : m.quizAnswerIncorrect()}
							</span>
						</div>
						<ul class="mt-3 space-y-2">
							{#each question.choices as choice}
								<li class="flex items-center gap-2 text-sm">
									<i
										class="fa-solid {choice.is_correct
											? 'fa-circle-check text-success-600'
											: choice.is_selected
												? 'fa-circle-xmark text-error-600'
												: 'fa-circle text-surface-300'}"
									></i>
									<span class:font-semibold={choice.is_selected}>{choice.text}</span>
								</li>
							{/each}
						</ul>
						{#if question.explanation}
							<p class="mt-3 border-t border-surface-300-700 pt-3 text-sm text-surface-700-300">
								<strong>{m.quizExplanation()}:</strong>
								{question.explanation}
							</p>
						{/if}
					</article>
				{/each}
			</div>
		</section>
	{:else if !attempt}
		<section class="border border-surface-300-700 bg-surface-50-950 p-6 shadow-sm md:p-8">
			<div class="grid gap-6 md:grid-cols-[1fr_auto] md:items-center">
				<div>
					<p class="text-sm font-medium text-primary-700-300">
						{m.quizVersion({ version: quiz.version })}
					</p>
					<h2 class="mt-1 text-2xl font-bold">{quiz.title}</h2>
					{#if quiz.description}<p class="mt-3 max-w-3xl text-surface-700-300">
							{quiz.description}
						</p>{/if}
					<p class="mt-4 text-sm text-surface-600-400">{m.quizParticipantInstructions()}</p>
				</div>
				<button class="btn preset-filled-primary min-w-40" disabled={busy} onclick={startQuiz}>
					<i class="fa-solid fa-play"></i>
					{m.quizStart()}
				</button>
			</div>
		</section>
	{:else if currentQuestion}
		<section class="border border-surface-300-700 bg-surface-50-950 shadow-sm">
			<div class="border-b border-surface-300-700 p-4 md:p-5">
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div>
						<p class="text-sm text-surface-600-400">{m.quizVersion({ version: quiz.version })}</p>
						<h2 class="text-xl font-bold">{quiz.title}</h2>
					</div>
					<span class="text-sm font-medium"
						>{m.quizAnsweredCounter({
							answered: answeredCount,
							total: quiz.questions.length
						})}</span
					>
				</div>
				<div class="mt-4 h-2 overflow-hidden bg-surface-200-800" aria-label={`${progress}%`}>
					<div class="h-full bg-primary-600 transition-all" style={`width: ${progress}%`}></div>
				</div>
			</div>

			<div class="grid gap-0 lg:grid-cols-[180px_1fr]">
				<nav
					class="border-b border-surface-300-700 p-4 lg:border-r lg:border-b-0"
					aria-label={m.quizQuestions()}
				>
					<div class="grid grid-cols-6 gap-2 lg:grid-cols-4">
						{#each quiz.questions as question, index}
							<button
								class="aspect-square border text-sm font-semibold {index === currentIndex
									? 'border-primary-600 bg-primary-600 text-white'
									: answers[question.id]?.length
										? 'border-success-500 bg-success-50-950 text-success-700-300'
										: 'border-surface-300-700'}"
								title={m.quizQuestionCounter({ current: index + 1, total: quiz.questions.length })}
								onclick={() => (currentIndex = index)}
							>
								{index + 1}
							</button>
						{/each}
					</div>
				</nav>

				<div class="p-5 md:p-7">
					<p class="text-sm font-medium text-primary-700-300">
						{m.quizQuestionCounter({ current: currentIndex + 1, total: quiz.questions.length })}
					</p>
					<h3 class="mt-2 text-xl font-semibold">{currentQuestion.text}</h3>
					<p class="mt-1 text-sm text-surface-600-400">
						{currentQuestion.question_type === 'single'
							? m.quizSelectOne()
							: m.quizSelectMultiple()}
					</p>

					<div class="mt-5 space-y-3">
						{#each currentQuestion.choices as choice}
							<label
								class="flex cursor-pointer items-start gap-3 border border-surface-300-700 bg-surface-100-900 p-3 hover:border-primary-500"
							>
								<input
									type={currentQuestion.question_type === 'single' ? 'radio' : 'checkbox'}
									name={`question-${currentQuestion.id}`}
									checked={(answers[currentQuestion.id] ?? []).includes(choice.id)}
									onchange={() => selectChoice(currentQuestion, choice.id)}
								/>
								<span>{choice.text}</span>
							</label>
						{/each}
					</div>

					<div
						class="mt-7 flex flex-wrap items-center justify-between gap-3 border-t border-surface-300-700 pt-4"
					>
						<button
							class="btn preset-tonal-surface"
							disabled={currentIndex === 0 || busy}
							onclick={() => (currentIndex -= 1)}
						>
							<i class="fa-solid fa-arrow-left"></i>
							{m.quizPrevious()}
						</button>
						<div class="flex flex-wrap items-center gap-2">
							{#if feedback}<span class="text-sm text-success-600">{feedback}</span>{/if}
							<button
								class="btn preset-tonal-primary"
								disabled={busy}
								onclick={() => saveProgress(true)}
							>
								<i class="fa-solid fa-floppy-disk"></i>
								{busy ? m.quizSaving() : m.quizSave()}
							</button>
							{#if currentIndex < quiz.questions.length - 1}
								<button class="btn preset-filled-primary" disabled={busy} onclick={goNext}>
									{m.quizNext()} <i class="fa-solid fa-arrow-right"></i>
								</button>
							{:else}
								<button
									class="btn preset-filled-success"
									disabled={busy}
									onclick={requestSubmission}
								>
									<i class="fa-solid fa-check"></i>
									{m.quizSubmit()}
								</button>
							{/if}
						</div>
					</div>
				</div>
			</div>
		</section>
	{/if}
</div>
