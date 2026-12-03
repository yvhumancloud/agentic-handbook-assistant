import { For } from "solid-js";
import { day, useLoad } from "../lib/api";

type Holiday = { date: string; name: string };

export default function Holidays() {
  const year = new Date().getFullYear();
  const [thisYear, error] = useLoad<Holiday[]>(`/holidays/${year}`);
  const [nextYear] = useLoad<Holiday[]>(`/holidays/${year + 1}`);
  const table = (title: number, rows: () => Holiday[] | null) => (
    <section class="card">
      <h2>{title}</h2>
      <table>
        <tbody>
          <For each={rows() ?? []}>
            {(h) => (
              <tr>
                <td>{day(h.date)}</td>
                <td>{new Date(h.date + "T00:00:00").toLocaleDateString("en-GB", { weekday: "long" })}</td>
                <td>{h.name}</td>
              </tr>
            )}
          </For>
        </tbody>
      </table>
    </section>
  );
  return (
    <>
      <h1>Public holidays</h1>
      <p class="error" role="alert">{error()}</p>
      {table(year, thisYear)}
      {table(year + 1, nextYear)}
    </>
  );
}
