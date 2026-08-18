const CVE_PATTERN = /^CVE-\d{4}-\d{4,}$/i;

export function isValidCveId(cveId?: string | null) {
	return Boolean(cveId && CVE_PATTERN.test(cveId.trim()));
}

export function buildNvdCveUrl(cveId?: string | null) {
	if (!isValidCveId(cveId)) return null;
	return `https://nvd.nist.gov/vuln/detail/${cveId!.trim().toUpperCase()}`;
}
