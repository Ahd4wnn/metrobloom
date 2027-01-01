import { useEffect, useState } from "react";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Banner } from "../lib/types";
import { photo } from "../lib/words";
import { Button, Field, Head, Trouble } from "../ui";
import type { Route } from "./+types/banner";

export const meta = () => [{ title: "App banner | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = ({ request }: Route.LoaderArgs) => load<Banner>(request, "/app-banner");

export default function Page({ loaderData }: Route.ComponentProps) {
  const [now, setNow] = useState(loaderData), [title, setTitle] = useState(now.title), [line, setLine] = useState(now.line), [file, setFile] = useState<File>(), [src, setSrc] = useState<string>(), [saved, setSaved] = useState(false);
  const { run, busy, problem, clear } = useAction(), movie = file ? file.type.startsWith("video/") : !!now.video, changed = !!file || title !== now.title || line !== now.line;
  useEffect(() => { if (!file) return setSrc(undefined); const url = URL.createObjectURL(file); setSrc(url); return () => URL.revokeObjectURL(url); }, [file]);
  const show = (b: Banner) => { setNow(b); setTitle(b.title); setLine(b.line); setFile(undefined); setSaved(true); };
  const touch = () => { clear(); setSaved(false); };
  return (
    <div className="column-form">
      <Head title="App banner" note="The first thing people see when they open the app." />
      <section className="panel ask" aria-label="How it looks in the app">
        <Look key={src ?? now.photo} {...{ title, line, movie }} src={src ?? (now.video ? `/media/${now.video}.mp4` : now.photo ? photo(now.photo, 1600) : "/photos/hero-900.webp")} ratio={file ? undefined : now.ratio} />
      </section>
      <form className="panel ask" onSubmit={(e) => {
        e.preventDefault(); const b = new FormData(); b.set("title", title); b.set("line", line); if (file) b.set("file", file);
        run(async () => show(await send<Banner>("POST", "/app-banner", b)));
      }}>
        <label className="drop drop-s" data-ui="drop"><input type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime" disabled={busy} onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) { touch(); setFile(f); } }} /><span className="b">Choose an image or a video</span><span className="muted">Best size: 1500 × 1000 pixels</span></label>
        <section className="sizes" aria-labelledby="sizes">
          <h2 id="sizes" className="t20">Size guide</h2>
          <dl className="rows">
            <div><dt>Image</dt><dd>1500 × 1000 pixels. JPEG, PNG or WebP, up to 10 MB.</dd></div>
            <div><dt>Video</dt><dd>1080 × 720 pixels. MP4 or MOV, up to 100 MB.</dd></div>
            <div><dt>Video length</dt><dd>5 to 10 seconds works best. We use the first 30 seconds, without sound.</dd></div>
            <div><dt>Widest</dt><dd>2000 × 1000 pixels. We cut off the sides of anything wider.</dd></div>
            <div><dt>Tallest</dt><dd>1200 × 1500 pixels. We cut off the top and bottom of anything taller.</dd></div>
            <div><dt>Words</dt><dd>Write them in the boxes below, not in the image, so they stay easy to read.</dd></div>
          </dl>
        </section>
        <Field label="Headline" name="title" value={title} maxLength={40} onChange={(e) => { touch(); setTitle(e.target.value); }} />
        <Field label="Line below it" name="line" value={line} maxLength={60} onChange={(e) => { touch(); setLine(e.target.value); }} />
        <Trouble of={problem} />
        <Button kind="primary" type="submit" busy={busy} disabled={!changed}>Save banner</Button>
        {now.photo && <Button disabled={busy} onClick={() => run(async () => show(await send<Banner>("DELETE", "/app-banner")))}>Use the normal banner</Button>}
        <p className="muted note" role="status">{busy && file && movie ? "Preparing the video. This can take a minute." : saved ? "Saved. People see it the next time they open the app." : changed ? "Not saved yet." : ""}</p>
      </form>
    </div>
  );
}

/** The same shape the app and the server use: never taller than 4 to 5, never wider than 2 to 1. */
function Look({ title, line, movie, src, ratio: known }: { title: string; line: string; movie: boolean; src: string; ratio?: number }) {
  const [ratio, setRatio] = useState(known ?? 1.5), [bad, setBad] = useState(false), shape = (w: number, h: number) => { if (w && h) setRatio(Math.min(2, Math.max(0.8, w / h))); };
  return (
    <div className="app-banner" data-ui="banner">
      {title && <p className="app-banner-title">{title}</p>}
      {line && <p className="b">{line}</p>}
      {bad ? <p className="b">This browser cannot show this video, but you can save it.</p>
        : movie ? <video src={src} style={{ aspectRatio: ratio }} autoPlay muted loop playsInline controls aria-label="Banner video" onLoadedMetadata={(e) => shape(e.currentTarget.videoWidth, e.currentTarget.videoHeight)} onError={() => setBad(true)} />
          : <img src={src} alt="" style={{ aspectRatio: ratio }} onLoad={(e) => shape(e.currentTarget.naturalWidth, e.currentTarget.naturalHeight)} />}
    </div>
  );
}
