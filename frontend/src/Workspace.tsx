import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Background,
  Controls,
  Handle,
  Position,
  ReactFlow,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  Braces,
  Check,
  Code2,
  Database,
  Download,
  FileText,
  FolderTree,
  Layers3,
  ListChecks,
  Menu,
  Monitor,
  PanelRightOpen,
  Send,
  Server,
  ShieldCheck,
  SquareTerminal,
  Timer,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { Brand } from "./Desk";
import { mermaidSource, type Project, type Service } from "./model";
import { useDesk } from "./store";
import {
  artifacts,
  blueprintToProjectPatch,
  getBlueprint,
  message,
  saveArchitecture,
} from "./services/api";
import { ModuleView, MermaidDiagram } from "./modules";
export const modules = [
  ["architecture", "Architecture", Workflow],
  ["database", "Database diagram", Database],
  ["api", "API Contracts", Braces],
  ["repository", "Repository", FolderTree],
  ["technology", "Technology Stack", Layers3],
  ["team", "Team Schema", Users],
  ["tasks", "Task Planner", ListChecks],
  ["sprint", "Sprint Planner", Timer],
  ["prompts", "Antigravity Prompt Studio", SquareTerminal],
  ["judge", "Judge Evaluation", Activity],
  ["validator", "Architecture Validator", ShieldCheck],
  ["deployment", "Deployment Studio", Send],
  ["export", "Export Center", Download],
] as const;
const icons = {
  client: Monitor,
  service: Server,
  storage: Database,
  worker: Layers3,
};
function FlowService({ data, selected }: NodeProps) {
  const n = data.service as Service,
    Icon = icons[n.kind];
  return (
    <div className={"flowNode " + (selected ? "selected" : "")}>
      <Handle
        type="target"
        position={data.portrait ? Position.Top : Position.Left}
      />
      <div className="flowLabel">
        <Icon size={19} />
        {n.kind}
      </div>
      <strong>{n.name}</strong>
      <small>{n.tech}</small>
      <Handle
        type="source"
        position={data.portrait ? Position.Bottom : Position.Right}
      />
    </div>
  );
}
const nodeTypes = { service: FlowService };
export function Workspace({ p }: { p: Project }) {
  const tab = useParams().module || "architecture",
    nav = useNavigate(),
    update = useDesk((s) => s.update),
    reduce = useReducedMotion();
  const [selected, select] = useState(p.nodes[1]?.id || p.nodes[0]?.id),
    [drawer, open] = useState(""),
    [source, setSource] = useState(false),
    [error, fail] = useState(""),
    [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "error">("idle"),
    [retry, refresh] = useState(0);
  const saveTimer = useRef<number | null>(null);
  function persistNodes(nextNodes: Service[]) {
    update(p.id, { nodes: nextNodes });
    if (p.example) return;
    setSaveState("saving");
    if (saveTimer.current) window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(() => {
      saveArchitecture(p.id, nextNodes, p.wires, p.blueprint)
        .then((bp) => {
          update(p.id, { blueprint: bp });
          setSaveState("saved");
        })
        .catch((e) => {
          setSaveState("error");
          fail(message(e));
        });
    }, 350);
  }
  useEffect(() => {
    return () => {
      if (saveTimer.current) window.clearTimeout(saveTimer.current);
    };
  }, []);
  const [portrait, setPortrait] = useState(
    () => window.matchMedia("(max-width: 640px)").matches,
  );
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 640px)");
    const resize = () => setPortrait(mq.matches);
    mq.addEventListener("change", resize);
    return () => mq.removeEventListener("change", resize);
  }, []);
  const [drag, setDrag] = useState<{ id: string; x: number; y: number } | null>(
    null,
  );
  const node = p.nodes.find((n) => n.id === selected);
  useEffect(() => {
    let active = true;
    if (!p.example && (!p.bundle || !p.blueprint)) {
      Promise.allSettled([getBlueprint(p.id), artifacts(p.id)]).then(
        ([bpRes, bundleRes]) => {
          if (!active) return;
          const patch: Partial<Project> = {};
          if (bpRes.status === "fulfilled") {
            Object.assign(patch, blueprintToProjectPatch(bpRes.value));
          }
          if (bundleRes.status === "fulfilled") {
            patch.bundle = bundleRes.value;
          }
          if (Object.keys(patch).length) {
            update(p.id, patch);
          } else if (bpRes.status === "rejected") {
            fail(message(bpRes.reason));
          }
        },
      );
    }
    return () => {
      active = false;
    };
  }, [p.id, p.example, !!p.bundle, !!p.blueprint, retry, update]);
  const section = modules.find(([k]) => k === tab),
    link = (s: string) => "/project/" + p.id + "/" + s;
  return (
    <div className="studio">
      <header className="studioBar">
        <Link className="mobileOnly icon" aria-label="Project desk" to="/">
          ⌂
        </Link>
        <Brand />
        <i />
        <Link to="/">{p.name}</Link>
        <span className="tag">{p.example ? "Example" : "Project"}</span>
        <span className="save">
          <Check size={14} />{" "}
          {p.example
            ? "Saved locally"
            : saveState === "saving"
              ? "Saving…"
              : saveState === "error"
                ? "Save failed"
                : "Synced"}
        </span>
        <Link className="secondary compact" to={link("export")}>
          <Download size={15} /> Export
        </Link>
      </header>
      <div className="studioBody">
        {drawer && (
          <button
            aria-label="Dismiss panel"
            className="scrim"
            onClick={() => open("")}
          />
        )}
        <nav className={"rail " + (drawer === "nav" ? "shown" : "")}>
          <div className="eyebrow">BLUEPRINT MODULES</div>
          {modules.map(([key, title, Icon]) => (
            <Link
              key={key}
              className={tab === key ? "chosen" : ""}
              to={link(key)}
              onClick={() => open("")}
            >
              <Icon size={16} />
              {title}
            </Link>
          ))}
          <Link className="reviewLink" to={link("review")}>
            <FileText size={16} /> Analysis review
          </Link>
        </nav>
        <main className="workmain">
          <div className="workhead">
            <div className="crumb">
              <button
                className="mobileOnly icon"
                aria-label="Open modules"
                onClick={() => open("nav")}
              >
                <Menu size={18} />
              </button>
              {p.name} / Blueprint
            </div>
            <h1>{section?.[1] || "Module unavailable"}</h1>
          </div>
          {tab === "architecture" ? (
            <>
              <div className="viewTabs">
                <button
                  className={!source ? "active" : ""}
                  onClick={() => setSource(false)}
                >
                  <Workflow size={15} /> Diagram
                </button>
                <button
                  className={source ? "active" : ""}
                  onClick={() => setSource(true)}
                >
                  <Code2 size={15} /> Mermaid source
                </button>
                {node && (
                  <button
                    className="mobileOnly"
                    onClick={() => open("inspector")}
                  >
                    <PanelRightOpen size={15} /> Inspector
                  </button>
                )}
              </div>
              {p.nodes.length ? (
                source ? (
                  <pre>{mermaidSource(p)}</pre>
                ) : (
                  <div className="flowCanvas">
                    <ReactFlow
                      key={p.id + portrait}
                      fitView
                      fitViewOptions={{ padding: 0.14 }}
                      minZoom={0.15}
                      nodeTypes={nodeTypes}
                      nodes={p.nodes.map((n) => ({
                        id: n.id,
                        type: "service",
                        position:
                          drag?.id === n.id
                            ? { x: drag.x, y: drag.y }
                            : portrait
                              ? { x: n.y * 1.25, y: n.x * 0.9 }
                              : { x: n.x, y: n.y },
                        data: { service: n, portrait },
                        selected: n.id === selected,
                      }))}
                      edges={p.wires.map((e) => ({
                        id: e.from + e.to,
                        source: e.from,
                        target: e.to,
                        type: "smoothstep",
                        label: e.port,
                        style: {
                          stroke:
                            e.from === selected || e.to === selected
                              ? "var(--lime)"
                              : "var(--muted)",
                        },
                        labelStyle: { fill: "var(--fg)", fontSize: 10 },
                        labelBgStyle: { fill: "var(--surface)" },
                      }))}
                      onNodeClick={(_, n) => {
                        select(n.id);
                        open(
                          window.matchMedia("(max-width: 900px)").matches
                            ? "inspector"
                            : "",
                        );
                      }}
                      onNodeDrag={(_, n) =>
                        setDrag({ id: n.id, ...n.position })
                      }
                      onNodeDragStop={(_, n) => {
                        setDrag(null);
                        persistNodes(
                          p.nodes.map((v) =>
                            v.id === n.id
                              ? {
                                  ...v,
                                  x: portrait
                                    ? n.position.y / 0.9
                                    : n.position.x,
                                  y: portrait
                                    ? n.position.x / 1.25
                                    : n.position.y,
                                }
                              : v,
                          ),
                        );
                      }}
                      nodesConnectable={false}
                      deleteKeyCode={null}
                      colorMode="dark"
                    >
                      <Background color="#858E85" gap={24} size={0.7} />
                      <Controls showInteractive={false} />
                    </ReactFlow>
                  </div>
                )
              ) : p.bundle?.diagrams.some(
                  (d) => d.diagram_type === "system_architecture",
                ) ? (
                source ? (
                  <pre>
                    {
                      p.bundle.diagrams.find(
                        (d) => d.diagram_type === "system_architecture",
                      )?.source
                    }
                  </pre>
                ) : (
                  <MermaidDiagram
                    source={
                      p.bundle.diagrams.find(
                        (d) => d.diagram_type === "system_architecture",
                      )!.source
                    }
                  />
                )
              ) : (
                <div className="empty">
                  <Workflow />
                  <h3>Architecture pending</h3>
                  <p>
                    {error || "Generate a blueprint from an approved brief."}
                  </p>
                  {error && (
                    <button
                      onClick={() => {
                        fail("");
                        refresh(retry + 1);
                      }}
                    >
                      Retry
                    </button>
                  )}
                  <button onClick={() => nav("/new")}>
                    Open project intake
                  </button>
                </div>
              )}
            </>
          ) : section ? (
            <ModuleView key={p.id + tab} p={p} tab={tab} />
          ) : (
            <Link to={link("architecture")}>Open architecture</Link>
          )}
        </main>
        {tab === "architecture" && node && (
          <motion.aside
            key={node.id}
            initial={{ opacity: reduce ? 1 : 0.6 }}
            animate={{ opacity: 1 }}
            transition={{ duration: reduce ? 0 : 0.16 }}
            className={"inspector " + (drawer === "inspector" ? "shown" : "")}
          >
            <div className="ledgerHead">
              <span className="eyebrow">NODE INSPECTOR</span>
              <button
                className="mobileOnly icon"
                onClick={() => open("")}
                aria-label="Close inspector"
              >
                <X size={16} />
              </button>
            </div>
            <h2>{node.name}</h2>
            <span className="tag">{node.kind}</span>
            <label>
              Service name
              <input
                value={node.name}
                maxLength={80}
                onChange={(e) =>
                  persistNodes(
                    p.nodes.map((n) =>
                      n.id === node.id ? { ...n, name: e.target.value } : n,
                    ),
                  )
                }
              />
            </label>
            <label>
              Technology
              <input
                value={node.tech}
                onChange={(e) =>
                  persistNodes(
                    p.nodes.map((n) =>
                      n.id === node.id ? { ...n, tech: e.target.value } : n,
                    ),
                  )
                }
              />
            </label>
            {(["Inputs", "Outputs"] as const).map((dir) => {
              const wires = p.wires.filter(
                (e) => (dir === "Inputs" ? e.to : e.from) === node.id,
              );
              return (
                <section key={dir}>
                  <h3>{dir}</h3>
                  {wires.length ? (
                    wires.map((e) => (
                      <p key={e.from + e.to}>
                        <code>{e.port}</code>{" "}
                        {
                          p.nodes.find(
                            (n) => n.id === (dir === "Inputs" ? e.from : e.to),
                          )?.name
                        }
                      </p>
                    ))
                  ) : (
                    <p>None</p>
                  )}
                </section>
              );
            })}
          </motion.aside>
        )}
      </div>
    </div>
  );
}
