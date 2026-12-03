import { For, Show } from "solid-js";
import { day, useLoad, type LeaveRequest, type User } from "../lib/api";

type Summary = {
  pto_taken: number; sick_taken: number; to_decide: number; people: number; away_today: string[];
  my_open: LeaveRequest[]; my_upcoming: LeaveRequest[]; next_holiday: { date: string; name: string } | null;
};

export default function Dashboard(props: { me: User }) {
  const [data, error] = useLoad<Summary>("/dashboard");
  const list = (rows: LeaveRequest[], empty: string) => (
    <ul class="plain">
      <For each={rows} fallback={<li class="muted">{empty}</li>}>
        {(r) => (
          <li>
            {r.kind} · {day(r.start)} to {day(r.end)} · {r.days} working days <span class={["badge", r.status]}>{r.status}</span>
          </li>
        )}
      </For>
    </ul>
  );

  return (
    <>
      <h1>Hello, {props.me.name.split(" ")[0]}</h1>
      <p class="error" role="alert">{error()}</p>
      <Show when={data()}>
        {(d) => (
          <>
            <div class="stats">
              <div class="card"><span class="muted">PTO days taken this year</span><b>{d().pto_taken}</b></div>
              <div class="card"><span class="muted">Sick days taken this year</span><b>{d().sick_taken}</b></div>
              <Show when={props.me.role !== "employee"}>
                <a class="card" href="/approvals/"><span class="muted">Requests waiting for you</span><b>{d().to_decide}</b></a>
                <a class="card" href="/people/"><span class="muted">People you can see</span><b>{d().people}</b></a>
              </Show>
              <div class="card">
                <span class="muted">Next public holiday</span>
                <b class="small">{d().next_holiday ? `${d().next_holiday!.name}, ${day(d().next_holiday!.date)}` : "None listed"}</b>
              </div>
            </div>
            <section class="card"><h2>Your open requests</h2>{list(d().my_open, "Nothing waiting.")}</section>
            <section class="card"><h2>Your upcoming leave</h2>{list(d().my_upcoming, "No approved leave coming up.")}</section>
            <Show when={props.me.role !== "employee"}>
              <section class="card">
                <h2>Away today</h2>
                <p>{d().away_today.join(", ") || "Nobody is on leave today."}</p>
              </section>
            </Show>
          </>
        )}
      </Show>
    </>
  );
}
