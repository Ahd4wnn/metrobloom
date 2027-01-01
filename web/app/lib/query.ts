/** The part of an address after "?", without the empty values. */
export const query = (values: Record<string, string | number | null | undefined>) => new URLSearchParams(Object.entries(values).filter(([, v]) => v !== null && v !== undefined && v !== "").map(([k, v]) => [k, String(v)])).toString();
