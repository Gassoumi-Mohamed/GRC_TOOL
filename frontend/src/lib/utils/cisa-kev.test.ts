import { describe, expect, test } from 'vitest';
import { buildNvdCveUrl, isValidCveId } from './cisa-kev';

describe('CISA KEV NVD links', () => {
	test('builds the NVD detail URL for a valid CVE', () => {
		expect(buildNvdCveUrl('CVE-2026-20316')).toBe(
			'https://nvd.nist.gov/vuln/detail/CVE-2026-20316'
		);
	});

	test('normalizes a valid CVE to uppercase', () => {
		expect(buildNvdCveUrl('cve-2026-20316')).toBe(
			'https://nvd.nist.gov/vuln/detail/CVE-2026-20316'
		);
	});

	test('rejects empty or invalid CVE identifiers', () => {
		expect(isValidCveId('')).toBe(false);
		expect(buildNvdCveUrl('')).toBeNull();
		expect(buildNvdCveUrl('CISA-2026-20316')).toBeNull();
		expect(buildNvdCveUrl('CVE-26-20316')).toBeNull();
		expect(buildNvdCveUrl('CVE-2026-ABC')).toBeNull();
	});

	test('does not build the former global CISA JSON feed URL', () => {
		expect(buildNvdCveUrl('CVE-2026-20316')).not.toBe(
			'https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json'
		);
	});
});
