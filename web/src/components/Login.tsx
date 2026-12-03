import { createSignal, For } from "solid-js";
import { api, form } from "../lib/api";

const DEMO = [
  ["Employee", "asha.rao@example.com"],
  ["Manager", "priya.menon@example.com"],
  ["HR", "neha.kapoor@example.com"],
  ["Admin", "dev.malhotra@example.com"],
];

export default function Login() {
  const [error, setError] = createSignal("");
  let email!: HTMLInputElement;
  let password!: HTMLInputElement;

  const submit = async (e: SubmitEvent) => {
    try {
      await api("/login", form(e));
      location.href = "/";
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <main class="login">
      <h1>HR Portal</h1>
      <form class="card stack" onSubmit={submit}>
        <label>
          Email
          <input ref={(el) => (email = el)} name="email" type="email" autocomplete="username" required />
        </label>
        <label>
          Password
          <input ref={(el) => (password = el)} name="password" type="password" autocomplete="current-password" required />
        </label>
        <p class="error" role="alert">{error()}</p>
        <button class="primary" type="submit">Sign in</button>
      </form>
      <section class="card">
        <h2>Demo accounts</h2>
        <p class="muted">Seeded data, all with the password <code>demo1234</code>. Click one to fill the form.</p>
        <ul class="plain">
          <For each={DEMO}>
            {([role, address]) => (
              <li>
                <button type="button" class="link" onClick={() => { email.value = address; password.value = "demo1234"; }}>
                  {role}: {address}
                </button>
              </li>
            )}
          </For>
        </ul>
      </section>
    </main>
  );
}
