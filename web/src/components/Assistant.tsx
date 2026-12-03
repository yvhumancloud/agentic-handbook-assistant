import { createSignal, For, Show } from "solid-js";
import { api, day, form, useLoad, type LeaveRequest } from "../lib/api";

type Turn = { question: string; answer: string; trace: string[]; sources: { n: number; source: string }[]; rated?: string };

// Renders **bold** and `code` from the agent trace as elements, never as HTML strings.
const rich = (text: string) =>
  text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((part) =>
    part.startsWith("**") ? <strong>{part.slice(2, -2)}</strong> : part.startsWith("`") ? <code>{part.slice(1, -1)}</code> : part,
  );

export default function Assistant() {
  const [turns, setTurns] = createSignal<Turn[]>([]);
  const [busy, setBusy] = createSignal(false);
  const [problem, setProblem] = createSignal("");
  const [leave, , reloadLeave] = useLoad<{ mine: LeaveRequest[] }>("/leave");
  const drafts = () => (leave()?.mine ?? []).filter((r) => r.status === "draft");

  const ask = async (e: SubmitEvent) => {
    const target = e.currentTarget as HTMLFormElement;
    const { question } = form(e);
    if (!question.trim() || busy()) return;
    target.reset();
    setBusy(true);
    setProblem("");
    try {
      const turn = await api<Turn>("/chat", { question });
      setTurns((all) => [...all, turn]);
      await reloadLeave();
    } catch (err) {
      setProblem((err as Error).message);
    }
    setBusy(false);
  };
  const rate = async (index: number, rating: string) => {
    const turn = turns()[index];
    await api("/feedback", { question: turn.question, answer: turn.answer, rating });
    setTurns((all) => all.map((t, i) => (i === index ? { ...t, rated: rating } : t)));
  };
  const act = async (id: number, action: string) => {
    try {
      await api(`/leave/${id}/${action}`, {});
      await reloadLeave();
    } catch (err) {
      setProblem((err as Error).message);
    }
  };

  return (
    <>
      <h1>HR Assistant</h1>
      <p class="muted">
        Ask about policy (answers come from GitLab's public handbook), check your time off, or apply for leave,
        for example “Apply for PTO from 2026-12-21 to 2026-12-24”. The assistant can only do what your role allows.
      </p>
      <div class="chat" aria-live="polite">
        <For each={turns()}>
          {(t, i) => (
            <>
              <p class="bubble you">{t.question}</p>
              <div class="bubble bot">
                <p>{t.answer}</p>
                <Show when={t.sources.length}>
                  <ul class="sources"><For each={t.sources}>{(s) => <li>[{s.n}] {s.source}</li>}</For></ul>
                </Show>
                <details>
                  <summary>How the agents got here</summary>
                  <ol><For each={t.trace}>{(step) => <li>{rich(step)}</li>}</For></ol>
                </details>
                <div class="actions">
                  <Show when={!t.rated} fallback={<span class="muted">Thanks, feedback saved ({t.rated}).</span>}>
                    <button type="button" aria-label="Helpful" onClick={() => rate(i(), "up")}>👍</button>
                    <button type="button" aria-label="Not helpful" onClick={() => rate(i(), "down")}>👎</button>
                  </Show>
                </div>
              </div>
            </>
          )}
        </For>
        <Show when={busy()}><p class="bubble bot muted">Agents working…</p></Show>
      </div>
      <For each={drafts()}>
        {(r) => (
          <div class="card draft">
            <span>
              <strong>Draft leave request #{r.id}</strong> · {r.kind} · {day(r.start)} to {day(r.end)} · {r.days} working days.
              Nothing is sent until you submit it.
            </span>
            <span class="actions">
              <button type="button" class="primary" onClick={() => act(r.id, "submit")}>Submit for approval</button>
              <button type="button" onClick={() => act(r.id, "cancel")}>Discard</button>
            </span>
          </div>
        )}
      </For>
      <p class="error" role="alert">{problem()}</p>
      <form class="ask" onSubmit={ask}>
        <label class="sr-only" for="question">Your question</label>
        <input id="question" name="question" maxlength="1000" autocomplete="off" placeholder="Ask a question or request leave" required />
        <button class="primary" type="submit" disabled={busy()}>Send</button>
      </form>
    </>
  );
}
