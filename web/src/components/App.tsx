import { createSignal, For, Match, onSettled, Show, Switch } from "solid-js";
import { api, ROLE_LABEL, type User } from "../lib/api";
import Admin from "./Admin";
import Approvals from "./Approvals";
import Assistant from "./Assistant";
import Dashboard from "./Dashboard";
import Holidays from "./Holidays";
import Leave from "./Leave";
import People from "./People";

const LINKS = [
  { page: "dashboard", href: "/", label: "Dashboard", roles: ["employee", "manager", "hr", "admin"] },
  { page: "leave", href: "/leave/", label: "My leave", roles: ["employee", "manager", "hr", "admin"] },
  { page: "approvals", href: "/approvals/", label: "Approvals", roles: ["manager", "hr", "admin"] },
  { page: "people", href: "/people/", label: "People", roles: ["manager", "hr", "admin"] },
  { page: "holidays", href: "/holidays/", label: "Holidays", roles: ["employee", "manager", "hr", "admin"] },
  { page: "assistant", href: "/assistant/", label: "Assistant", roles: ["employee", "manager", "hr", "admin"] },
  { page: "admin", href: "/admin/", label: "Admin", roles: ["admin"] },
];

export default function App(props: { page: string }) {
  const [me, setMe] = createSignal<User | null>(null);
  onSettled(() => {
    api<User>("/me").then(setMe, () => {});
  });
  const signOut = async () => {
    await api("/logout", {});
    location.href = "/login/";
  };
  const allowed = (user: User) => LINKS.some((l) => l.page === props.page && l.roles.includes(user.role));

  return (
    <Show when={me()} fallback={<p class="muted pad">Loading…</p>}>
      {(user) => (
        <div class="shell">
          <nav aria-label="Main">
            <strong class="brand">HR Portal</strong>
            <For each={LINKS.filter((l) => l.roles.includes(user().role))}>
              {(l) => (
                <a href={l.href} aria-current={l.page === props.page ? "page" : undefined}>
                  {l.label}
                </a>
              )}
            </For>
            <div class="who">
              <span>{user().name}</span>
              <span class="muted">
                {ROLE_LABEL[user().role]} · {user().team}
              </span>
              <button type="button" onClick={signOut}>Sign out</button>
            </div>
          </nav>
          <main>
            <Show when={allowed(user())} fallback={<p class="error">Your role does not have access to this page.</p>}>
              <Switch>
                <Match when={props.page === "dashboard"}><Dashboard me={user()} /></Match>
                <Match when={props.page === "leave"}><Leave /></Match>
                <Match when={props.page === "approvals"}><Approvals /></Match>
                <Match when={props.page === "people"}><People me={user()} /></Match>
                <Match when={props.page === "holidays"}><Holidays /></Match>
                <Match when={props.page === "assistant"}><Assistant /></Match>
                <Match when={props.page === "admin"}><Admin /></Match>
              </Switch>
            </Show>
          </main>
        </div>
      )}
    </Show>
  );
}
