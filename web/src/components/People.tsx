import { For } from "solid-js";
import { useLoad, type Person as PersonRow, type User } from "../lib/api";
import { Person, RoleChip } from "./ui";

export default function People(props: { me: User }) {
  const [data, error] = useLoad<PersonRow[]>("/people");
  return (
    <>
      <header class="page-head">
        <div>
          <h1>{props.me.role === "manager" ? "My team" : "People"}</h1>
          <p class="muted">
            {props.me.role === "manager" ? "You and your direct reports." : "Everyone in the company."}
          </p>
        </div>
        <span class="count big">{(data() ?? []).length} people</span>
      </header>
      <p class="error" role="alert">{error()}</p>
      <section class="card flush">
        <div class="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>ID</th><th>Role</th><th>Team</th><th>Manager</th><th class="num">PTO taken</th><th class="num">Sick taken</th></tr></thead>
            <tbody>
              <For each={data() ?? []}>
                {(p) => (
                  <tr class={{ inactive: !p.active }}>
                    <td><Person name={p.name} sub={p.email} /></td><td class="id">{p.id}</td><td><RoleChip role={p.role} /></td><td>{p.team}</td>
                    <td>{p.manager ?? ""}</td><td class="num">{p.pto_taken}</td><td class="num">{p.sick_taken}</td>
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
