import { isRouteErrorResponse, Links, Meta, Outlet, Scripts, ScrollRestoration, useNavigation } from "react-router";
import { useEffect } from "react";
import { report, watch } from "./lib/crash";
import { LinkButton, Loader, ShopFrame } from "./ui";
import type { Route } from "./+types/root";
import "@fontsource-variable/anek-latin/standard.css";
import "./styles.css";

// Shows once per visit, until the page has loaded (at least 1.1s so the flower finishes, at most 4s).
const loader = `(()=>{const h=document.documentElement;try{if(sessionStorage.seen){h.className="seen ready";return}sessionStorage.seen=1}catch{}const t=performance.now(),go=()=>setTimeout(()=>h.classList.add("ready"),Math.max(0,1100-performance.now()+t));if(document.readyState==="complete")go();else addEventListener("load",go);setTimeout(()=>h.classList.add("ready"),4000)})()`;

if (typeof window !== "undefined") watch();

export const links = () => [{ rel: "icon", href: "/favicon.ico?v=2", sizes: "48x48" }, { rel: "apple-touch-icon", href: "/icon-192.png" }];

export function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" suppressHydrationWarning>
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <Meta />
        <Links />
        <script dangerouslySetInnerHTML={{ __html: loader }} />
      </head>
      <body>
        <Loader />
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

export default function App() {
  return <><div className={useNavigation().state === "loading" ? "going" : "going going-done"} aria-hidden="true" /><Outlet /></>;
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const known = isRouteErrorResponse(error), lost = known && error.status === 404, closed = known && error.status === 403;
  useEffect(() => { if (!known) { console.error(error); report(error); } }, [error]);
  const [title, line] = lost ? ["We cannot find that page", "The plant may be sold out for good, or the link is old."] : closed ? ["This page is not for you", "Your account cannot open it."] : ["Something went wrong", known && typeof error.data === "string" && error.data ? error.data : "Please try again in a minute."];
  return (
    <ShopFrame>
      <title>{`${title} | MetroBloom`}</title>
      <div className="column empty-page"><h1 className="t56">{title}</h1><p>{line}</p><LinkButton to="/" kind="primary" reloadDocument>Go to the shop</LinkButton></div>
    </ShopFrame>
  );
}
