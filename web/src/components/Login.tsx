import { createSignal, For } from "solid-js";
import { api, form } from "../lib/api";
import { Icon, Logo } from "./ui";

const DEMO = [
  ["Employee", "asha.rao@example.com", "sky", "leave"],
  ["Manager", "priya.menon@example.com", "violet", "people"],
  ["HR", "neha.kapoor@example.com", "green", "approvals"],
  ["Admin", "dev.malhotra@example.com", "rose", "admin"],
] as const;

const POINTS = [
  "Apply for leave and track every request",
  "Approve your team's time off in one place",
  "Ask the HR assistant about policy, any time",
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
    <div class="login">
      <aside class="login-brand">
        <div class="brand"><Logo /><strong>HR Portal</strong></div>
        <p class="login-tagline">Time off, people and policy, all in one calm place.</p>
        <ul class="plain">
          <For each={POINTS}>{(point) => <li><span class="tick"><Icon name="check" size={14} /></span>{point}</li>}</For>
        </ul>
      </aside>
      <main class="login-main">
        <div class="login-box">
          <h1>Welcome back</h1>
          <p class="muted">Sign in to HR Portal to continue.</p>
          <form class="stack" onSubmit={submit}>
            <label>
              Email
              <input ref={(el) => (email = el)} name="email" type="email" autocomplete="username" placeholder="you@example.com" required />
            </label>
            <label>
              Password
              <input ref={(el) => (password = el)} name="password" type="password" autocomplete="current-password" required />
            </label>
            <p class="error" role="alert">{error()}</p>
            <button class="primary big" type="submit">Sign in</button>
          </form>
          <section class="demo">
            <h2>Demo accounts</h2>
            <p class="muted">Seeded data, all with the password <code>demo1234</code>. Click one to fill the form.</p>
            <div class="demo-grid">
              <For each={DEMO}>
                {([role, address, tone, icon]) => (
                  <button type="button" class="demo-card" aria-label={`${role}: ${address}`}
                    onClick={() => { email.value = address; password.value = "demo1234"; }}>
                    <span class={["tile", `t-${tone}`]}><Icon name={icon} /></span>
                    <span><strong>{role}</strong><span class="person-sub">{address}</span></span>
                  </button>
                )}
              </For>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
