import { describe, expect, test } from 'vitest';
import {
	createQuizAIDrafts,
	mergeQuizWithAIDrafts,
	validateQuizQuestionOptions,
	type QuizAIGenerationResponse,
	type QuizDefinition,
	type QuizQuestion
} from './quiz';

function response(count: number): QuizAIGenerationResponse {
	return {
		generation: {
			topic: 'Access control',
			difficulty: 'medium',
			question_type: 'single'
		},
		questions: Array.from({ length: count }, (_, index) => ({
			text: `Question ${index + 1}`,
			question_type: 'single',
			order: index,
			points: '1.00',
			explanation: `Explanation ${index + 1}`,
			choices: [
				{ text: 'Correct', order: 0, is_correct: true },
				{ text: 'Incorrect', order: 1, is_correct: false }
			]
		}))
	};
}

function quiz(questions: QuizQuestion[], title = 'Quiz'): QuizDefinition {
	return {
		id: 'quiz-id',
		title,
		description: '',
		version: '1.0',
		available_from: null,
		available_until: null,
		passing_score: null,
		question_count: questions.length,
		questions
	};
}

describe('AI quiz drafts', () => {
	test.each([1, 5])('injects %i generated questions without persisted ids', (count) => {
		let id = 0;
		const drafts = createQuizAIDrafts(response(count), 'quiz-id', 3, () => `draft-${id++}`);

		expect(drafts).toHaveLength(count);
		expect(drafts.every((question) => question.is_ai_draft)).toBe(true);
		expect(drafts.map((question) => question.order)).toEqual(
			Array.from({ length: count }, (_, index) => index + 3)
		);
		expect(drafts[0].ai_generation).toEqual(response(count).generation);
	});

	test('keeps generated content fully editable before saving', () => {
		const [draft] = createQuizAIDrafts(response(1), 'quiz-id', 0, () => 'draft-id');

		draft.text = 'Edited by the administrator';
		draft.points = '2.50';
		draft.choices[0].text = 'Edited correct answer';

		expect(draft.text).toBe('Edited by the administrator');
		expect(draft.points).toBe('2.50');
		expect(draft.choices[0].text).toBe('Edited correct answer');

		draft.choices.push({ id: 'new-choice', text: 'New option', order: 2, is_correct: false });
		draft.choices.splice(1, 1);
		draft.choices[0].is_correct = false;
		draft.choices[1].is_correct = true;

		expect(draft.choices.map((choice) => choice.text)).toEqual([
			'Edited correct answer',
			'New option'
		]);
		expect(draft.choices[1].is_correct).toBe(true);
		expect(validateQuizQuestionOptions(draft)).toBeNull();
	});

	test('rejects questions without options or without a correct answer', () => {
		const [draft] = createQuizAIDrafts(response(1), 'quiz-id', 0, () => 'draft-id');
		draft.choices = [];
		expect(validateQuizQuestionOptions(draft)).toBe('minimum_choices');

		draft.choices = [
			{ id: 'a', text: 'Option A', order: 0, is_correct: false },
			{ id: 'b', text: 'Option B', order: 1, is_correct: false }
		];
		expect(validateQuizQuestionOptions(draft)).toBe('single_correct_choice');
	});

	test('requires at least two correct answers for a multiple-choice question', () => {
		const [draft] = createQuizAIDrafts(response(1), 'quiz-id', 0, () => 'draft-id');
		draft.question_type = 'multiple';
		draft.choices = [
			{ id: 'a', text: 'Correct A', order: 0, is_correct: true },
			{ id: 'b', text: 'Incorrect', order: 1, is_correct: false }
		];
		expect(validateQuizQuestionOptions(draft)).toBe('multiple_correct_choices');

		draft.choices.push({ id: 'c', text: 'Correct B', order: 2, is_correct: true });
		expect(validateQuizQuestionOptions(draft)).toBeNull();
	});

	test('keeps AI drafts when a manually created question reloads the quiz', () => {
		let id = 0;
		const drafts = createQuizAIDrafts(response(3), 'quiz-id', 0, () => `draft-${id++}`);
		const manualQuestion: QuizQuestion = {
			id: 'manual-question',
			quiz: 'quiz-id',
			text: 'Manual question',
			question_type: 'single',
			order: 3,
			points: '1.00',
			explanation: '',
			choices: []
		};

		const merged = mergeQuizWithAIDrafts(
			quiz([manualQuestion], 'Updated by the server'),
			quiz(drafts)
		);

		expect(merged.title).toBe('Updated by the server');
		expect(merged.questions.map((question) => question.text)).toEqual([
			'Question 1',
			'Question 2',
			'Question 3',
			'Manual question'
		]);
		expect(merged.question_count).toBe(4);
	});
});
