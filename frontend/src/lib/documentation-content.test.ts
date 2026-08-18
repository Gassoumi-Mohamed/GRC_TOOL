import { describe, expect, test } from 'vitest';
import { documentationContent, resolveDocumentationLocale } from './documentation-content';

describe('documentation localization', () => {
	test.each([
		['fr', 'fr'],
		['fr-FR', 'fr'],
		['FR', 'fr'],
		['en', 'en'],
		['en-US', 'en'],
		['de', 'en'],
		[undefined, 'en']
	] as const)('resolves %s to %s', (requested, expected) => {
		expect(resolveDocumentationLocale(requested)).toBe(expected);
	});

	test('provides equivalent English and French guide sections', () => {
		expect(Object.keys(documentationContent.fr)).toEqual(Object.keys(documentationContent.en));
		expect(documentationContent.fr.roles.items).toHaveLength(
			documentationContent.en.roles.items.length
		);
		expect(documentationContent.fr.navigation.map(([id]) => id)).toEqual(
			documentationContent.en.navigation.map(([id]) => id)
		);
	});
});
