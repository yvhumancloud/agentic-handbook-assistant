import { createSignal, For, Show } from "solid-js";
import { api, day, form, useLoad, type LeaveRequest } from "../lib/api";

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
      <h1>My leave</h1>
      <form class="card grid" onSubmit={apply}>
        <h2>Apply for leave</h2>
        <label>From<input name="start" type="date" required /></label>
        <label>To<input name="end" type="date" required /></label>
        <label>Type<select name="kind"><option>PTO</option><option>Sick</option></select></label>
        <label class="wide">Reason (optional)<input name="reason" maxlength="200" /></label>
        <button class="primary" type="submit">Send request</button>
      </form>
      <p class="ok" role="status">{notice()}</p>
      <p class="error" role="alert">{problem() || error()}</p>
      <section class="card">
        <h2>My requests</h2>
        <table>
          <thead><tr><th>#</th><th>Type</th><th>From</th><th>To</th><th>Days</th><th>Reason</th><th>Status</th><th>Decided by</th><th></th></tr></thead>
          <tbody>
            <For each={data()?.mine ?? []} fallback={<tr><td colspan="9" class="muted">No requests yet.</td></tr>}>
              {(r) => (
                <tr>
                  <td>{r.id}</td><td>{r.kind}</td><td>{day(r.start)}</td><td>{day(r.end)}</td><td>{r.days}</td><td>{r.reason}</td>
                  <td><span class={["badge", r.status]}>{r.status}</span></td>
                  <td>{r.decided_by_name ?? ""}</td>
                  <td class="actions">
                    <Show when={r.status === "draft"}>
                      <button type="button" class="primary" onClick={() => run(() => api(`/leave/${r.id}/submit`, {}), "Request sent for approval.")}>Submit</button>
                    </Show>
                    <Show when={r.status === "draft" || r.status === "pending"}>
                      <button type="button" onClick={() => run(() => api(`/leave/${r.id}/cancel`, {}), "Request cancelled.")}>Cancel</button>
                    </Show>
                  </td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </section>
    </>
  );
}
