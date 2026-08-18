export type QuizChoice = {
	id: string;
	text: string;
	order: number;
	is_correct?: boolean;
	is_selected?: boolean;
};

export type QuizAIGenerationContext = {
	topic: string;
	difficulty: 'easy' | 'medium' | 'hard';
	question_type: 'single' | 'multiple' | 'mixed';
};

export type QuizQuestion = {
	id: string;
	quiz?: string;
	text: string;
	question_type: 'single' | 'multiple';
	order: number;
	points: string;
	explanation?: string;
	awarded_points?: string;
	is_correct?: boolean;
	selected_choices?: string[];
	choices: QuizChoice[];
	is_ai_draft?: boolean;
	ai_generation?: QuizAIGenerationContext;
};

export type QuizQuestionOptionsError =
	| 'minimum_choices'
	| 'empty_choice'
	| 'duplicate_choices'
	| 'single_correct_choice'
	| 'multiple_correct_choices';

export type QuizAIGenerationResponse = {
	questions: Array<{
		text: string;
		question_type: 'single' | 'multiple';
		order: number;
		points: string | number;
		explanation: string;
		choices: Array<{
			text: string;
			order: number;
			is_correct: boolean;
		}>;
	}>;
	generation: QuizAIGenerationContext;
};

export type QuizDefinition = {
	id: string;
	title: string;
	description: string;
	version: string;
	status?: 'draft' | 'published' | 'archived';
	available_from: string | null;
	available_until: string | null;
	passing_score: string | null;
	success_message?: string;
	failure_message?: string;
	question_count: number;
	attempt_count?: number;
	is_structurally_editable?: boolean;
	created_at?: string;
	updated_at?: string;
	questions: QuizQuestion[];
};

export type QuizAnswer = {
	question: string;
	selected_choices: string[];
};

export type QuizAttempt = {
	id: string;
	quiz: string;
	status: 'in_progress' | 'completed';
	started_at: string;
	last_saved_at: string;
	submitted_at: string | null;
	score: string | null;
	max_score: string | null;
	percentage: string | null;
	passed: boolean | null;
	answers: QuizAnswer[];
};

export type ParticipantQuizEntry = {
	quiz: Pick<QuizDefinition, 'id' | 'title' | 'description' | 'version' | 'question_count'>;
	attempt: Omit<QuizAttempt, 'quiz' | 'answers'> | null;
	is_available: boolean;
};

export type QuizResult = {
	id: string;
	status: 'completed';
	started_at: string;
	submitted_at: string;
	score: string;
	max_score: string;
	percentage: string;
	passed: boolean | null;
	result: {
		quiz: QuizDefinition;
		questions: QuizQuestion[];
	};
};

export async function readQuizApiError(response: Response): Promise<string> {
	try {
		const body = await response.json();
		if (typeof body === 'string') return body;
		const messages: string[] = [];
		const visit = (value: unknown) => {
			if (typeof value === 'string') messages.push(value);
			else if (Array.isArray(value)) value.forEach(visit);
			else if (value && typeof value === 'object') Object.values(value).forEach(visit);
		};
		visit(body);
		return messages.join(' ') || `${response.status} ${response.statusText}`;
	} catch {
		return `${response.status} ${response.statusText}`;
	}
}

export function createQuizAIDrafts(
	response: QuizAIGenerationResponse,
	quizId: string,
	startOrder: number,
	idFactory?: () => string
): QuizQuestion[] {
	let fallbackId = 0;
	const createId =
		idFactory ??
		(() => `ai-draft-${globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${fallbackId++}`}`);

	return response.questions.map((question, questionIndex) => ({
		id: createId(),
		quiz: quizId,
		text: question.text,
		question_type: question.question_type,
		order: startOrder + questionIndex,
		points: String(question.points),
		explanation: question.explanation,
		is_ai_draft: true,
		ai_generation: { ...response.generation },
		choices: question.choices.map((choice, choiceIndex) => ({
			id: createId(),
			text: choice.text,
			order: choiceIndex,
			is_correct: choice.is_correct
		}))
	}));
}

export function mergeQuizWithAIDrafts(
	serverQuiz: QuizDefinition,
	currentQuiz: QuizDefinition
): QuizDefinition {
	const persistedIds = new Set(serverQuiz.questions.map((question) => question.id));
	const localDrafts = currentQuiz.questions.filter(
		(question) => question.is_ai_draft && !persistedIds.has(question.id)
	);
	if (localDrafts.length === 0) return serverQuiz;

	const questions = [...serverQuiz.questions, ...localDrafts].sort(
		(first, second) => first.order - second.order
	);
	return { ...serverQuiz, questions, question_count: questions.length };
}

export function validateQuizQuestionOptions(
	question: QuizQuestion
): QuizQuestionOptionsError | null {
	if (question.choices.length < 2) return 'minimum_choices';
	const normalizedChoices = question.choices.map((choice) =>
		choice.text.trim().toLocaleLowerCase()
	);
	if (normalizedChoices.some((choice) => !choice)) return 'empty_choice';
	if (new Set(normalizedChoices).size !== normalizedChoices.length) return 'duplicate_choices';

	const correctCount = question.choices.filter((choice) => choice.is_correct).length;
	if (question.question_type === 'single' && correctCount !== 1) return 'single_correct_choice';
	if (
		question.question_type === 'multiple' &&
		(correctCount < 2 || correctCount === question.choices.length)
	)
		return 'multiple_correct_choices';
	return null;
}

export function answersByQuestion(attempt: QuizAttempt | null): Record<string, string[]> {
	return Object.fromEntries(
		(attempt?.answers ?? []).map((answer) => [answer.question, [...answer.selected_choices]])
	);
}

export function formatQuizNumber(value: string | number | null, locale: string): string {
	if (value === null || value === '') return '--';
	return Number(value).toLocaleString(locale, { maximumFractionDigits: 2 });
}
