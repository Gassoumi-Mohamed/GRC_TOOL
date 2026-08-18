import { navData } from '$lib/components/SideBar/navData';
import { describe, expect, test } from 'vitest';
import { isNavigationItemVisible } from './sidebar-access';

const quizItem = navData.items
	.find((category) => category.name === 'quiz')
	?.items.find((item) => item.name === 'securityAwarenessQuiz');
const documentationItem = navData.items
	.find((category) => category.name === 'Documentation')
	?.items.find((item) => item.name === 'Guide Ooredoo');

describe('quiz navigation access', () => {
	test('is hidden from unauthenticated visitors', () => {
		expect(quizItem).toBeDefined();
		expect(isNavigationItemVisible(quizItem!, null)).toBe(false);
	});

	test.each([
		'Administrator',
		'Domain manager',
		'Analyst',
		'Approver',
		'Reader',
		'Respondent',
		'Third-party respondent'
	])('is visible to an authenticated %s', (role) => {
		expect(isNavigationItemVisible(quizItem!, { roles: [role], permissions: {} })).toBe(true);
	});
});

describe('documentation navigation access', () => {
	test('is hidden from unauthenticated visitors', () => {
		expect(documentationItem).toBeDefined();
		expect(isNavigationItemVisible(documentationItem!, null)).toBe(false);
	});

	test.each([
		'Administrator',
		'Domain manager',
		'Analyst',
		'Approver',
		'Reader',
		'Respondent',
		'Third-party respondent'
	])('is visible to an authenticated %s', (role) => {
		expect(isNavigationItemVisible(documentationItem!, { roles: [role], permissions: {} })).toBe(
			true
		);
	});
});
