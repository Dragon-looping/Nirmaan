import { useEffect, useId, useState } from "react";
import { strToU8, zipSync } from "fflate";
import {
  Check,
  Copy,
  Download,
  FileCode2,
  FolderTree,
  GitBranch,
} from "lucide-react";
import { exampleDefinitions, snapshot, type Project } from "./model";
import {
  PromptStudioModule,
  RepositoryModule,
  SprintModule,
  TaskModule,
  TeamModule,
} from "./phase5Modules";
import { artifacts, message, moduleAction, runJob } from "./services/api";
import { useDesk } from "./store";
function exampleData(p: Project) {
  const [, , , , item, collection, people] = exampleDefinitions.find(
    (d) => d[0] === p.id,
  )!;
  const files: Record<string, string> = {
    "README.md":
      "# " +
      p.name +
      "\n\n" +
      p.description +
      "\n\n" +
      p.brief.requirements.map((r) => "- " + r).join("\n"),
    "src/client.ts": `export async function listRecords() {\n  const response = await fetch('/api/${item}s')\n  if (!response.ok) throw Error('Request failed')\n  return response.json()\n}`,
    "api/main.py": `from fastapi import FastAPI\n\napp = FastAPI(title="${p.name}")\n\n@app.get("/health")\ndef health():\n    return {"status": "ok"}\n`,
    "db/schema.sql": `CREATE TABLE members (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\nCREATE TABLE ${item}s (id INTEGER PRIMARY KEY, title TEXT NOT NULL, owner_id INTEGER REFERENCES members(id));`,
  };
  const api = ["GET", "POST"].map((method) => ({
    method,
    path: "/api/" + item + "s",
    summary:
      method === "GET"
        ? "List " + collection.toLowerCase()
        : "Create a new " + item,
    request_schema:
      method === "GET" ? null : { title: "string", owner_id: "integer" },
    response_schema: method === "GET" ? { items: "array" } : { id: "integer" },
  }));
  const er = `erDiagram\n  MEMBERS ||--o{ ${item.toUpperCase()}S : owns\n  MEMBERS {\n    int id PK\n    string name\n  }\n  ${item.toUpperCase()}S {\n    int id PK\n    int owner_id FK\n    string title\n  }`;
  const team = [
    {
      role: "Frontend engineer",
      owns: p.nodes[0]?.name,
      needs: p.nodes[1]?.name,
    },
    {
      role: "Backend engineer",
      owns: p.nodes[1]?.name,
      needs: p.nodes[2]?.name,
    },
    { role: "Data engineer", owns: p.nodes[2]?.name, needs: "Approved brief" },
  ];
  const tasks = [
    { name: "Define schema", start: 0, end: 4, critical: true },
    { name: "Implement service", start: 4, end: 12, critical: true },
    { name: "Build client", start: 4, end: 10, critical: false },
    { name: "Integrate & test", start: 12, end: 20, critical: true },
    { name: "Rehearse demo", start: 20, end: 24, critical: true },
  ];
  const prompts = p.nodes.map(
    (n) =>
      "Implement " +
      n.name +
      " using " +
      n.tech +
      " for " +
      p.name +
      ".\n\nSupport " +
      people.toLowerCase() +
      " with these acceptance criteria:\n" +
      p.brief.requirements.map((r) => "- " + r).join("\n") +
      "\n\nVerify the module against its architecture connections.",
  );
  const deployment = [
    "Build the React client and serve its static assets.",
    "Run " + p.nodes[1]?.name + " behind HTTPS.",
    "Migrate the PostgreSQL schema before starting workers.",
    "Verify the health endpoint and run a smoke test.",
  ];
  return { files, api, er, team, tasks, prompts, deployment };
}
export function MermaidDiagram({ source }: { source: string }) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, ""),
    [svg, set] = useState(""),
    [err, fail] = useState("");
  useEffect(() => {
    let active = true;
    set("");
    fail("");
    (async () => {
      const { default: m } = await import("mermaid");
      m.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: "dark",
        themeVariables: {
          primaryColor: "#191E19",
          primaryTextColor: "#E8EDE7",
          lineColor: "#C6FF3D",
        },
      });
      const { svg } = await m.render("diagram" + uid, source);
      if (active) set(svg);
    })().catch(() => active && fail("Diagram could not be rendered."));
    return () => {
      active = false;
    };
  }, [source, uid]);
  return svg ? (
    <div className="mermaid" dangerouslySetInnerHTML={{ __html: svg }} />
  ) : (
    <div>
      {err || "Rendering diagram…"}
      {err && <pre>{source}</pre>}
    </div>
  );
}
function download(name: string, data: BlobPart, type: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const actions: Record<string, string> = {
  repository: "repository",
  prompts: "prompts",
  sprint: "sprints",
  judge: "evaluate",
  validator: "validate",
  deployment: "deployment",
};
export function ModuleView({ p, tab }: { p: Project; tab: string }) {
  const [index, choose] = useState(0),
    [busy, progress] = useState(""),
    [error, fail] = useState(""),
    [format, setFormat] = useState("JSON"),
    [feedback, notify] = useState(""),
    update = useDesk((s) => s.update);
  const ex = p.example ? exampleData(p) : null,
    output = p.outputs?.[tab];
  const save = (v: unknown) =>
    update(p.id, {
      outputs: {
        ...useDesk.getState().projects.find((x) => x.id === p.id)?.outputs,
        [tab]: v,
      },
    });
  async function run() {
    progress("Working…");
    fail("");
    try {
      if (p.example) {
        if (tab === "validator") {
          const ids = new Set(p.nodes.map((n) => n.id)),
            issues =
              p.wires.filter((e) => !ids.has(e.from) || !ids.has(e.to)).length +
              p.nodes.filter((n) => !n.name.trim() || !n.tech.trim()).length;
          save({
            status: issues ? "Needs attention" : "Passed",
            summary: issues
              ? issues + " incomplete nodes or connections"
              : "Every connection resolves and every service has a name and technology.",
          });
        }
        if (tab === "judge")
          save({
            rubric: "Example readiness review",
            requirements: p.brief.requirements.filter(Boolean).length,
            approved: p.approved,
            architecture_nodes: p.nodes.length,
            next_step: p.approved
              ? "Demonstrate one end-to-end requirement."
              : "Approve the engineering brief.",
          });
      } else if (tab === "prompts" || tab === "repository") {
        await runJob(
          p.id,
          actions[tab],
          tab === "prompts" ? { target_tool: "antigravity" } : {},
          progress,
        );
        update(p.id, { bundle: await artifacts(p.id) });
      } else
        save(
          await moduleAction(
            p.id,
            actions[tab],
            tab === "sprint"
              ? { sprint_count: 1, sprint_duration_days: 1 }
              : {},
          ),
        );
    } catch (e) {
      fail(message(e));
    } finally {
      progress("");
    }
  }
  function exportCurrent() {
    const current = { ...snapshot(p), ...(ex ? { modules: ex } : {}) },
      json = JSON.stringify(current, null, 2),
      slug = p.name.replace(/[^\p{L}\p{N}-]+/gu, "-") || "blueprint";
    const md = [
      "# " + p.name,
      p.description,
      ...Object.entries(p.brief).map(
        ([k, v]) =>
          "## " +
          k +
          "\n" +
          (Array.isArray(v) ? v.map((x) => "- " + x).join("\n") : v),
      ),
      "## Architecture",
      "```mermaid\n" + current.mermaid + "\n```",
      "## Project snapshot",
      "```json\n" + json + "\n```",
    ].join("\n\n");
    if (format === "ZIP") {
      const zip = zipSync({
        "blueprint.json": strToU8(json),
        "brief.md": strToU8(md),
        "architecture.mmd": strToU8(current.mermaid),
      });
      download(slug + ".zip", new Uint8Array(zip).buffer, "application/zip");
    } else
      download(
        slug + (format === "JSON" ? ".json" : ".md"),
        format === "JSON" ? json : md,
        format === "JSON" ? "application/json" : "text/markdown",
      );
    notify("Export downloaded");
  }
  if (!p.example) {
    if (tab === "team") return <TeamModule p={p} />;
    if (tab === "tasks") return <TaskModule p={p} />;
    if (tab === "sprint") return <SprintModule p={p} />;
    if (tab === "prompts") return <PromptStudioModule p={p} />;
    if (tab === "repository") {
      return (
        <RepositoryModule
          p={p}
          renderTree={(paths, active, select) => (
            <FileTree paths={paths} active={active} select={select} />
          )}
        />
      );
    }
  }
  let content;
  if (tab === "export")
    content = (
      <>
        <h2>Export blueprint</h2>
        <p>
          Download the current brief, architecture and module data from this
          device.
        </p>
        <label>
          File format
          <select value={format} onChange={(e) => setFormat(e.target.value)}>
            {["JSON", "Markdown", "ZIP"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <button className="primary" onClick={exportCurrent}>
          <Download size={16} /> Download blueprint
        </button>
      </>
    );
  if (tab === "database") {
    const er =
      ex?.er ||
      p.blueprint?.mermaid_erd ||
      p.bundle?.diagrams.find((d) => d.diagram_type === "erd")?.source;
    const schema = p.blueprint?.database_schema;
    content = er || schema?.tables.length ? (
      <>
        {er && <MermaidDiagram source={er} />}
        {schema && schema.tables.length > 0 && (
          <section style={{ marginTop: "1.5rem" }}>
            <h3>
              {schema.dialect} Tables ({schema.tables.length})
            </h3>
            {schema.tables.map((t) => (
              <article key={t.name} className="ownership">
                <div>
                  <h3>{t.name}</h3>
                  <p>{t.description}</p>
                  <pre>
                    {t.columns
                      .map(
                        (c) =>
                          `${c.name}: ${c.data_type}${c.primary_key ? " PK" : ""}${!c.nullable ? " NOT NULL" : ""}${c.unique ? " UNIQUE" : ""}`,
                      )
                      .join("\n")}
                  </pre>
                  {t.foreign_keys.length > 0 && (
                    <small>
                      FK:{" "}
                      {t.foreign_keys
                        .map(
                          (fk) =>
                            `${fk.column} -> ${fk.references_table}.${fk.references_column}`,
                        )
                        .join(", ")}
                    </small>
                  )}
                </div>
              </article>
            ))}
          </section>
        )}
      </>
    ) : (
      <p>No database diagram is available yet.</p>
    );
  }
  if (tab === "repository") {
    const repoEntries = p.blueprint?.repository.entries.filter(
      (e) => e.entry_type === "file",
    );
    const files =
      ex?.files ||
      (repoEntries && repoEntries.length
        ? Object.fromEntries(
            repoEntries.map((e) => [
              e.path,
              e.content ||
                `# ${e.path}\n\nModule: ${e.related_module}\nDescription: ${e.description}\nResponsibility: ${e.responsibility}`,
            ]),
          )
        : Object.fromEntries(
            (p.bundle?.artifacts || [])
              .filter((a) => a.artifact_type === "repository")
              .map((a) => [a.name, a.content]),
          ));
    const names = Object.keys(files);
    content = names.length ? (
      <>
        {p.blueprint?.repository.stack_summary && (
          <p className="muted">Stack: {p.blueprint.repository.stack_summary}</p>
        )}
        <div className="split">
          <div>
            <h3>
              <FolderTree size={15} /> Files
            </h3>
            <FileTree
              paths={names}
              active={names[index]}
              select={(path) => choose(names.indexOf(path))}
            />
          </div>
          <pre>{files[names[index]]}</pre>
        </div>
      </>
    ) : (
      <p>No repository files generated.</p>
    );
  }
  if (tab === "api") {
    const richContracts = p.blueprint?.api_contracts;
    const contracts =
      ex?.api ||
      (richContracts && richContracts.length ? richContracts : null) ||
      p.bundle?.api_contracts ||
      [],
      c = contracts[index],
      rich = !ex?.api && richContracts?.length ? richContracts[index] : undefined;
    content = c ? (
      <div className="split">
        <div>
          {contracts.map((a, i) => (
            <button
              key={i}
              onClick={() => choose(i)}
              className={"file " + (i === index ? "active" : "")}
            >
              <code>{a.method}</code>
              {a.path}
            </button>
          ))}
        </div>
        <section>
          <h2>{c.summary}</h2>
          {rich?.description && <p>{rich.description}</p>}
          {rich && (
            <p className="muted">
              Service: <code>{rich.related_service_id}</code> ·{" "}
              {rich.auth_required ? "Auth required" : "Public"} · HTTP{" "}
              {rich.success_status}
            </p>
          )}
          <h3>Request</h3>
          <pre>
            {JSON.stringify(c.request_schema, null, 2) || "No request body"}
          </pre>
          <h3>Response</h3>
          <pre>{JSON.stringify(c.response_schema, null, 2)}</pre>
        </section>
      </div>
    ) : (
      <p>No API contracts generated.</p>
    );
  }
  if (tab === "technology") {
    const recs = p.blueprint?.technology_stack.recommendations || [];
    content = recs.length ? (
      <div>
        {recs.map((r) => (
          <article className="ownership" key={r.related_component_id + r.technology}>
            <div>
              <h3>
                {r.technology} <span className="tag">{r.category}</span>
              </h3>
              <p>{r.reason}</p>
              <small>
                Component: <code>{r.related_component_id}</code> · Trade-offs:{" "}
                {r.trade_offs}
                {r.alternatives.length
                  ? ` · Alternatives: ${r.alternatives.join(", ")}`
                  : ""}
              </small>
            </div>
          </article>
        ))}
      </div>
    ) : (
      <p>No technology recommendations generated yet.</p>
    );
  }
  if (tab === "team")
    content = ex ? (
      <div>
        {ex.team.map((t) => (
          <article className="ownership" key={t.role}>
            <UsersIcon />
            <div>
              <h3>{t.role}</h3>
              <p>Owns {t.owns}</p>
              <small>Depends on {t.needs}</small>
            </div>
          </article>
        ))}
      </div>
    ) : (
      <p>Team ownership data is unavailable in Prompt 01.</p>
    );
  if (tab === "sprint")
    content = ex ? (
      <>
        <div className="ledgerHead">
          <h2>24-hour build</h2>
          <span className="status">Critical path</span>
        </div>
        <div className="ruler">
          {[0, 6, 12, 18, 24].map((n) => (
            <code key={n}>{n}h</code>
          ))}
        </div>
        {ex.tasks.map((t) => (
          <div className="task" key={t.name}>
            <span>
              {t.name}{" "}
              <code>
                {t.start}–{t.end}h
              </code>
            </span>
            <div>
              <i
                className={t.critical ? "critical" : ""}
                style={{
                  marginLeft: (t.start / 24) * 100 + "%",
                  width: ((t.end - t.start) / 24) * 100 + "%",
                }}
              />
            </div>
          </div>
        ))}
      </>
    ) : (
      <p>Generate the sprint plan for this project.</p>
    );
  if (tab === "prompts") {
    const prompts =
      ex?.prompts ||
      p.bundle?.artifacts
        .filter((a) => a.artifact_type === "prompt")
        .map((a) => a.content || "") ||
      [];
    content = prompts.length ? (
      <>
        <label>
          Module
          <select aria-label="Module" value={index} onChange={(e) => choose(+e.target.value)}>
            {prompts.map((_, i) => (
              <option key={i} value={i}>
                {p.nodes[i]?.name || "Prompt " + (i + 1)}
              </option>
            ))}
          </select>
        </label>
        <pre>{prompts[index]}</pre>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(prompts[index]);
              notify("Prompt copied");
            } catch {
              fail("Clipboard unavailable. Select and copy the prompt text.");
            }
          }}
        >
          <Copy size={16} /> Copy prompt
        </button>
      </>
    ) : (
      <p>No prompt pack generated.</p>
    );
  }
  if (tab === "judge" || tab === "validator") {
    const validation = tab === "validator" ? p.blueprint?.validation : null;
    content = validation ? (
      <section>
        <p>
          <strong>Status:</strong> {validation.status} · <strong>Score:</strong>{" "}
          {validation.score}/100
        </p>
        <p>{validation.summary}</p>
        {(validation.errors.length > 0 ||
          validation.warnings.length > 0 ||
          validation.suggestions.length > 0) && (
          <pre>
            {JSON.stringify(
              {
                errors: validation.errors,
                warnings: validation.warnings,
                suggestions: validation.suggestions,
              },
              null,
              2,
            )}
          </pre>
        )}
      </section>
    ) : (
      <p>
        {tab === "judge"
          ? "Review project readiness against the judging rubric."
          : "Check service definitions and architecture connections."}
      </p>
    );
  }
  if (tab === "deployment")
    content = ex ? (
      <ol>
        {ex.deployment.map((v) => (
          <li key={v}>{v}</li>
        ))}
      </ol>
    ) : (
      <p>Generate deployment instructions for the current blueprint.</p>
    );
  return (
    <div className="module">
      {content}
      {actions[tab] && (!p.example || ["judge", "validator"].includes(tab)) && (
        <button className="secondary" onClick={run} disabled={!!busy}>
          {busy ||
            { validator: "Run validation", judge: "Evaluate project" }[tab] ||
            "Generate artifact"}
        </button>
      )}
      {output != null && <pre>{JSON.stringify(output, null, 2)}</pre>}
      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
      {feedback && (
        <p role="status">
          <Check size={14} /> {feedback}
        </p>
      )}
    </div>
  );
}
function UsersIcon() {
  return <GitBranch size={20} />;
}

function FileTree({
  paths,
  active,
  select,
  prefix = "",
}: {
  paths: string[];
  active: string;
  select: (path: string) => void;
  prefix?: string;
}) {
  const children = new Set(
    paths
      .filter((path) => path.startsWith(prefix))
      .map((path) => path.slice(prefix.length).split("/")[0]),
  );
  return (
    <div className="fileTree">
      {Array.from(children).map((name) => {
        const path = prefix + name;
        return paths.includes(path) ? (
          <button
            key={path}
            className={"file " + (path === active ? "active" : "")}
            onClick={() => select(path)}
          >
            <FileCode2 size={15} />
            {name}
          </button>
        ) : (
          <details open key={path}>
            <summary>{name}/</summary>
            <FileTree
              paths={paths}
              active={active}
              select={select}
              prefix={path + "/"}
            />
          </details>
        );
      })}
    </div>
  );
}
