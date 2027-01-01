import { useEffect, useState } from "react";
import { redirect, useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Order } from "../lib/types";
import { day, time } from "../lib/words";
import { Button, Select, ShopFrame, Trouble } from "../ui";
import type { Route } from "./+types/refund";

export const meta = () => [{ title: "Ask for a refund | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  const o = await load<Order>(request, `/orders/${encodeURIComponent(params.number)}`);
  if (!o.refund_until) throw redirect(`/orders/${o.number}`);
  return { number: o.number, came: o.times.delivered_at!, until: o.refund_until };
}

export default function Refund({ loaderData: { number, came, until } }: Route.ComponentProps) {
  const [file, setFile] = useState<File | null>(null), [seen, setSeen] = useState(""), { run, busy, problem } = useAction(), navigate = useNavigate();
  useEffect(() => { if (!file) return; const url = URL.createObjectURL(file); setSeen(url); return () => URL.revokeObjectURL(url); }, [file]);
  return (
    <ShopFrame>
      <div className="column gate">
        <h1 className="t56">Sorry about your plant</h1>
        <p>Order {number} arrived {day(came)} at {time(came)}. You can ask for a refund until {time(until)} on {day(until)}.</p>
        <form onSubmit={(e) => { e.preventDefault(); const body = new FormData(e.currentTarget); run(async () => { await send("POST", `/orders/${number}/refund-request`, body); navigate(`/orders/${number}`, { replace: true }); }); }}>
          <Select label="What is wrong?" name="reason"><option>Broken or crushed</option><option>Wilted or diseased</option><option>Wrong plant or size</option></Select>
          <label className="drop" data-ui="drop"><input type="file" name="photo" accept="image/jpeg,image/png,image/webp" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} />{file && seen && <img src={seen} alt="Your photo" />}<span className="b">{file ? "Photo added" : "Add a photo"}</span><span className="muted">{file ? "Tap to change it" : "Show the whole plant and the damage"}</span></label>
          <Trouble of={problem} />
          <Button kind="primary" type="submit" busy={busy}>Ask for a refund</Button>
          <p className="muted">We check the photo. If the plant arrived damaged, we send the money back.</p>
        </form>
      </div>
    </ShopFrame>
  );
}
