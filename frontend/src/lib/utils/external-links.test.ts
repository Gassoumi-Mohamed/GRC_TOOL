import { beforeEach, describe, expect, test, vi } from 'vitest';
import {
	handleExternalLinkClick,
	setGlobalModalStore,
	setShowWarningExternalLinks
} from './external-links';

const NVD_URL = 'https://nvd.nist.gov/vuln/detail/CVE-2026-20316';
const CISA_JSON_FEED =
	'https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json';

function createExternalAnchor() {
	const anchor = document.createElement('a');
	anchor.href = NVD_URL;
	anchor.target = '_blank';
	anchor.rel = 'noopener noreferrer';
	return anchor;
}

describe('external link warning for CISA KEV CVE source', () => {
	beforeEach(() => {
		vi.restoreAllMocks();
		setShowWarningExternalLinks(true);
		vi.spyOn(window, 'open').mockImplementation(() => null);
	});

	test('shows the external link warning with the exact NVD URL', async () => {
		const trigger = vi.fn((modal) => modal.response(false));
		setGlobalModalStore({ trigger } as any);

		const event = new MouseEvent('click', { cancelable: true });
		await handleExternalLinkClick(createExternalAnchor(), NVD_URL, event);

		expect(trigger).toHaveBeenCalledOnce();
		expect(trigger.mock.calls[0][0].component.props.url).toBe(NVD_URL);
		expect(event.defaultPrevented).toBe(true);
	});

	test('opens the NVD page after confirmation using noopener and noreferrer', async () => {
		const trigger = vi.fn((modal) => modal.response(true));
		setGlobalModalStore({ trigger } as any);

		const event = new MouseEvent('click', { cancelable: true });
		await handleExternalLinkClick(createExternalAnchor(), NVD_URL, event);

		expect(window.open).toHaveBeenCalledWith(NVD_URL, '_blank', 'noopener,noreferrer');
	});

	test('does not open the NVD page when the warning is cancelled', async () => {
		const trigger = vi.fn((modal) => modal.response(false));
		setGlobalModalStore({ trigger } as any);

		const event = new MouseEvent('click', { cancelable: true });
		await handleExternalLinkClick(createExternalAnchor(), NVD_URL, event);

		expect(window.open).not.toHaveBeenCalled();
	});

	test('does not open the former global CISA JSON feed from this button path', async () => {
		const trigger = vi.fn((modal) => modal.response(true));
		setGlobalModalStore({ trigger } as any);

		const event = new MouseEvent('click', { cancelable: true });
		await handleExternalLinkClick(createExternalAnchor(), NVD_URL, event);

		expect(window.open).not.toHaveBeenCalledWith(CISA_JSON_FEED, '_blank', 'noopener,noreferrer');
	});
});
