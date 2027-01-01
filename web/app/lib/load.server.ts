import { data, redirect } from "react-router";

export const API = process.env.API_URL ?? "http://127.0.0.1:8000";

/** Reads from the API for a page, as the visitor who asked for it. */
export async function load<T>(request: Request, path: string): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`${API}/api/v1${path}`, { headers: { cookie: request.headers.get("cookie") ?? "" }, signal: AbortSignal.timeout(10_000) });
  } catch { throw data("We cannot reach the shop right now. Please try again in a minute.", { status: 503 }); }
  if (r.ok) return r.json();
  const problem = (await r.json().catch(() => null))?.detail, here = pageUrl(request);
  if (r.status === 401 || problem?.code === "mfa_required") throw redirect(`/login?next=${encodeURIComponent(here.pathname + here.search)}${r.status === 401 ? "" : "&code"}`);
  throw data(problem?.message ?? "Something went wrong.", { status: r.status });
}
/** The address the visitor sees. When moving between pages, React Router asks for "/checkout.data" instead. */
function pageUrl(request: Request) {
  const url = new URL(request.url);
  url.pathname = url.pathname === "/_root.data" ? "/" : url.pathname.replace(/\.data$/, ""); url.searchParams.delete("_routes");
  return url;
}
/** The pincode the visitor gave earlier, if any. */
export const pincodeOf = (request: Request) => /(?:^|; )pincode=([1-9]\d{5})(?:;|$)/.exec(request.headers.get("cookie") ?? "")?.[1] ?? null;
export const site = process.env.SITE_ORIGIN ?? "http://localhost:5173";
