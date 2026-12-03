import { createSignal, For } from "solid-js";
import { api, form, ROLE_LABEL, useLoad, type Person, type Role } from "../lib/api";

const ROLES = Object.keys(ROLE_LABEL) as Role[];

export default function Admin() {
  const [people, error, reload] = useLoad<Person[]>("/people");
  const [notice, setNotice] = createSignal("");
  const [problem, setProblem] = createSignal("");
  const managers = () => (people() ?? []).filter((p) => p.role === "manager");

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
  const create = (e: SubmitEvent) => {
    const target = e.currentTarget as HTMLFormElement;
    const values = form(e);
    run(async () => { await api("/people", values); target.reset(); }, `${values.name} added. Their password is demo1234.`);
  };
  const save = (id: string, e: SubmitEvent) => {
    const values = form(e);
    run(() => api(`/people/${id}`, { ...values, active: values.active === "on" }, "PUT"), `${id} updated.`);
  };
  const managerOptions = (current: string | null) => (
    <>
      <option value="">None</option>
      <For each={managers()}>{(m) => <option value={m.id} selected={m.id === current}>{m.name}</option>}</For>
    </>
  );

  return (
    <>
      <h1>Admin</h1>
      <form class="card grid" onSubmit={create}>
        <h2>Add a user</h2>
        <label>Full name<input name="name" maxlength="80" required /></label>
        <label>Role<select name="role"><For each={ROLES}>{(r) => <option value={r}>{ROLE_LABEL[r]}</option>}</For></select></label>
        <label>Team<input name="team" maxlength="40" required /></label>
        <label>Manager<select name="manager_id">{managerOptions(null)}</select></label>
        <button class="primary" type="submit">Add user</button>
      </form>
      <p class="ok" role="status">{notice()}</p>
      <p class="error" role="alert">{problem() || error()}</p>
      <section class="card">
        <h2>Users</h2>
        <table>
          <thead><tr><th>ID</th><th>Name</th><th>Role</th><th>Team</th><th>Manager</th><th>Active</th><th></th></tr></thead>
          <tbody>
            <For each={people() ?? []}>
              {(p) => (
                <tr class={{ inactive: !p.active }}>
                  <td>{p.id}</td>
                  <td>{p.name}<br /><span class="muted">{p.email}</span></td>
                  <td>
                    <select name="role" form={`u-${p.id}`} aria-label={`Role of ${p.name}`}>
                      <For each={ROLES}>{(r) => <option value={r} selected={r === p.role}>{ROLE_LABEL[r]}</option>}</For>
                    </select>
                  </td>
                  <td><input name="team" form={`u-${p.id}`} value={p.team} maxlength="40" required aria-label={`Team of ${p.name}`} /></td>
                  <td><select name="manager_id" form={`u-${p.id}`} aria-label={`Manager of ${p.name}`}>{managerOptions(p.manager_id)}</select></td>
                  <td><input name="active" form={`u-${p.id}`} type="checkbox" checked={!!p.active} aria-label={`${p.name} is active`} /></td>
                  <td><form id={`u-${p.id}`} onSubmit={(e) => save(p.id, e)}><button type="submit">Save</button></form></td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </section>
    </>
  );
}
