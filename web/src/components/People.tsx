import { For } from "solid-js";
import { ROLE_LABEL, useLoad, type Person, type User } from "../lib/api";

export default function People(props: { me: User }) {
  const [data, error] = useLoad<Person[]>("/people");
  return (
    <>
      <h1>{props.me.role === "manager" ? "My team" : "People"}</h1>
      <p class="muted">
        {props.me.role === "manager" ? "You and your direct reports." : "Everyone in the company."}
      </p>
      <p class="error" role="alert">{error()}</p>
      <section class="card">
        <table>
          <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Team</th><th>Manager</th><th>PTO taken</th><th>Sick taken</th></tr></thead>
          <tbody>
            <For each={data() ?? []}>
              {(p) => (
                <tr class={{ inactive: !p.active }}>
                  <td>{p.id}</td><td>{p.name}</td><td>{p.email}</td><td>{ROLE_LABEL[p.role]}</td><td>{p.team}</td>
                  <td>{p.manager ?? ""}</td><td>{p.pto_taken}</td><td>{p.sick_taken}</td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </section>
    </>
  );
}
