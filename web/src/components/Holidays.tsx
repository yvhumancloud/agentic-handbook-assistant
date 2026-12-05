import { For } from "solid-js";
import { useLoad } from "../lib/api";

type Holiday = { date: string; name: string };

const part = (iso: string, options: Intl.DateTimeFormatOptions) => new Date(iso + "T00:00:00").toLocaleDateString("en-GB", options);
const todayIso = new Date().toLocaleDateString("en-CA"); // local YYYY-MM-DD

export default function Holidays() {
  const year = new Date().getFullYear();
  const [thisYear, error] = useLoad<Holiday[]>(`/holidays/${year}`);
  const [nextYear] = useLoad<Holiday[]>(`/holidays/${year + 1}`);
  const table = (title: number, rows: () => Holiday[] | null) => (
    <section class="card">
      <h2>{title} <span class="count">{(rows() ?? []).length}</span></h2>
      <ul class="plain rows">
        <For each={rows() ?? []} fallback={<li class="empty">No holidays listed.</li>}>
          {(h) => (
            <li class={{ past: h.date < todayIso }}>
              <span class="date-tile" aria-hidden="true"><small>{part(h.date, { month: "short" })}</small>{part(h.date, { day: "numeric" })}</span>
              <span class="grow">
                <span class="person-name">{h.name}</span>
                <span class="person-sub">{part(h.date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</span>
              </span>
            </li>
          )}
        </For>
      </ul>
    </section>
  );
  return (
    <>
      <header class="page-head">
        <div><h1>Public holidays</h1><p class="muted">Company holidays for this year and next.</p></div>
      </header>
      <p class="error" role="alert">{error()}</p>
      <div class="two">
        {table(year, thisYear)}
        {table(year + 1, nextYear)}
      </div>
    </>
  );
}
