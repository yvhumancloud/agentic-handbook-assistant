import { createSignal, For } from "solid-js";
import { api, day, useLoad, type LeaveRequest } from "../lib/api";

export default function Approvals() {
  const [data, error, reload] = useLoad<{ others: LeaveRequest[] }>("/leave");
  const [problem, setProblem] = createSignal("");
  const decide = async (id: number, decision: string) => {
    setProblem("");
    try {
      await api(`/leave/${id}/decide`, { decision });
      await reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const waiting = () => (data()?.others ?? []).filter((r) => r.can_decide);
  const rest = () => (data()?.others ?? []).filter((r) => !r.can_decide);

  return (
    <>
      <h1>Approvals</h1>
      <p class="error" role="alert">{problem() || error()}</p>
      <section class="card">
        <h2>Waiting for your decision</h2>
        <table>
          <thead><tr><th>#</th><th>Employee</th><th>Team</th><th>Type</th><th>Dates</th><th>Days</th><th>Reason</th><th></th></tr></thead>
          <tbody>
            <For each={waiting()} fallback={<tr><td colspan="8" class="muted">Nothing is waiting.</td></tr>}>
              {(r) => (
                <tr>
                  <td>{r.id}</td><td>{r.name}</td><td>{r.team}</td><td>{r.kind}</td>
                  <td>{day(r.start)} to {day(r.end)}</td><td>{r.days}</td><td>{r.reason}</td>
                  <td class="actions">
                    <button type="button" class="primary" aria-label={`Approve request ${r.id}`} onClick={() => decide(r.id, "approve")}>Approve</button>
                    <button type="button" aria-label={`Reject request ${r.id}`} onClick={() => decide(r.id, "reject")}>Reject</button>
                  </td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </section>
      <section class="card">
        <h2>Other requests you can see</h2>
        <table>
          <thead><tr><th>#</th><th>Employee</th><th>Type</th><th>Dates</th><th>Days</th><th>Status</th><th>Decided by</th></tr></thead>
          <tbody>
            <For each={rest()} fallback={<tr><td colspan="7" class="muted">None.</td></tr>}>
              {(r) => (
                <tr>
                  <td>{r.id}</td><td>{r.name}</td><td>{r.kind}</td><td>{day(r.start)} to {day(r.end)}</td><td>{r.days}</td>
                  <td><span class={["badge", r.status]}>{r.status}</span></td><td>{r.decided_by_name ?? ""}</td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </section>
    </>
  );
}
