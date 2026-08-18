<script lang="ts">
	import { goto } from '$app/navigation';
	import PromptConfirmModal from '$lib/components/Modals/PromptConfirmModal.svelte';
	import { getModalStore, type ModalStore } from '$lib/components/Modals/stores';
	import {
		createQuizAIDrafts,
		mergeQuizWithAIDrafts,
		readQuizApiError,
		validateQuizQuestionOptions,
		type QuizAIGenerationResponse,
		type QuizChoice,
		type QuizDefinition,
		type QuizQuestion
	} from '$lib/utils/quiz';
	import { m } from '$paraglide/messages';

	let { data } = $props();
	const modalStore: ModalStore = getModalStore();
	function initialQuiz() {
		return data.quiz as QuizDefinition;
	}
	const initial = initialQuiz();
	let quiz = $state<QuizDefinition>(initial);
	let preview = $state(false);
	let busy = $state(false);
	let feedback = $state('');
	let errorMessage = $state('');
	let showAIDialog = $state(false);
	let aiBusy = $state(false);
	let savingAllQuestions = $state(false);
	let aiHealthChecking = $state(false);
	let aiHealth = $state<{
		service_available: boolean;
		model_available: boolean;
		model: string;
		code: string;
	} | null>(null);
	let aiDialogError = $state('');
	let regeneratingQuestionId = $state<string | null>(null);
	let aiTopic = $state('');
	let aiDifficulty = $state<'easy' | 'medium' | 'hard'>('medium');
	let aiQuestionCount = $state(5);
	let aiQuestionType = $state<'single' | 'multiple' | 'mixed'>('single');

	const editable = $derived(Boolean(quiz.is_structurally_editable));
	const hasAIDrafts = $derived(quiz.questions.some((question) => question.is_ai_draft));
	const aiServiceReady = $derived(
		Boolean(aiHealth?.service_available && aiHealth?.model_available)
	);

	function localDate(value: string | null) {
		if (!value) return '';
		const date = new Date(value);
		const offset = date.getTimezoneOffset() * 60000;
		return new Date(date.getTime() - offset).toISOString().slice(0, 16);
	}

	let availableFrom = $state(localDate(initial.available_from));
	let availableUntil = $state(localDate(initial.available_until));
	let passingScore = $state(initial.passing_score ?? '');
	let successMessage = $state(initial.success_message || m.quizDefaultSuccessMessage());
	let failureMessage = $state(initial.failure_message || m.quizDefaultFailureMessage());

	async function api(path: string, options: RequestInit) {
		busy = true;
		feedback = '';
		errorMessage = '';
		const response = await fetch(`/quiz/api/${path}`, options);
		if (!response.ok) {
			errorMessage = await readQuizApiError(response);
			busy = false;
			return null;
		}
		busy = false;
		return response.status === 204 ? true : await response.json();
	}

	async function reloadQuiz() {
		const response = await fetch(`/quiz/api/admin/quizzes/${quiz.id}`);
		if (response.ok) {
			const serverQuiz = (await response.json()) as QuizDefinition;
			quiz = mergeQuizWithAIDrafts(serverQuiz, quiz);
		}
	}

	function aiErrorMessage(code: string, fallback = '') {
		if (code === 'model_unavailable')
			return m.quizAIModelUnavailable({ model: aiHealth?.model ?? '' });
		if (code === 'timeout') return m.quizAITimeout();
		if (
			[
				'invalid_response',
				'invalid_question_count',
				'invalid_question_type',
				'duplicate_questions',
				'invalid_json',
				'empty_response'
			].includes(code)
		)
			return m.quizAIInvalidResponse();
		if (code === 'service_unavailable') return m.quizAIServiceUnavailable();
		return fallback || m.quizAIServiceUnavailable();
	}

	async function checkAIHealth() {
		aiHealthChecking = true;
		aiDialogError = '';
		try {
			const response = await fetch('/quiz/api/admin/ai/health');
			if (!response.ok) {
				aiDialogError = await readQuizApiError(response);
				aiHealth = null;
				return;
			}
			aiHealth = await response.json();
			if (!aiHealth?.service_available || !aiHealth.model_available)
				aiDialogError = aiErrorMessage(aiHealth?.code ?? 'service_unavailable');
		} catch {
			aiHealth = null;
			aiDialogError = m.quizAIServiceUnavailable();
		} finally {
			aiHealthChecking = false;
		}
	}

	async function openAIDialog() {
		showAIDialog = true;
		await checkAIHealth();
	}

	async function requestAIQuestions(
		payload: {
			topic: string;
			difficulty: 'easy' | 'medium' | 'hard';
			number_of_questions: number;
			question_type: 'single' | 'multiple' | 'mixed';
			existing_questions: string[];
		},
		setDialogError: boolean
	) {
		try {
			const response = await fetch('/quiz/api/admin/ai/generate', {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify(payload)
			});
			if (!response.ok) {
				let code = '';
				let fallback = '';
				try {
					const body = await response.json();
					code = typeof body.code === 'string' ? body.code : '';
					fallback = typeof body.detail === 'string' ? body.detail : '';
				} catch {
					fallback = `${response.status} ${response.statusText}`;
				}
				const message = aiErrorMessage(code, fallback);
				if (setDialogError) aiDialogError = message;
				else errorMessage = message;
				return null;
			}
			return (await response.json()) as QuizAIGenerationResponse;
		} catch {
			const message = m.quizAIServiceUnavailable();
			if (setDialogError) aiDialogError = message;
			else errorMessage = message;
			return null;
		}
	}

	async function generateWithAI() {
		if (!aiTopic.trim() || aiBusy || !aiServiceReady) return;
		aiBusy = true;
		aiDialogError = '';
		const generated = await requestAIQuestions(
			{
				topic: aiTopic.trim(),
				difficulty: aiDifficulty,
				number_of_questions: aiQuestionCount,
				question_type: aiQuestionType,
				existing_questions: quiz.questions.map((question) => question.text)
			},
			true
		);
		if (generated) {
			const nextOrder = Math.max(-1, ...quiz.questions.map((question) => question.order)) + 1;
			const drafts = createQuizAIDrafts(generated, quiz.id, nextOrder);
			quiz = {
				...quiz,
				questions: [...quiz.questions, ...drafts],
				question_count: quiz.questions.length + drafts.length
			};
			feedback = m.quizAIGenerated({ count: drafts.length });
			showAIDialog = false;
		}
		aiBusy = false;
	}

	async function saveMetadata() {
		const updated = await api(`admin/quizzes/${quiz.id}`, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				title: quiz.title,
				description: quiz.description,
				version: quiz.version,
				passing_score: passingScore === '' ? null : passingScore,
				available_from: availableFrom ? new Date(availableFrom).toISOString() : null,
				available_until: availableUntil ? new Date(availableUntil).toISOString() : null,
				success_message: successMessage,
				failure_message: failureMessage
			})
		});
		if (updated) {
			quiz = mergeQuizWithAIDrafts(updated as QuizDefinition, quiz);
			feedback = m.quizSaved();
		}
	}

	async function addQuestion() {
		const nextOrder = Math.max(-1, ...quiz.questions.map((question) => question.order)) + 1;
		const question = (await api('admin/questions', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				quiz: quiz.id,
				text: m.quizQuestionText(),
				question_type: 'single',
				order: nextOrder,
				points: 1,
				explanation: ''
			})
		})) as QuizQuestion | null;
		if (!question) return;
		await api('admin/choices', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ question: question.id, text: 'A', order: 0, is_correct: true })
		});
		await api('admin/choices', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ question: question.id, text: 'B', order: 1, is_correct: false })
		});
		await reloadQuiz();
	}

	async function persistQuestion(question: QuizQuestion, reloadAfterSave = true) {
		const optionsError = questionOptionsError(question);
		if (optionsError) {
			errorMessage = optionsError;
			return false;
		}
		if (question.is_ai_draft) {
			const created = (await api(`admin/quizzes/${quiz.id}/save-draft-question`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({
					text: question.text,
					question_type: question.question_type,
					points: question.points,
					explanation: question.explanation,
					choices: question.choices.map((choice, order) => ({
						text: choice.text,
						is_correct: choice.is_correct,
						order
					}))
				})
			})) as QuizQuestion | null;
			if (!created) return false;
			quiz = {
				...quiz,
				questions: quiz.questions.map((item) => (item.id === question.id ? created : item))
			};
			return true;
		}
		const updated = await api(`admin/questions/${question.id}`, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				text: question.text,
				question_type: question.question_type,
				points: question.points,
				explanation: question.explanation
			})
		});
		if (!updated) return false;
		for (const choice of question.choices) {
			const saved = await api(`admin/choices/${choice.id}`, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ text: choice.text, is_correct: choice.is_correct })
			});
			if (!saved) return false;
		}
		if (reloadAfterSave) await reloadQuiz();
		return true;
	}

	async function saveQuestion(question: QuizQuestion) {
		if (await persistQuestion(question)) feedback = m.quizSaved();
	}

	async function saveAllQuestions() {
		if (busy || savingAllQuestions || quiz.questions.length === 0) return;

		const invalidQuestionIndex = quiz.questions.findIndex((question) =>
			Boolean(questionOptionsError(question))
		);
		if (invalidQuestionIndex !== -1) {
			const invalidQuestion = quiz.questions[invalidQuestionIndex];
			errorMessage = `${m.quizQuestionCounter({
				current: invalidQuestionIndex + 1,
				total: quiz.questions.length
			})}: ${questionOptionsError(invalidQuestion)}`;
			feedback = '';
			return;
		}

		savingAllQuestions = true;
		feedback = '';
		errorMessage = '';
		const questionsToSave = [...quiz.questions];
		try {
			for (const question of questionsToSave) {
				if (!(await persistQuestion(question, false))) return;
			}
			await reloadQuiz();
			feedback = m.quizAllQuestionsSaved({ count: questionsToSave.length });
		} finally {
			savingAllQuestions = false;
		}
	}

	async function addChoice(question: QuizQuestion) {
		const nextOrder = Math.max(-1, ...question.choices.map((choice) => choice.order)) + 1;
		if (question.is_ai_draft) {
			question.choices = [
				...question.choices,
				{
					id: `ai-choice-${globalThis.crypto.randomUUID()}`,
					text: `${m.quizChoices()} ${question.choices.length + 1}`,
					order: nextOrder,
					is_correct: false
				}
			];
			quiz = { ...quiz };
			return;
		}
		const created = await api('admin/choices', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				question: question.id,
				text: `${m.quizChoices()} ${question.choices.length + 1}`,
				order: nextOrder,
				is_correct: false
			})
		});
		if (created) await reloadQuiz();
	}

	function setCorrect(question: QuizQuestion, choice: QuizChoice, checked: boolean) {
		if (question.question_type === 'single' && checked) {
			for (const item of question.choices) item.is_correct = item.id === choice.id;
		} else choice.is_correct = checked;
		quiz = { ...quiz };
	}

	function setQuestionType(question: QuizQuestion, questionType: 'single' | 'multiple') {
		question.question_type = questionType;
		if (questionType === 'single') {
			const firstCorrect = question.choices.find((choice) => choice.is_correct)?.id;
			for (const choice of question.choices) choice.is_correct = choice.id === firstCorrect;
		}
		quiz = { ...quiz };
	}

	function questionOptionsError(question: QuizQuestion): string {
		switch (validateQuizQuestionOptions(question)) {
			case 'minimum_choices':
				return m.quizMinimumChoices();
			case 'empty_choice':
				return m.quizEmptyChoice();
			case 'duplicate_choices':
				return m.quizDuplicateChoices();
			case 'single_correct_choice':
				return m.quizSingleCorrectChoice();
			case 'multiple_correct_choices':
				return m.quizMultipleCorrectChoices();
			default:
				return '';
		}
	}

	async function moveQuestion(index: number, direction: -1 | 1) {
		if (hasAIDrafts) return;
		const target = index + direction;
		if (target < 0 || target >= quiz.questions.length) return;
		const ids = quiz.questions.map((question) => question.id);
		[ids[index], ids[target]] = [ids[target], ids[index]];
		const updated = await api(`admin/quizzes/${quiz.id}/reorder-questions`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ question_ids: ids })
		});
		if (updated) quiz = updated as QuizDefinition;
	}

	async function moveChoice(question: QuizQuestion, index: number, direction: -1 | 1) {
		const target = index + direction;
		if (target < 0 || target >= question.choices.length) return;
		if (question.is_ai_draft) {
			const choices = [...question.choices];
			[choices[index], choices[target]] = [choices[target], choices[index]];
			question.choices = choices.map((choice, order) => ({ ...choice, order }));
			quiz = { ...quiz };
			return;
		}
		const ids = question.choices.map((choice) => choice.id);
		[ids[index], ids[target]] = [ids[target], ids[index]];
		const updated = await api(`admin/questions/${question.id}/reorder-choices`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ choice_ids: ids })
		});
		if (updated) await reloadQuiz();
	}

	function confirmDelete(path: string, title: string) {
		modalStore.trigger({
			type: 'component',
			title,
			body: m.deleteModalMessage({ name: title }),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: async (confirmed: boolean) => {
				if (!confirmed) return;
				const deleted = await api(path, { method: 'DELETE' });
				if (deleted) await reloadQuiz();
			}
		});
	}

	function confirmDeleteQuestion(question: QuizQuestion) {
		if (!question.is_ai_draft) {
			confirmDelete(`admin/questions/${question.id}`, m.quizQuestionText());
			return;
		}
		modalStore.trigger({
			type: 'component',
			title: m.quizQuestionText(),
			body: m.deleteModalMessage({ name: m.quizQuestionText() }),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: (confirmed: boolean) => {
				if (!confirmed) return;
				const questions = quiz.questions.filter((item) => item.id !== question.id);
				quiz = { ...quiz, questions, question_count: questions.length };
			}
		});
	}

	function confirmClearQuestions() {
		modalStore.trigger({
			type: 'component',
			title: m.quizClearQuestions(),
			body: m.quizClearQuestionsConfirm(),
			component: { ref: PromptConfirmModal, props: { bodyComponent: undefined } },
			response: async (confirmed: boolean) => {
				if (!confirmed) return;
				const cleared = (await api(`admin/quizzes/${quiz.id}/clear-questions`, {
					method: 'DELETE'
				})) as QuizDefinition | null;
				if (!cleared) return;
				// Replace local state so unsaved AI drafts disappear with persisted questions.
				quiz = cleared;
				feedback = m.quizQuestionsCleared();
			}
		});
	}

	function confirmDeleteChoice(question: QuizQuestion, choice: QuizChoice) {
		if (!question.is_ai_draft) {
			confirmDelete(`admin/choices/${choice.id}`, m.quizChoices());
			return;
		}
		question.choices = question.choices
			.filter((item) => item.id !== choice.id)
			.map((item, order) => ({ ...item, order }));
		quiz = { ...quiz };
	}

	async function regenerateQuestion(question: QuizQuestion) {
		if (!question.is_ai_draft || !question.ai_generation || regeneratingQuestionId) return;
		regeneratingQuestionId = question.id;
		errorMessage = '';
		const generated = await requestAIQuestions(
			{
				topic: question.ai_generation.topic,
				difficulty: question.ai_generation.difficulty,
				number_of_questions: 1,
				question_type: question.question_type,
				existing_questions: quiz.questions.map((item) => item.text)
			},
			false
		);
		if (generated) {
			const [replacement] = createQuizAIDrafts(generated, quiz.id, question.order);
			quiz = {
				...quiz,
				questions: quiz.questions.map((item) => (item.id === question.id ? replacement : item))
			};
			feedback = m.quizAIRegenerated();
		}
		regeneratingQuestionId = null;
	}
</script>

<div class="mx-auto w-full max-w-6xl space-y-4 p-4 md:p-6">
	<header
		class="flex flex-wrap items-start justify-between gap-3 border-b border-surface-300-700 pb-4"
	>
		<div>
			<button
				class="mb-2 text-sm text-primary-700-300 hover:underline"
				onclick={() => goto('/quiz/admin')}
			>
				<i class="fa-solid fa-arrow-left"></i>
				{m.quizAdministration()}
			</button>
			<h1 class="text-2xl font-bold text-primary-700-300">{quiz.title}</h1>
			<p class="mt-1 text-sm text-surface-600-400">{m.quizVersion({ version: quiz.version })}</p>
		</div>
		<div class="flex gap-2">
			<button class="btn preset-tonal-surface" onclick={() => (preview = !preview)}>
				<i class="fa-solid fa-eye"></i>
				{preview ? m.quizEdit() : m.quizPreview()}
			</button>
			<button
				class="btn preset-tonal-primary"
				onclick={() => goto(`/quiz/admin/results?quiz=${quiz.id}`)}
			>
				<i class="fa-solid fa-chart-column"></i>
				{m.quizResults()}
			</button>
		</div>
	</header>

	{#if errorMessage}<div
			class="rounded-base border border-error-300 bg-error-50-950 p-3 text-error-700-300"
			role="alert"
		>
			{errorMessage}
		</div>{/if}
	{#if feedback}<div
			class="rounded-base border border-success-300 bg-success-50-950 p-3 text-success-700-300"
		>
			{feedback}
		</div>{/if}
	{#if !editable}
		<div class="rounded-base border border-warning-300 bg-warning-50-950 p-4 text-warning-800-200">
			<i class="fa-solid fa-lock mr-2"></i><strong>{m.quizLocked()}</strong>
			{m.quizCloneToEdit()}
		</div>
	{/if}

	{#if preview}
		<section class="border border-surface-300-700 bg-surface-50-950 p-5 shadow-sm">
			<h2 class="text-xl font-bold">{quiz.title}</h2>
			{#if quiz.description}<p class="mt-2 text-surface-600-400">{quiz.description}</p>{/if}
			<div class="mt-5 space-y-5">
				{#each quiz.questions as question, index}
					<article class="border-l-4 border-primary-500 bg-surface-100-900 p-4">
						<h3 class="font-semibold">{index + 1}. {question.text}</h3>
						<ul class="mt-3 space-y-2">
							{#each question.choices as choice}
								<li class="flex items-center gap-2 text-sm">
									<i
										class="fa-regular {question.question_type === 'single'
											? 'fa-circle'
											: 'fa-square'}"
									></i>{choice.text}
								</li>
							{/each}
						</ul>
					</article>
				{/each}
			</div>
		</section>
	{:else}
		<section class="border border-surface-300-700 bg-surface-50-950 p-5 shadow-sm">
			<h2 class="text-lg font-semibold">{m.quizMetadata()}</h2>
			<div class="mt-4 grid gap-4 md:grid-cols-2">
				<label class="label"
					><span>{m.quizTitle()} *</span><input
						class="input"
						bind:value={quiz.title}
						disabled={!editable}
					/></label
				>
				<label class="label"
					><span>{m.version()} *</span><input
						class="input"
						bind:value={quiz.version}
						disabled={!editable}
					/></label
				>
				<label class="label md:col-span-2"
					><span>{m.description()}</span><textarea
						class="textarea"
						rows="3"
						bind:value={quiz.description}
						disabled={!editable}
					></textarea></label
				>
				<label class="label"
					><span>{m.quizPassingScore()}</span><input
						class="input"
						type="number"
						min="0"
						max="100"
						step="0.01"
						bind:value={passingScore}
						disabled={!editable}
					/></label
				>
				<label class="label"
					><span>{m.quizAvailableFrom()}</span><input
						class="input"
						type="datetime-local"
						bind:value={availableFrom}
						disabled={!editable}
					/></label
				>
				<label class="label"
					><span>{m.quizAvailableUntil()}</span><input
						class="input"
						type="datetime-local"
						bind:value={availableUntil}
						disabled={!editable}
					/></label
				>
				<label class="label"
					><span>{m.quizSuccessMessage()}</span><textarea
						class="textarea"
						rows="2"
						bind:value={successMessage}
						disabled={!editable}
					></textarea></label
				>
				<label class="label"
					><span>{m.quizFailureMessage()}</span><textarea
						class="textarea"
						rows="2"
						bind:value={failureMessage}
						disabled={!editable}
					></textarea></label
				>
			</div>
			{#if editable}<div class="mt-4 flex justify-end">
					<button class="btn preset-filled-primary" disabled={busy} onclick={saveMetadata}
						><i class="fa-solid fa-floppy-disk"></i> {m.quizSaveChanges()}</button
					>
				</div>{/if}
		</section>

		<section class="border border-surface-300-700 bg-surface-50-950 p-5 shadow-sm">
			<div
				class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-300-700 pb-4"
			>
				<h2 class="text-lg font-semibold">{m.quizQuestions()} ({quiz.questions.length})</h2>
				{#if editable}<div class="flex flex-wrap gap-2">
						<button
							class="btn preset-tonal-error"
							disabled={busy || aiBusy || savingAllQuestions || quiz.questions.length === 0}
							onclick={confirmClearQuestions}
							><i class="fa-solid fa-trash-can"></i> {m.quizClearQuestions()}</button
						>
						<button
							class="btn preset-tonal-primary"
							disabled={busy || aiBusy || savingAllQuestions}
							onclick={openAIDialog}
							><i class="fa-solid fa-wand-magic-sparkles"></i> {m.quizAIGenerate()}</button
						>
						<button
							class="btn preset-tonal-primary"
							disabled={busy || aiBusy || savingAllQuestions}
							onclick={addQuestion}><i class="fa-solid fa-plus"></i> {m.quizAddQuestion()}</button
						>
						<button
							class="btn preset-filled-primary"
							disabled={busy || aiBusy || savingAllQuestions || quiz.questions.length === 0}
							onclick={saveAllQuestions}
							><i class="fa-solid {savingAllQuestions ? 'fa-spinner fa-spin' : 'fa-floppy-disk'}"
							></i>
							{m.quizSaveAllQuestions()}</button
						>
					</div>{/if}
			</div>
			{#if quiz.questions.length === 0}
				<p class="py-10 text-center text-surface-600-400">{m.quizNoQuestions()}</p>
			{:else}
				<div class="mt-5 space-y-5">
					{#each quiz.questions as question, questionIndex}
						{@const optionsError = questionOptionsError(question)}
						<article class="border border-surface-300-700 bg-surface-100-900 p-4">
							<div
								class="flex items-center justify-between gap-2 border-b border-surface-300-700 pb-3"
							>
								<div class="flex flex-wrap items-center gap-2">
									<h3 class="font-semibold">
										{m.quizQuestionCounter({
											current: questionIndex + 1,
											total: quiz.questions.length
										})}
									</h3>
									{#if question.is_ai_draft}
										<span class="badge preset-tonal-primary">{m.quizAIDraft()}</span>
										<span class="text-xs text-surface-600-400">{m.quizAINotSaved()}</span>
									{/if}
								</div>
								{#if editable}
									<div class="flex gap-1">
										{#if question.is_ai_draft}
											<button
												class="btn preset-tonal-primary"
												disabled={regeneratingQuestionId !== null || aiBusy}
												onclick={() => regenerateQuestion(question)}
												><i
													class="fa-solid {regeneratingQuestionId === question.id
														? 'fa-spinner fa-spin'
														: 'fa-wand-magic-sparkles'}"
												></i>
												{m.quizAIRegenerate()}</button
											>
										{/if}
										<button
											class="btn-icon preset-tonal-surface"
											title={m.moveUp()}
											disabled={questionIndex === 0 || busy || hasAIDrafts}
											onclick={() => moveQuestion(questionIndex, -1)}
											><i class="fa-solid fa-arrow-up"></i></button
										>
										<button
											class="btn-icon preset-tonal-surface"
											title={m.moveDown()}
											disabled={questionIndex === quiz.questions.length - 1 || busy || hasAIDrafts}
											onclick={() => moveQuestion(questionIndex, 1)}
											><i class="fa-solid fa-arrow-down"></i></button
										>
										<button
											class="btn-icon preset-tonal-error"
											title={m.delete()}
											onclick={() => confirmDeleteQuestion(question)}
											><i class="fa-solid fa-trash"></i></button
										>
									</div>
								{/if}
							</div>
							<div class="mt-4 grid gap-4 md:grid-cols-[1fr_180px_120px]">
								<label class="label"
									><span>{m.quizQuestionText()}</span><textarea
										class="textarea"
										rows="2"
										bind:value={question.text}
										disabled={!editable}
									></textarea></label
								>
								<label class="label"
									><span>{m.quizQuestionType()}</span><select
										class="select"
										value={question.question_type}
										disabled={!editable}
										onchange={(event) =>
											setQuestionType(question, event.currentTarget.value as 'single' | 'multiple')}
										><option value="single">{m.quizSingleChoice()}</option><option value="multiple"
											>{m.quizMultipleChoice()}</option
										></select
									></label
								>
								<label class="label"
									><span>{m.quizPoints()}</span><input
										class="input"
										type="number"
										min="0"
										step="0.01"
										bind:value={question.points}
										disabled={!editable}
									/></label
								>
								<label class="label md:col-span-3"
									><span>{m.quizExplanation()}</span><textarea
										class="textarea"
										rows="2"
										bind:value={question.explanation}
										disabled={!editable}
									></textarea></label
								>
							</div>
							<div class="mt-4">
								<div class="mb-2 flex items-center justify-between">
									<h4 class="text-sm font-semibold">{m.quizChoices()}</h4>
									{#if editable}<button
											class="btn preset-tonal-primary"
											onclick={() => addChoice(question)}
											><i class="fa-solid fa-plus"></i> {m.quizAddChoice()}</button
										>{/if}
								</div>
								<div class="space-y-2">
									{#each question.choices as choice, choiceIndex}
										<div class="grid items-center gap-2 md:grid-cols-[auto_1fr_auto]">
											<label class="flex items-center gap-2 text-sm font-medium"
												><input
													type={question.question_type === 'single' ? 'radio' : 'checkbox'}
													name={`correct-${question.id}`}
													checked={choice.is_correct}
													disabled={!editable}
													onchange={(event) =>
														setCorrect(question, choice, event.currentTarget.checked)}
												/>{m.quizCorrect()}</label
											>
											<input class="input" bind:value={choice.text} disabled={!editable} />
											{#if editable}<div class="flex gap-1">
													<button
														class="btn-icon preset-tonal-surface"
														title={m.moveUp()}
														disabled={choiceIndex === 0}
														onclick={() => moveChoice(question, choiceIndex, -1)}
														><i class="fa-solid fa-arrow-up"></i></button
													><button
														class="btn-icon preset-tonal-surface"
														title={m.moveDown()}
														disabled={choiceIndex === question.choices.length - 1}
														onclick={() => moveChoice(question, choiceIndex, 1)}
														><i class="fa-solid fa-arrow-down"></i></button
													><button
														class="btn-icon preset-tonal-error"
														title={m.delete()}
														onclick={() => confirmDeleteChoice(question, choice)}
														><i class="fa-solid fa-trash"></i></button
													>
												</div>{/if}
										</div>
									{/each}
								</div>
								{#if optionsError}
									<p class="mt-3 text-sm text-error-700-300" role="alert">
										<i class="fa-solid fa-circle-exclamation mr-1"></i>{optionsError}
									</p>
								{/if}
							</div>
							{#if editable}<div class="mt-4 flex justify-end">
									<button
										class="btn preset-filled-primary"
										disabled={busy || savingAllQuestions}
										onclick={() => saveQuestion(question)}
										><i class="fa-solid fa-floppy-disk"></i>
										{question.is_ai_draft ? m.quizAISaveDraft() : m.quizSaveChanges()}</button
									>
								</div>{/if}
						</article>
					{/each}
				</div>
			{/if}
		</section>
	{/if}
</div>

{#if showAIDialog}
	<div
		class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
		role="presentation"
		onclick={() => !aiBusy && (showAIDialog = false)}
	>
		<section
			class="w-full max-w-xl border border-surface-300-700 bg-surface-50-950 p-5 shadow-xl"
			role="dialog"
			aria-modal="true"
			aria-labelledby="quiz-ai-dialog-title"
			onclick={(event) => event.stopPropagation()}
		>
			<header class="flex items-start justify-between gap-3 border-b border-surface-300-700 pb-3">
				<div>
					<h2 id="quiz-ai-dialog-title" class="text-xl font-bold">{m.quizAIDialogTitle()}</h2>
					<p class="mt-1 text-sm text-surface-600-400">{m.quizAIDialogDescription()}</p>
				</div>
				<button
					class="btn-icon preset-tonal-surface"
					title={m.close()}
					disabled={aiBusy}
					onclick={() => (showAIDialog = false)}><i class="fa-solid fa-xmark"></i></button
				>
			</header>

			<div class="mt-4">
				{#if aiHealthChecking}
					<div class="flex items-center gap-2 border border-surface-300-700 p-3 text-sm">
						<i class="fa-solid fa-spinner fa-spin text-primary-600"></i>
						{m.quizAIServiceChecking()}
					</div>
				{:else if aiServiceReady}
					<div
						class="flex items-center gap-2 border border-success-300 bg-success-50-950 p-3 text-sm text-success-700-300"
					>
						<i class="fa-solid fa-circle-check"></i>
						{m.quizAIServiceReady({ model: aiHealth?.model ?? '' })}
					</div>
				{/if}
				{#if aiDialogError}
					<div
						class="mt-3 border border-error-300 bg-error-50-950 p-3 text-sm text-error-700-300"
						role="alert"
					>
						{aiDialogError}
						<p class="mt-1">{m.quizAIManualStillAvailable()}</p>
					</div>
				{/if}
			</div>

			<div class="mt-4 grid gap-4 md:grid-cols-2">
				<label class="label md:col-span-2">
					<span>{m.quizAITopic()} *</span>
					<input
						class="input"
						bind:value={aiTopic}
						placeholder={m.quizAITopicPlaceholder()}
						disabled={aiBusy}
					/>
				</label>
				<label class="label">
					<span>{m.quizAIDifficulty()}</span>
					<select class="select" bind:value={aiDifficulty} disabled={aiBusy}>
						<option value="easy">{m.quizAIEasy()}</option>
						<option value="medium">{m.quizAIMedium()}</option>
						<option value="hard">{m.quizAIHard()}</option>
					</select>
				</label>
				<label class="label">
					<span>{m.quizAINumberOfQuestions()}</span>
					<input
						class="input"
						type="number"
						min="1"
						max="5"
						step="1"
						bind:value={aiQuestionCount}
						onchange={() => (aiQuestionCount = Math.min(5, Math.max(1, aiQuestionCount || 1)))}
						disabled={aiBusy}
					/>
				</label>
				<label class="label md:col-span-2">
					<span>{m.quizAIQuestionType()}</span>
					<select class="select" bind:value={aiQuestionType} disabled={aiBusy}>
						<option value="single">{m.quizSingleChoice()}</option>
						<option value="multiple">{m.quizMultipleChoice()}</option>
						<option value="mixed">{m.quizAIMixed()}</option>
					</select>
				</label>
			</div>

			<footer class="mt-5 flex justify-end gap-2 border-t border-surface-300-700 pt-4">
				<button
					class="btn preset-tonal-surface"
					disabled={aiBusy}
					onclick={() => (showAIDialog = false)}>{m.cancel()}</button
				>
				<button
					class="btn preset-filled-primary"
					disabled={aiBusy || aiHealthChecking || !aiServiceReady || !aiTopic.trim()}
					onclick={generateWithAI}
				>
					<i class="fa-solid {aiBusy ? 'fa-spinner fa-spin' : 'fa-wand-magic-sparkles'}"></i>
					{aiBusy ? m.quizAIGenerating() : m.quizAIGenerate()}
				</button>
			</footer>
		</section>
	</div>
{/if}
