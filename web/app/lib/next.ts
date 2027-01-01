/** Only pages of our own site: never "//evil.com" or "https://evil.com". */
export const safeNext = (next: string | null) => (next && /^\/(?![/\\])[^\s\\]*$/.test(next) ? next : null);
