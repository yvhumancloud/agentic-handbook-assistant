import { createSignal, For, Show } from "solid-js";
import { api, day, form, useLoad, type LeaveRequest } from "../lib/api";
import { Icon } from "./ui";

type Turn = { question: string; answer: string; trace: string[]; sources: { n: number; source: string }[]; rated?: string };

const PROMPTS = [
  "How many PTO days have I taken this year?",
  "What is the policy on parental leave?",
  "Apply for PTO from 2026-12-21 to 2026-12-24",
];

// Renders **bold** and `code` from the agent trace as elements, never as HTML strings.
const rich = (text: string) =>
  text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((part) =>
    part.startsWith("**") ? <strong>{part.slice(2, -2)}</strong> : part.startsWith("`") ? <code>{part.slice(1, -1)}</code> : part,
  );

const BotAvatar = () => <span class="bot-avatar" aria-hidden="true"><Icon name="assistant" /></span>;

export default function Assistant() {
  const [turns, setTurns] = createSignal<Turn[]>([]);
  const [pending, setPending] = createSignal(""); // the question being answered, shown until its turn arrives
  const busy = () => !!pending();
  const [problem, setProblem] = createSignal("");
  const [leave, , reloadLeave] = useLoad<{ mine: LeaveRequest[] }>("/leave");
  const drafts = () => (leave()?.mine ?? []).filter((r) => r.status === "draft");

  const send = async (question: string) => {
    setPending(question);
    setProblem("");
    try {
      const turn = await api<Turn>("/chat", { question });
      setTurns((all) => [...all, turn]);
      await reloadLeave();
    } catch (err) {
      setProblem((err as Error).message);
    }
    setPending("");
  };
  const ask = (e: SubmitEvent) => {
    const target = e.currentTarget as HTMLFormElement;
    const { question } = form(e);
    if (!question.trim() || busy()) return;
    target.reset();
    send(question);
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
      <header class="page-head">
        <div>
          <h1>HR Assistant</h1>
          <p class="muted">
            Ask about policy (answers come from GitLab's public handbook), check your time off, or apply for leave,
            for example “Apply for PTO from 2026-12-21 to 2026-12-24”. The assistant can only do what your role allows.
          </p>
        </div>
      </header>
      <div class="chat" aria-live="polite">
        <Show when={!turns().length && !busy()}>
          <div class="chat-empty">
            <BotAvatar />
            <p><strong>How can I help today?</strong></p>
            <p class="muted">Try one of these to get started.</p>
            <div class="chips">
              <For each={PROMPTS}>{(q) => <button type="button" class="chip" onClick={() => send(q)}>{q}</button>}</For>
            </div>
          </div>
        </Show>
        <For each={turns()}>
          {(t, i) => (
            <>
              <p class="bubble you">{t.question}</p>
              <div class="msg">
                <BotAvatar />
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
                      <span class="muted">Was this helpful?</span>
                      <button type="button" class="icon-btn" aria-label="Helpful" onClick={() => rate(i(), "up")}><Icon name="up" size={15} /></button>
                      <button type="button" class="icon-btn" aria-label="Not helpful" onClick={() => rate(i(), "down")}><Icon name="down" size={15} /></button>
                    </Show>
                  </div>
                </div>
              </div>
            </>
          )}
        </For>
        <Show when={busy()}>
          <p class="bubble you">{pending()}</p>
          <div class="msg">
            <BotAvatar />
            <p class="bubble bot muted"><span class="dots" aria-hidden="true"><i /><i /><i /></span>Agents working…</p>
          </div>
        </Show>
      </div>
      <For each={drafts()}>
        {(r) => (
          <div class="card draft">
            <span class="tile t-indigo"><Icon name="file" size={20} /></span>
            <span class="grow">
              <strong>Draft leave request #{r.id}</strong>
              <span class="draft-facts">{r.kind} · {day(r.start)} to {day(r.end)} · {r.days} working days.</span>
              <span class="person-sub">Nothing is sent until you submit it.</span>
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
        <button class="primary" type="submit" disabled={busy()}><Icon name="send" size={16} />Send</button>
      </form>
    </>
  );
}
