import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowUpRight,
  Box,
  Check,
  CircuitBoard,
  Clock3,
  Database,
  FileText,
  Folder,
  FolderOpen,
  Layers3,
  Monitor,
  Plus,
  Radio,
  ScanLine,
  Search,
  Server,
  Trash2,
  Workflow,
  X,
} from "lucide-react";
import {
  fromRecord,
  listProjects,
  message,
  deleteProject,
} from "./services/api";
import { useDesk } from "./store";
import type { Project } from "./model";
export function Mark() {
  return (
    <svg
      viewBox="0 0 40 40"
      width="35"
      height="35"
      fill="none"
      aria-hidden="true"
    >
      <path
        fill="var(--lime)"
        d="M2 31V13l8-5v18l9 6-8 5zM12 7l8-5 18 11v18l-8 5V18z"
      />
      <path fill="var(--lime)" d="m13 12 14 9v13l-7-5V18z" />
    </svg>
  );
}
export function Brand() {
  return (
    <Link to="/" className="brand">
      <Mark />
      NIRMAAN
    </Link>
  );
}
export function Header({ library = false }: { library?: boolean }) {
  return (
    <header className="global">
      <Brand />
      <span className="brandRule" />
      <nav>
        <Link className={!library ? "current" : ""} to="/">
          Workspace
        </Link>
        <Link className={library ? "current" : ""} to="/examples">
          Example library
        </Link>
      </nav>
      <span className="device">
        <span className="dot" /> Local workspace
      </span>
    </header>
  );
}
const glyphs = {
  client: Monitor,
  service: Server,
  storage: Database,
  worker: Layers3,
};
export function Drawing({ p }: { p: Project }) {
  const active = "api",
    W = 142,
    H = 68;
  const ns = p.nodes.map((n) => ({ ...n, px: n.x * 0.83, py: n.y * 0.94 }));
  if (!ns.length)
    return (
      <div className="drawing emptyDrawing">
        <Workflow />
        <span>Architecture pending</span>
      </div>
    );
  const left = Math.min(...ns.map((n) => n.px)) - 32,
    top = Math.min(...ns.map((n) => n.py)) - 27;
  const width = Math.max(...ns.map((n) => n.px)) + W + 32 - left,
    height = Math.max(...ns.map((n) => n.py)) + H + 30 - top;
  return (
    <div className="drawing">
      <div className="drawingHead">
        <span>
          <ScanLine size={15} /> SYSTEM ARCHITECTURE
        </span>
        <span>LR</span>
      </div>
      <svg
        className="schematic"
        role="img"
        aria-label={p.name + " architecture preview"}
        viewBox={[left, top, width, height].join(" ")}
      >
        {p.wires.map((e) => {
          const a = ns.find((n) => n.id === e.from)!,
            b = ns.find((n) => n.id === e.to)!;
          if (!a || !b) return null;
          const x = a.px + W,
            y = a.py + H / 2,
            z = b.px,
            t = b.py + H / 2,
            m = (x + z) / 2;
          return (
            <g key={e.from + e.to}>
              <path
                d={`M${x} ${y} H${m} V${t} H${z}`}
                stroke="var(--lime)"
                fill="none"
                strokeWidth="1.5"
              />
              <circle cx={m} cy={y} r="2.3" fill="var(--lime)" />
            </g>
          );
        })}
        {ns.map((n) => {
          const Icon = glyphs[n.kind],
            selected = n.id === active;
          return (
            <g key={n.id} transform={`translate(${n.px} ${n.py})`}>
              <path
                d={`M0 ${H} l6 6 h${W} V6 L${W} 0 v${H}z`}
                fill="var(--surface)"
                stroke={selected ? "var(--lime)" : "var(--muted)"}
              />
              <rect
                width={W}
                height={H}
                fill={selected ? "var(--lime)" : "var(--surface)"}
                stroke={selected ? "var(--lime)" : "var(--muted)"}
              />
              <g color={selected ? "var(--bg)" : "var(--fg)"}>
                <Icon x="12" y="10" width="21" height="21" strokeWidth="1.5" />
                <text
                  x={W - 9}
                  y="21"
                  textAnchor="end"
                  fontSize="8"
                  fill="currentColor"
                  fontFamily="monospace"
                >
                  {n.kind.toUpperCase()}
                </text>
                <text
                  x="12"
                  y="51"
                  fontWeight="600"
                  fontSize="15"
                  fill="currentColor"
                >
                  {n.name.length > 16 ? n.name.slice(0, 15) + "…" : n.name}
                </text>
              </g>
              {[0, W].map((x) => (
                <rect
                  key={x}
                  x={x - 2.5}
                  y={H / 2 - 2.5}
                  width="5"
                  height="5"
                  fill="var(--bg)"
                  stroke="var(--lime)"
                />
              ))}
            </g>
          );
        })}
      </svg>
      <div className="drawingFoot">
        <span>
          {p.nodes.length} NODES <i /> {p.wires.length} CONNECTIONS
        </span>
        <Workflow size={15} />
      </div>
    </div>
  );
}
const rowIcons = [Radio, Layers3, FileText];
export function Dashboard({ library = false }: { library?: boolean }) {
  const { projects, update, remove } = useDesk(),
    nav = useNavigate(),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true),
    [retry, setRetry] = useState(0),
    [query, setQuery] = useState(""),
    [search, setSearch] = useState(false);
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError("");
    listProjects()
      .then((items) => {
        if (!live) return;
        const state = useDesk.getState();
        for (const r of items) {
          const old = state.projects.find((p) => p.id === r.id);
          state.upsert(
            old
              ? {
                  ...old,
                  name: r.name,
                  description: r.description || "",
                  status: r.status,
                  updated:
                    old.updated > r.updated_at ? old.updated : r.updated_at,
                }
              : fromRecord(r),
          );
        }
        for (const p of state.projects)
          if (!p.example && !items.some((r) => r.id === p.id))
            state.remove(p.id);
      })
      .catch((e) => live && setError(message(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [retry]);
  const recent = projects
    .filter((p) => p.opened || !p.example)
    .sort((a, b) => b.updated.localeCompare(a.updated));
  const lastBlueprint = recent.find(
      (p) => p.nodes.length || p.bundle?.diagrams.length,
    ),
    first = lastBlueprint || projects.find((p) => p.id === "relay")!,
    examples = projects.filter((p) => p.example),
    rows = library || !recent.length ? examples : recent;
  function open(p: Project) {
    update(p.id, { opened: true });
    nav("/project/" + p.id);
  }
  return (
    <>
      <Header library={library} />
      <main className="desk">
        <div className="crumb">
          <FolderOpen size={15} /> Personal workspace <span>/</span>{" "}
          {library ? "Library" : "Overview"}
        </div>
        <div className="titleRow">
          <div>
            <h1>
              {library ? "Example library" : "Project desk"}
              <span className="terminal">.</span>
            </h1>
            <p>
              {library
                ? "Open an editable example blueprint."
                : "Your projects, architecture, and implementation blueprints."}
            </p>
          </div>
          <Link className="primary" to="/new">
            <Plus size={18} /> New project
          </Link>
        </div>
        {!library && (
          <section className="hero">
            <div className="heroCopy">
              <div className="eyebrow">
                <span className="limeLine" />
                {lastBlueprint ? "LAST OPENED" : "FEATURED EXAMPLE"}
              </div>
              <h2>{first.name}</h2>
              <p>{first.description || "Project blueprint"}</p>
              <div className="metadata">
                <span>
                  <span className="dot" />
                  {first.status}
                </span>
                <i />
                {first.updated ? (
                  <span>
                    <Clock3 size={13} />
                    {new Date(first.updated).toLocaleDateString()}
                  </span>
                ) : (
                  <span>
                    <Box size={13} /> Example blueprint
                  </span>
                )}
              </div>
              <button className="secondary" onClick={() => open(first)}>
                {lastBlueprint ? "Resume blueprint" : "Open example"}{" "}
                <ArrowUpRight size={16} />
              </button>
            </div>
            <Drawing p={first} />
          </section>
        )}
        <section className="ledger">
          <div className="ledgerHead">
            <h2>
              {library
                ? "Blueprints"
                : recent.length
                  ? "Recent projects"
                  : "Example projects"}{" "}
              <small>{String(rows.length).padStart(2, "0")}</small>
            </h2>
            <button
              className="icon"
              aria-label="Search projects"
              onClick={() => setSearch(!search)}
            >
              {search ? <X size={18} /> : <Search size={18} />}
            </button>
          </div>
          {search && (
            <input
              autoFocus
              aria-label="Filter projects"
              placeholder="Search by project name"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          )}
          <div className="row labels">
            <span>PROJECT NAME</span>
            <span>TYPE</span>
            <span>STATUS</span>
            <span />
          </div>
          {rows
            .filter(
              (p) =>
                !search || p.name.toLowerCase().includes(query.toLowerCase()),
            )
            .map((p, i) => {
              const Icon = rowIcons[i % 3];
              return (
                <div className="row projectRow" key={p.id}>
                  <button onClick={() => open(p)} className="projectName">
                    <span className="tile">
                      <Icon size={20} />
                    </span>
                    {p.name}
                  </button>
                  <span className="type">
                    <Folder size={14} />
                    {p.example ? "Example" : "Project"}
                  </span>
                  <span className="status">
                    <span className="dot" />
                    {p.status}
                  </span>
                  <div>
                    {!p.example && (
                      <button
                        className="icon"
                        aria-label={"Delete " + p.name}
                        onClick={async () => {
                          if (
                            window.confirm(
                              "Delete " + p.name + " and all its artifacts?",
                            )
                          )
                            try {
                              await deleteProject(p.id);
                              remove(p.id);
                            } catch (e) {
                              setError(message(e));
                            }
                        }}
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                    <button
                      className="icon"
                      aria-label={"Open " + p.name}
                      onClick={() => open(p)}
                    >
                      <ArrowUpRight size={18} />
                    </button>
                  </div>
                </div>
              );
            })}
          {search &&
            !rows.some((p) =>
              p.name.toLowerCase().includes(query.toLowerCase()),
            ) && <p>No matching projects.</p>}
        </section>
        <footer>
          <span>
            <CircuitBoard size={15} /> निर्माण <i /> ENGINEERING WORKSPACE
          </span>
          {loading ? (
            "Connecting to API…"
          ) : error ? (
            <button onClick={() => setRetry(retry + 1)} title={error}>
              API offline · Retry
            </button>
          ) : (
            <span>
              <Check size={14} /> API connected
            </span>
          )}
        </footer>
      </main>
    </>
  );
}
