import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { safeNext } from "../lib/next";
import { send, useAction } from "../lib/send";
import type { Me } from "../lib/types";
import { Button, Field, ShopFrame } from "../ui";

export const meta = () => [{ title: "Log in | MetroBloom" }, { name: "robots", content: "noindex" }];
const HOME: Record<Me["role"], string> = { customer: "/", owner: "/staff", manager: "/staff", admin: "/staff", rider: "/deliver" };

export default function Login() {
  const [params] = useSearchParams(), navigate = useNavigate(), { run, busy, problem, clear } = useAction();
  const [step, setStep] = useState<"phone" | "code" | "second">(params.has("code") ? "second" : "phone"), [phone, setPhone] = useState(""), [beta, setBeta] = useState<string>(), [sent, setSent] = useState(true);
  const enter = (u: Me) => {
    const next = safeNext(params.get("next")), staffPage = /^\/(staff|deliver)/.test(next ?? "");
    navigate(next && staffPage === (u.role !== "customer") ? next : HOME[u.role], { replace: true });
  };
  const go = (value: string) => run(async () => {
      if (step === "phone") { const r = await send<{ sent: boolean; beta_code?: string }>("POST", "/auth/otp", { phone: value }); setBeta(r.beta_code); setSent(r.sent); setPhone(value); return setStep("code"); }
      if (step === "second") return enter((await send("POST", "/auth/totp", { code: value })).user);
      const r = await send<{ user: Me; mfa_required: boolean }>("POST", "/auth/verify", { phone, code: value });
      if (r.mfa_required) setStep("second"); else enter(r.user);
    });
  const say = { phone: ["Your phone number", "We text you a code. No password to remember."], code: ["Enter the code", beta ? `Test version. Your code is ${beta}.` : sent ? `We sent 6 digits to ${phone}.` : "SMS is not connected yet. For safety, codes for staff are only on the server. Ask your developer for it."], second: ["One more code", "Open your authenticator app and enter its 6 digits."] }[step];
  const digits = { label: "6-digit code", name: "code", inputMode: "numeric", autoComplete: "one-time-code", maxLength: 6, className: "digits", autoFocus: true, required: true } as const;
  return (
    <ShopFrame>
      <div className="column gate">
        <h1 className="t56">{say[0]}</h1>
        <p>{say[1]}</p>
        <form onSubmit={(e) => { e.preventDefault(); go(String(new FormData(e.currentTarget).get(step === "phone" ? "phone" : "code")).trim()); }}>
          {step === "phone" ? <Field key="phone" label="Phone number" name="phone" type="tel" autoComplete="tel" placeholder="98450 12345" defaultValue={phone} required error={problem?.message} /> : <Field key={step} {...digits} error={problem?.message} />}
          <Button kind="primary" type="submit" busy={busy}>{step === "phone" ? "Send code" : "Log in"}</Button>
          {step === "code" && beta && <Button onClick={() => go(beta)} disabled={busy}>Use this code</Button>}
          {step === "code" && <button type="button" className="link plain" onClick={() => { clear(); setStep("phone"); }}>Use another number</button>}
        </form>
      </div>
    </ShopFrame>
  );
}
