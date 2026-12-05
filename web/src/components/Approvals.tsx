import { createSignal, For } from "solid-js";
import { api, day, useLoad, type LeaveRequest } from "../lib/api";
import { Person, Status } from "./ui";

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
      <header class="page-head">
        <div><h1>Approvals</h1><p class="muted">Leave requests from the people you look after.</p></div>
      </header>
      <p class="error" role="alert">{problem() || error()}</p>
      <section class="card flush">
        <h2>Waiting for your decision <span class="count">{waiting().length}</span></h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>#</th><th>Employee</th><th>Type</th><th>Dates</th><th class="num">Days</th><th>Reason</th><th></th></tr></thead>
            <tbody>
              <For each={waiting()} fallback={<tr><td colspan="7" class="empty">Nothing is waiting. You are all caught up.</td></tr>}>
                {(r) => (
                  <tr>
                    <td class="id">{r.id}</td><td><Person name={r.name} sub={r.team} /></td><td>{r.kind}</td>
                    <td>{day(r.start)} to {day(r.end)}</td><td class="num">{r.days}</td><td class="wrap">{r.reason}</td>
                    <td>
                      <span class="actions">
                        <button type="button" class="primary small" aria-label={`Approve request ${r.id}`} onClick={() => decide(r.id, "approve")}>Approve</button>
                        <button type="button" class="small danger" aria-label={`Reject request ${r.id}`} onClick={() => decide(r.id, "reject")}>Reject</button>
                      </span>
                    </td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </div>
      </section>
      <section class="card flush">
        <h2>Other requests you can see</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>#</th><th>Employee</th><th>Type</th><th>Dates</th><th class="num">Days</th><th>Status</th><th>Decided by</th></tr></thead>
            <tbody>
              <For each={rest()} fallback={<tr><td colspan="7" class="empty">None.</td></tr>}>
                {(r) => (
                  <tr>
                    <td class="id">{r.id}</td><td><Person name={r.name} sub={r.team} /></td><td>{r.kind}</td>
                    <td>{day(r.start)} to {day(r.end)}</td><td class="num">{r.days}</td>
                    <td><Status status={r.status} /></td><td>{r.decided_by_name ?? ""}</td>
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
