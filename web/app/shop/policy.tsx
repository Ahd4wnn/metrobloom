import { data } from "react-router";
import { ShopFrame } from "../ui";
import { policies } from "./policies";
import type { Route } from "./+types/policy";

export function loader({ params }: Route.LoaderArgs) {
  const policy = policies.find((p) => p.id === params.name);
  if (!policy) throw data("", { status: 404 });
  return policy;
}
export const meta = ({ loaderData }: Route.MetaArgs) => [{ title: `${loaderData?.title ?? "Policies"} | MetroBloom` }];

export default function Policy({ loaderData: p }: Route.ComponentProps) {
  return (
    <ShopFrame>
      <article className="column text">
        <h1 className="t56">{p.title}</h1>
        {p.parts.map(([head, body]) => <section key={head}><h2 className="t24">{head}</h2><p>{body}</p></section>)}
      </article>
    </ShopFrame>
  );
}
