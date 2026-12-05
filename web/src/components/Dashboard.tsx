import { For, Show } from "solid-js";
import { day, useLoad, type LeaveRequest, type User } from "../lib/api";
import { Avatar, Icon, Status } from "./ui";

type Summary = {
  pto_taken: number; sick_taken: number; to_decide: number; people: number; away_today: string[];
  my_open: LeaveRequest[]; my_upcoming: LeaveRequest[]; next_holiday: { date: string; name: string } | null;
};

const today = () => new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const share = (part: number, total: number) => `${total ? (part / total) * 100 : 0}%`;

export default function Dashboard(props: { me: User }) {
  const [data, error] = useLoad<Summary>("/dashboard");
  const list = (rows: LeaveRequest[], empty: string) => (
    <ul class="plain rows">
      <For each={rows} fallback={<li class="empty">{empty}</li>}>
        {(r) => (
          <li>
            <span class={["tile", r.kind === "Sick" ? "t-rose" : "t-indigo"]}><Icon name={r.kind === "Sick" ? "sick" : "pto"} /></span>
            <span class="grow">
              <span class="person-name">{r.kind} · {r.days} working days</span>
              <span class="person-sub">{day(r.start)} to {day(r.end)}</span>
            </span>
            <Status status={r.status} />
          </li>
        )}
      </For>
    </ul>
  );

  return (
    <>
      <header class="page-head">
        <div>
          <p class="eyebrow">{today()}</p>
          <h1>Hello, {props.me.name.split(" ")[0]}</h1>
          <p class="muted">Here is your time off at a glance.</p>
        </div>
        <a class="btn primary" href="/leave/"><Icon name="plus" size={16} />Apply for leave</a>
      </header>
      <p class="error" role="alert">{error()}</p>
      <Show when={data()}>
        {(d) => (
          <>
            <div class="stats">
              <div class="card stat">
                <span class="tile t-indigo"><Icon name="pto" size={20} /></span>
                <span class="muted">PTO days taken this year</span><b>{d().pto_taken}</b>
              </div>
              <div class="card stat">
                <span class="tile t-rose"><Icon name="sick" size={20} /></span>
                <span class="muted">Sick days taken this year</span><b>{d().sick_taken}</b>
              </div>
              <Show when={props.me.role !== "employee"}>
                <a class="card stat" href="/approvals/">
                  <span class="tile t-amber"><Icon name="inbox" size={20} /></span>
                  <span class="muted">Requests waiting for you</span><b>{d().to_decide}</b>
                </a>
                <a class="card stat" href="/people/">
                  <span class="tile t-green"><Icon name="people" size={20} /></span>
                  <span class="muted">People you can see</span><b>{d().people}</b>
                </a>
              </Show>
              <div class="card stat">
                <span class="tile t-sky"><Icon name="flag" size={20} /></span>
                <span class="muted">Next public holiday</span>
                <b class="small">{d().next_holiday ? `${d().next_holiday!.name}, ${day(d().next_holiday!.date)}` : "None listed"}</b>
              </div>
            </div>
            <section class="card">
              <h2>Time off taken this year</h2>
              <div class="split" aria-hidden="true">
                <span class="pto" style={{ width: share(d().pto_taken, d().pto_taken + d().sick_taken) }} />
                <span class="sick" style={{ width: share(d().sick_taken, d().pto_taken + d().sick_taken) }} />
              </div>
              <p class="legend">
                <span><i class="pto" />PTO <strong>{d().pto_taken}</strong> days</span>
                <span><i class="sick" />Sick <strong>{d().sick_taken}</strong> days</span>
                <span class="muted">{d().pto_taken + d().sick_taken} days in total</span>
              </p>
            </section>
            <div class="two">
              <section class="card"><h2>Your open requests</h2>{list(d().my_open, "Nothing waiting.")}</section>
              <section class="card"><h2>Your upcoming leave</h2>{list(d().my_upcoming, "No approved leave coming up.")}</section>
            </div>
            <Show when={props.me.role !== "employee"}>
              <section class="card">
                <h2>Away today</h2>
                <Show when={d().away_today.length} fallback={<p class="empty">Nobody is on leave today.</p>}>
                  <p class="away"><For each={d().away_today}>{(name) => <span class="pill"><Avatar name={name} size="sm" />{name}</span>}</For></p>
                </Show>
              </section>
            </Show>
          </>
        )}
      </Show>
    </>
  );
}
