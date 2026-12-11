import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
type User = {
  id: string;
  userName: string;
  displayName?: string;
  active: boolean;
  externalId?: string;
  groups: { value: string; display: string }[];
  meta: { version: string; lastModified: string };
};
type Group = {
  id: string;
  displayName: string;
  members: { value: string }[];
  meta: { version: string };
};
type Me = {
  tenant: string;
  user: User;
  admin: boolean;
  csrf: string;
  expires: number;
};
type Event = {
  seq: number;
  at: string;
  actor: string;
  action: string;
  resource_id: string;
  detail: { revoked_sessions?: number };
};
type Workspace = {
  users: User[];
  groups: Group[];
  audit: Event[];
  sessions: number;
  base_url: string;
  member?: boolean;
  message?: string;
};
type Config = { tenants: { id: string; label: string; issuer: string }[] };
type Tab = "Directory" | "Access groups" | "Activity" | "Connection";
const patchSchema = "urn:ietf:params:scim:api:messages:2.0:PatchOp";
class RequestError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
async function request(path: string, init?: RequestInit) {
  const res = await fetch(path, init);
  const data = await res.json();
  if (!res.ok)
    throw new RequestError(data.detail ?? "Request failed.", res.status);
  return data;
}
function App() {
  const [config, setConfig] = useState<Config | null>(null),
    [me, setMe] = useState<Me | null>(null),
    [data, setData] = useState<Workspace | null>(null);
  const [tab, setTab] = useState<Tab>("Directory"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [filter, setFilter] = useState(""),
    [statusFilter, setStatusFilter] = useState("all"),
    [groupFilter, setGroupFilter] = useState("");
  const [selected, setSelected] = useState<User | null>(null),
    [confirm, setConfirm] = useState(false),
    [notice, setNotice] = useState("");
  async function refresh() {
    const next = await request("/api/me");
    const workspace = await request("/api/workspace");
    setMe({ ...next, admin: next.admin && !workspace.member });
    setData(workspace);
    setSelected((current) =>
      current
        ? ((workspace.users ?? []).find((u: User) => u.id === current.id) ??
          null)
        : null,
    );
    return next;
  }
  useEffect(() => {
    request("/api/config")
      .then(setConfig)
      .catch((e) => setError(e.message));
    refresh().catch(() => {
      setMe(null);
      setData(null);
    });
    const q = new URLSearchParams(location.search).get("signin");
    if (q)
      setError(
        q === "denied"
          ? "Your identity was verified, but this directory has not granted application access."
          : "Sign-in could not be verified. Start a new sign-in.",
      );
  }, []);
  async function act(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      if (e instanceof RequestError && e.status === 401) {
        setMe(null);
        setData(null);
      }
      setError(
        e instanceof Error ? e.message : "Unable to complete the request.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function mutate(
    kind: string,
    id: string,
    version: string,
    operations: unknown[],
  ) {
    if (!me) return;
    await request(`/api/resources/${kind}/${id}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/scim+json",
        "X-CSRF-Token": me.csrf,
        "If-Match": version,
      },
      body: JSON.stringify({ schemas: [patchSchema], Operations: operations }),
    });
    await refresh();
  }
  const org = config?.tenants.find((t) => t.id === me?.tenant);
  const users = data?.users ?? [];
  const visible = users.filter(
    (u) =>
      [u.userName, u.displayName]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()) &&
      (statusFilter === "all" || u.active === (statusFilter === "active")) &&
      (!groupFilter || u.groups.some((g) => g.value === groupFilter)),
  );
  if (!me)
    return (
      <div className="signin">
        <div className="signin-story">
          <a className="brand" href="/">
            Roster
          </a>
          <p className="eyebrow">IDENTITY / LIFECYCLE</p>
          <h1>
            The right people.
            <br />
            The right access.
            <br />
            <em>At the right time.</em>
          </h1>
          <p>
            Connect company sign-in to a directory that can grant, change and
            revoke application access.
          </p>
          <div className="story-foot">
            <span>01 / VERIFY IDENTITY</span>
            <span>02 / CHECK DIRECTORY</span>
            <span>03 / GRANT ACCESS</span>
          </div>
        </div>
        <main className="signin-card">
          <span className="local-label">LOCAL REFERENCE APPLICATION</span>
          <h2>Choose your organization</h2>
          <p>
            Continue to the actual local Keycloak sign-in page. Each
            organization has a separate identity realm.
          </p>
          {error && (
            <div role="alert" className="error">
              {error}
            </div>
          )}
          <div className="org-options">
            {config?.tenants.map((t) => (
              <a key={t.id} href={"/auth/" + t.id + "/login"}>
                <span className="org-icon">{t.label[0]}</span>
                <span>
                  <strong>{t.label}</strong>
                  <small>Sign in with Keycloak</small>
                </span>
                <b>↗</b>
              </a>
            ))}
          </div>
          <div className="signin-note">
            <strong>Synthetic accounts. Real protocol flow.</strong>
            <p>
              Demo credentials are generated locally in the private setup file.
              No Okta or Microsoft Entra connection is configured.
            </p>
          </div>
        </main>
      </div>
    );
  return (
    <div className="shell">
      <div className="roster-masthead">
        <a className="brand" href="/">
          Roster
        </a>
        <nav aria-label="Workspace">
          {(
            ["Directory", "Access groups", "Activity", "Connection"] as Tab[]
          ).map((t) => (
            <button
              key={t}
              aria-label={t}
              className={tab === t ? "active" : ""}
              onClick={() => {
                setTab(t);
                setSelected(null);
                setNotice("");
              }}
            >
              {t}
            </button>
          ))}
        </nav>{" "}
        <div className="identity">
          <div>
            <strong>{me.user.displayName}</strong>
            <small>
              {me.admin ? "Directory administrator" : "Workspace member"}
            </small>
          </div>
          <button
            aria-label="Sign out"
            onClick={() =>
              act(async () => {
                await request("/api/logout", {
                  method: "POST",
                  headers: { "X-CSRF-Token": me.csrf },
                });
                setMe(null);
                setData(null);
                location.replace("/");
              })
            }
          >
            Sign out
          </button>
        </div>
      </div>
      <main className="main">
        <div className="content">
          <div className="title-row">
            <div>
              <p className="eyebrow">{org?.label} / LOCAL IDENTITY WORKSPACE</p>
              <h1>
                {tab === "Directory"
                  ? "People"
                  : tab === "Access groups"
                    ? "Access groups"
                    : tab === "Activity"
                      ? "Activity"
                      : "Connection"}
              </h1>
              <p className="subtitle">
                {tab === "Directory"
                  ? "One directory for identity, membership and application access."
                  : tab === "Access groups"
                    ? "Direct user memberships control the protected workspace."
                    : tab === "Activity"
                      ? "Inspect local changes, access revocations and sign-in evidence."
                      : "A tenant-scoped SCIM base URL and a real local OIDC provider."}
              </p>
            </div>
            <button
              className="secondary"
              disabled={busy}
              onClick={() =>
                act(async () => {
                  await refresh();
                  setNotice("Directory refreshed.");
                })
              }
            >
              Refresh directory
            </button>
          </div>
          {error && (
            <div className="error" role="alert">
              {error}
              <button onClick={() => setError("")}>Dismiss</button>
            </div>
          )}
          {notice && (
            <div className="notice" role="status">
              {notice}
              <button className="text-button" onClick={() => setNotice("")}>
                Dismiss update
              </button>
            </div>
          )}
          {!me.admin ? (
            <section className="panel member">
              <h2>You have application access.</h2>
              <p>
                Your Keycloak identity matches an active provisioned user with a
                workspace membership.
              </p>
              <button
                className="primary"
                onClick={() =>
                  act(async () => {
                    await refresh();
                    setNotice("Protected request accepted by the server.");
                  })
                }
              >
                Check protected access
              </button>
              <p className="muted">
                Deactivation or removal from the workspace group terminates this
                application session. This does not sign you out of other
                Keycloak applications.
              </p>
            </section>
          ) : (
            data && (
              <>
                {tab === "Directory" && (
                  <div className="directory-grid">
                    <section
                      className="directory-filters"
                      aria-label="Directory filters"
                    >
                      <h2>Organization</h2>
                      <p className="organization-name">{org?.label}</p>
                      <p className="filter-caption">Synthetic workforce</p>
                      <fieldset>
                        <legend>Status</legend>
                        {[
                          ["all", "All people", users.length],
                          [
                            "active",
                            "Active",
                            users.filter((u) => u.active).length,
                          ],
                          [
                            "inactive",
                            "Inactive",
                            users.filter((u) => !u.active).length,
                          ],
                        ].map(([value, label, count]) => (
                          <label key={value}>
                            <input
                              type="radio"
                              name="directory-status"
                              value={value}
                              checked={statusFilter === value}
                              onChange={() => setStatusFilter(String(value))}
                            />
                            {label} ({count})
                          </label>
                        ))}
                      </fieldset>
                      <label className="group-filter">
                        Access group
                        <select
                          aria-label="Filter access group"
                          value={groupFilter}
                          onChange={(e) => setGroupFilter(e.target.value)}
                        >
                          <option value="">All groups</option>
                          {data.groups.map((g) => (
                            <option key={g.id} value={g.id}>
                              {g.displayName}
                            </option>
                          ))}
                        </select>
                      </label>
                      <p className="filter-caption">
                        {data.groups.length} direct access groups
                        <br />
                        {data.sessions} live application sessions
                      </p>
                      <button
                        className="text-button"
                        onClick={() => {
                          setFilter("");
                          setStatusFilter("all");
                          setGroupFilter("");
                        }}
                      >
                        Reset filters
                      </button>
                      <p className="lifecycle-note">
                        Current directory status and membership are rechecked on
                        every protected request.
                      </p>
                    </section>
                    <section className="panel people">
                      <div className="section-title">
                        <div>
                          <h2>
                            People directory <span>{users.length}</span>
                          </h2>
                          <p>Select a person to review identity and access.</p>
                        </div>
                        <label className="search">
                          <span className="sr-only">Search people</span>
                          <input
                            placeholder="Search people or email"
                            value={filter}
                            onChange={(e) => setFilter(e.target.value)}
                          />
                        </label>
                      </div>
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Person</th>
                              <th>Status</th>
                              <th>Identity mapping</th>
                              <th>Memberships</th>
                              <th />
                            </tr>
                          </thead>
                          <tbody>
                            {!visible.length && (
                              <tr>
                                <td colSpan={5} className="empty-directory">
                                  No people match these filters. Change a filter
                                  or reset the directory view.
                                </td>
                              </tr>
                            )}
                            {visible.map((u) => (
                              <tr
                                key={u.id}
                                className={
                                  selected?.id === u.id ? "selected" : ""
                                }
                              >
                                <td>
                                  <button
                                    className="person"
                                    onClick={() => {
                                      setSelected(u);
                                      setConfirm(false);
                                    }}
                                  >
                                    <span>
                                      <strong>
                                        {u.displayName ?? u.userName}
                                      </strong>
                                      <small>{u.userName}</small>
                                    </span>
                                  </button>
                                </td>
                                <td>
                                  <span
                                    className={
                                      "status " +
                                      (u.active ? "enabled" : "disabled")
                                    }
                                  >
                                    <i />
                                    {u.active ? "Active" : "Inactive"}
                                  </span>
                                </td>
                                <td>
                                  <span className="mapping">
                                    {u.externalId
                                      ? "Linked subject"
                                      : "Not linked"}
                                  </span>
                                </td>
                                <td>
                                  <span className="group-chip">
                                    {u.groups.length} groups
                                  </span>
                                </td>
                                <td>
                                  <button
                                    className="open-person"
                                    aria-label={"Review " + u.displayName}
                                    onClick={() => {
                                      setSelected(u);
                                      setConfirm(false);
                                    }}
                                  >
                                    Review
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <div className="table-foot">
                        {visible.length} of {users.length} people{" "}
                        <span>Changes use optimistic version checks</span>
                      </div>
                    </section>
                    {!selected && (
                      <section className="person-guide">
                        <h2>Select a person</h2>
                        <p>
                          Choose a person in the directory to inspect identity,
                          direct group memberships and application access.
                        </p>
                        <dl>
                          <dt>Identity</dt>
                          <dd>Issuer + immutable subject</dd>
                          <dt>Membership</dt>
                          <dd>Active user + required group</dd>
                          <dt>Application session</dt>
                          <dd>Rechecked by the server</dd>
                        </dl>
                        <p>
                          Keycloak verifies identity. Roster evaluates access.
                        </p>
                      </section>
                    )}
                    {selected && (
                      <section className="panel detail">
                        <div className="section-title">
                          <p className="eyebrow">PERSON DETAILS</p>
                          <button
                            aria-label="Close person"
                            onClick={() => setSelected(null)}
                          >
                            Close
                          </button>
                        </div>

                        <h2>{selected.displayName}</h2>
                        <p className="muted">{selected.userName}</p>
                        <dl>
                          <dt>Directory status</dt>
                          <dd>{selected.active ? "Active" : "Inactive"}</dd>
                          <dt>Provisioned ID</dt>
                          <dd>
                            <code>{selected.id}</code>
                          </dd>
                          <dt>OIDC subject</dt>
                          <dd>
                            <code>
                              {selected.externalId ?? "No subject mapping"}
                            </code>
                          </dd>
                          <dt>Version</dt>
                          <dd>{selected.meta.version}</dd>
                        </dl>
                        <h3>Group memberships</h3>
                        {selected.groups.map((g) => (
                          <p className="membership" key={g.value}>
                            {g.display}
                          </p>
                        ))}
                        <div className="lifecycle-action">
                          <h3>
                            {selected.active
                              ? "Deactivate this identity"
                              : "Restore directory status"}
                          </h3>
                          <p>
                            {selected.active
                              ? "Revokes current application sessions. The Keycloak identity and other applications remain unchanged."
                              : "Re-enables the directory record. Revoked sessions stay revoked; a fresh sign-in is required."}
                          </p>
                          {confirm ? (
                            <div className="confirm-actions">
                              <button
                                className={
                                  selected.active ? "danger" : "primary"
                                }
                                disabled={busy}
                                onClick={() =>
                                  act(async () => {
                                    const current = selected;
                                    await mutate(
                                      "Users",
                                      current.id,
                                      current.meta.version,
                                      [
                                        {
                                          op: "replace",
                                          path: "active",
                                          value: !current.active,
                                        },
                                      ],
                                    );
                                    setSelected(null);
                                    setConfirm(false);
                                    setNotice(
                                      current.active
                                        ? "Identity deactivated. Application sessions revoked."
                                        : "Identity reactivated. Fresh sign-in required.",
                                    );
                                  })
                                }
                              >
                                Confirm{" "}
                                {selected.active
                                  ? "deactivation"
                                  : "reactivation"}
                              </button>
                              <button
                                className="secondary"
                                onClick={() => setConfirm(false)}
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <button
                              className={
                                selected.active ? "danger-outline" : "primary"
                              }
                              onClick={() => setConfirm(true)}
                            >
                              {selected.active
                                ? "Deactivate identity"
                                : "Reactivate identity"}
                            </button>
                          )}
                        </div>
                      </section>
                    )}
                  </div>
                )}
                {tab === "Access groups" && (
                  <div className="groups-grid">
                    {data.groups.map((g) => (
                      <section className="panel group-card" key={g.id}>
                        <div className="section-title">
                          <span className="count">
                            {g.members.length} members
                          </span>
                        </div>
                        <h2>{g.displayName}</h2>
                        <p className="muted">
                          Membership is a directory decision. Removing workspace
                          membership revokes affected application sessions.
                        </p>
                        <div className="group-people">
                          {users.map((u) => {
                            const has = g.members.some((m) => m.value === u.id);
                            return (
                              <div key={u.id}>
                                <div>
                                  <strong>{u.displayName}</strong>
                                  <small>
                                    {u.active
                                      ? "Active identity"
                                      : "Inactive identity"}
                                  </small>
                                </div>
                                <button
                                  className={
                                    has
                                      ? "member-toggle remove"
                                      : "member-toggle"
                                  }
                                  disabled={busy}
                                  aria-label={
                                    (has ? "Remove " : "Add ") +
                                    u.displayName +
                                    " " +
                                    g.displayName
                                  }
                                  onClick={() =>
                                    act(async () => {
                                      await mutate(
                                        "Groups",
                                        g.id,
                                        g.meta.version,
                                        has
                                          ? [
                                              {
                                                op: "remove",
                                                path: `members[value eq "${u.id}"]`,
                                              },
                                            ]
                                          : [
                                              {
                                                op: "add",
                                                path: "members",
                                                value: [{ value: u.id }],
                                              },
                                            ],
                                      );
                                      setNotice("Group membership updated.");
                                    })
                                  }
                                >
                                  {has ? "Remove" : "Add"}
                                </button>
                              </div>
                            );
                          })}
                        </div>
                        <code className="group-id">{g.id}</code>
                      </section>
                    ))}
                  </div>
                )}
                {tab === "Activity" && (
                  <section className="panel">
                    <div className="section-title">
                      <div>
                        <h2>Lifecycle evidence</h2>
                        <p>
                          Latest 200 local events. Provisioning tokens and
                          passwords are never included.
                        </p>
                      </div>
                      <a className="secondary" href="/api/evidence" download>
                        Export JSON
                      </a>
                    </div>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Event</th>
                            <th>Actor</th>
                            <th>Resource ID</th>
                            <th>Sessions revoked</th>
                            <th>Time (UTC)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.audit.map((e) => (
                            <tr key={e.seq}>
                              <td>
                                <strong className="event-action">
                                  {e.action}
                                </strong>
                                <small className="event-seq">
                                  EVENT {String(e.seq).padStart(3, "0")}
                                </small>
                              </td>
                              <td>
                                <span className="actor">{e.actor}</span>
                              </td>
                              <td>
                                <code>{e.resource_id}</code>
                              </td>
                              <td>{e.detail.revoked_sessions ?? "—"}</td>
                              <td className="time">
                                {e.at.slice(0, 19).replace("T", " ")}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                )}
                {tab === "Connection" && (
                  <div className="connection-grid">
                    <section className="panel">
                      <span className="protocol-label">
                        SCIM 2.0 / DOCUMENTED SUBSET
                      </span>
                      <h2>Directory provisioning endpoint</h2>
                      <p>
                        Use a generated credential scoped to this organization.
                        Credentials are stored only in the private local setup
                        file.
                      </p>
                      <code className="endpoint">{data.base_url}</code>
                      <div className="capabilities">
                        <span>Users + Groups</span>
                        <span>Atomic PATCH</span>
                        <span>ETag checks</span>
                        <span>Equality filters</span>
                        <span>Pagination</span>
                        <span>Session revocation</span>
                      </div>
                      <p className="muted">
                        Bulk, sorting, password changes, nested groups, custom
                        extensions and general SCIM filter expressions are
                        outside this implementation. No Okta or Entra
                        certification is claimed.
                      </p>
                    </section>
                    <section className="panel">
                      <span className="protocol-label">
                        OPENID CONNECT / KEYCLOAK
                      </span>
                      <h2>Verified sign-in, separate access</h2>
                      <p>
                        The local Keycloak server authenticates the person.
                        Roster decides whether that verified identity can enter
                        this application.
                      </p>
                      <code className="endpoint">{org?.issuer}</code>
                      <p className="muted">
                        Identity mapping uses the issuer and immutable subject,
                        not an email match. Passwords and provider tokens are
                        not stored in the application session.
                      </p>
                      <div className="connected-note">
                        <i className="dot" /> Local Keycloak 26.8.2
                      </div>
                    </section>
                  </div>
                )}
              </>
            )
          )}
          <footer>
            <span>
              Roster <b>·</b> Identity is verified. Access is evaluated.
            </span>
            <a
              href="https://github.com/SemmAlexx/roster"
              target="_blank"
              rel="noreferrer"
            >
              Source & scope
            </a>
          </footer>
        </div>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
