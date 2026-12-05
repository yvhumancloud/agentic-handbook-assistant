import { createSignal, For, Show } from "solid-js";
import { api, day, form, useLoad, type LeaveRequest } from "../lib/api";
import { Status } from "./ui";

export default function Leave() {
  const [data, error, reload] = useLoad<{ mine: LeaveRequest[] }>("/leave");
  const [notice, setNotice] = createSignal("");
  const [problem, setProblem] = createSignal("");

  const run = async (work: () => Promise<unknown>, done: string) => {
    setNotice("");
    setProblem("");
    try {
      await work();
      setNotice(done);
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const apply = (e: SubmitEvent) => {
    const target = e.currentTarget as HTMLFormElement;
    const values = form(e);
    run(async () => { await api("/leave", values); target.reset(); }, "Request sent for approval.");
  };

  return (
    <>
      <header class="page-head">
        <div><h1>My leave</h1><p class="muted">Apply for time off and follow your requests.</p></div>
      </header>
      <form class="card grid" onSubmit={apply}>
        <h2>Apply for leave</h2>
        <label>From<input name="start" type="date" required /></label>
        <label>To<input name="end" type="date" required /></label>
        <label>Type<select name="kind"><option>PTO</option><option>Sick</option></select></label>
        <label class="wide">Reason (optional)<input name="reason" maxlength="200" placeholder="A short note for your approver" /></label>
        <button class="primary" type="submit">Send request</button>
      </form>
      <p class="ok" role="status">{notice()}</p>
      <p class="error" role="alert">{problem() || error()}</p>
      <section class="card flush">
        <h2>My requests</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>#</th><th>Type</th><th>From</th><th>To</th><th class="num">Days</th><th>Reason</th><th>Status</th><th>Decided by</th><th></th></tr></thead>
            <tbody>
              <For each={data()?.mine ?? []} fallback={<tr><td colspan="9" class="empty">No requests yet.</td></tr>}>
                {(r) => (
                  <tr>
                    <td class="id">{r.id}</td><td>{r.kind}</td><td>{day(r.start)}</td><td>{day(r.end)}</td><td class="num">{r.days}</td><td class="wrap">{r.reason}</td>
                    <td><Status status={r.status} /></td>
                    <td>{r.decided_by_name ?? ""}</td>
                    <td>
                      <span class="actions">
                        <Show when={r.status === "draft"}>
                          <button type="button" class="primary small" onClick={() => run(() => api(`/leave/${r.id}/submit`, {}), "Request sent for approval.")}>Submit</button>
                        </Show>
                        <Show when={r.status === "draft" || r.status === "pending"}>
                          <button type="button" class="small" onClick={() => run(() => api(`/leave/${r.id}/cancel`, {}), "Request cancelled.")}>Cancel</button>
                        </Show>
                      </span>
                    </td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
