import { load, site } from "../lib/load.server";
import type { Category, Plants } from "../lib/types";

export async function loader({ request }: { request: Request }) {
  if (new URL(request.url).pathname === "/robots.txt") return new Response(`User-agent: *\nDisallow: /staff\nDisallow: /deliver\nDisallow: /orders\nDisallow: /account\nDisallow: /checkout\nSitemap: ${site}/sitemap.xml\n`, { headers: { "Content-Type": "text/plain" } });
  const slugs: string[] = [];
  for (let page = 1, total = 1; slugs.length < total; page++) {
    const found = await load<Plants>(request, `/plants?page=${page}`);
    if (!found.plants.length) break;
    total = found.total; slugs.push(...found.plants.map((p) => `/p/${p.slug}`));
  }
  const cats = (await load<Category[]>(request, "/categories")).map((c) => `/c/${c.slug}`);
  const urls = ["/", ...cats, ...slugs, ...["refunds", "delivery", "privacy", "terms", "contact"].map((p) => `/policies/${p}`)];
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls.map((u) => `<url><loc>${site}${u}</loc></url>`).join("")}</urlset>`, { headers: { "Content-Type": "application/xml", "Cache-Control": "public, max-age=3600" } });
}
