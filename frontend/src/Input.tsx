import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Check,
  FileText,
  FolderOpen,
  SlidersHorizontal,
  Upload,
  TextCursorInput,
} from "lucide-react";
import { Header } from "./Desk";
import { blankDraft, useDesk } from "./store";
import type { Brief, Project } from "./model";
import * as api from "./services/api";
let sessionFile: File | null = null;
export function Create() {
  const { draft: d, editDraft: set, upsert, update } = useDesk(),
    nav = useNavigate();
  const [file, setFile] = useState<File | null>(sessionFile),
    [busy, progress] = useState(""),
    [error, fail] = useState("");
  async function analyze() {
    fail("");
    progress("Saving project…");
    try {
      const config = {
        preferred_stack: d.stack,
        team_size: d.team,
        skills: d.skills,
        duration_hours: d.hours,
        experience: d.experience,
      };
      const record = d.projectId
        ? await api.editProject(
            d.projectId,
            d.name,
            d.idea.slice(0, 5000),
            config,
          )
        : await api.createProject(d.name, d.idea.slice(0, 5000), config);
      set({ projectId: record.id });
      upsert(api.fromRecord(record));
      if (d.mode === "pdf" && !file) {
        fail("Select a PDF document to upload.");
        progress("");
        return;
      }
      progress(
        d.mode === "pdf" ? "Uploading & extracting PDF…" : "Attaching idea…",
      );
      const input = await api.attach(
        record.id,
        d.mode === "pdf" ? file! : d.idea,
      );
      progress("Analyzing idea…");
      await api.runJob(
        record.id,
        "analyze",
        { input_ids: [input.id] },
        progress,
      );
      progress("Loading structured specification…");
      const brief = await api.briefFor(record.id);
      update(record.id, { brief, opened: true, status: "specified" });
      set(blankDraft);
      sessionFile = null;
      nav("/project/" + record.id + "/review");
    } catch (e) {
      fail(api.message(e));
    } finally {
      progress("");
    }
  }
  return (
    <>
      <Header />
      <main className="desk formDesk">
        <Link className="crumb" to="/">
          <FolderOpen size={15} /> Project desk <span>/</span> New project
        </Link>
        <h1>
          New project<span className="terminal">.</span>
        </h1>
        <p>Start with a project idea or a hackathon brief.</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void analyze();
          }}
        >
          <fieldset disabled={!!busy} className="createGrid">
            <section>
              <label>
                Project name
                <input
                  required
                  minLength={2}
                  maxLength={200}
                  value={d.name}
                  onChange={(e) => set({ name: e.target.value })}
                  placeholder="Name your project"
                />
              </label>
              <div className="tabs">
                {(["text", "pdf"] as const).map((m) => (
                  <button
                    type="button"
                    key={m}
                    className={d.mode === m ? "active" : ""}
                    onClick={() => set({ mode: m })}
                  >
                    {m === "text" ? (
                      <TextCursorInput size={16} />
                    ) : (
                      <Upload size={16} />
                    )}{" "}
                    {m === "text" ? "Write idea" : "Upload PDF"}
                  </button>
                ))}
              </div>
              {d.mode === "text" ? (
                <label>
                  Project idea
                  <textarea
                    className="idea"
                    required
                    minLength={10}
                    maxLength={100000}
                    placeholder="What problem are you solving, and who needs it?"
                    value={d.idea}
                    onChange={(e) => set({ idea: e.target.value })}
                  />
                </label>
              ) : (
                <label className="upload">
                  <FileText size={32} />
                  <strong>
                    {file?.name || d.filename || "Choose a PDF brief"}
                  </strong>
                  <span>
                    {file
                      ? "Ready to upload · Replace file"
                      : d.filename
                        ? "Reselect file to continue"
                        : "Select a PDF from your device"}
                  </span>
                  <input
                    type="file"
                    required={!file}
                    accept=".pdf,application/pdf"
                    aria-label="Upload PDF file"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f && !f.name.toLowerCase().endsWith(".pdf")) {
                        fail("Choose a PDF document.");
                        e.target.value = "";
                        return;
                      }
                      sessionFile = f || null;
                      setFile(sessionFile);
                      set({ filename: f?.name || "" });
                      fail("");
                    }}
                  />
                </label>
              )}
            </section>
            <aside className="config">
              <h3>
                <SlidersHorizontal size={17} /> Project configuration
              </h3>
              {(
                [
                  ["team", "Team size"],
                  ["skills", "Team skills"],
                  ["hours", "Duration (hours)"],
                  ["stack", "Preferred stack"],
                ] as const
              ).map(([k, label]) => (
                <label key={k}>
                  {label}
                  <input
                    type={k === "team" || k === "hours" ? "number" : "text"}
                    min="1"
                    value={d[k]}
                    placeholder={
                      k === "skills"
                        ? "e.g. Frontend, Python"
                        : "e.g. React, FastAPI"
                    }
                    onChange={(e) => set({ [k]: e.target.value })}
                  />
                </label>
              ))}
              <label>
                Experience
                <select
                  value={d.experience}
                  onChange={(e) => set({ experience: e.target.value })}
                >
                  {["Beginner", "Intermediate", "Advanced"].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
            </aside>
          </fieldset>
          <div className="actionBar">
            <span className="muted">
              <Check size={15} /> Draft saved on this device
            </span>
            <button className="primary" disabled={!!busy}>
              {busy || "Analyze my idea"}
            </button>
          </div>
        </form>
        {error && (
          <div className="notice" role="alert">
            {error} Your draft is saved.{" "}
            <Link to="/project/relay/review">Review the Relay example</Link>
          </div>
        )}
      </main>
    </>
  );
}
const groups: { key: keyof Brief; label: string }[] = [
  { key: "problem", label: "Interpreted problem" },
  { key: "solution", label: "Proposed solution" },
  { key: "users", label: "Target users" },
  { key: "user_needs", label: "User needs" },
  { key: "requirements", label: "Core requirements" },
  { key: "non_functional_requirements", label: "Non-functional requirements" },
  { key: "optional", label: "Optional scope" },
  { key: "features", label: "Features" },
  { key: "constraints", label: "Constraints" },
  { key: "risks", label: "Risks" },
  { key: "assumptions", label: "Assumptions" },
];
export function Review({ p }: { p: Project }) {
  const update = useDesk((s) => s.update),
    nav = useNavigate(),
    [busy, progress] = useState(""),
    [error, fail] = useState(""),
    [notice, setNotice] = useState("");
  async function saveApproval() {
    progress("Approving analysis…");
    fail("");
    setNotice("");
    try {
      if (!p.example) {
        await api.approve(p);
      }
      update(p.id, { approved: true, opened: true, status: "specified" });
      setNotice("Analysis approved and saved.");
    } catch (e) {
      fail(api.message(e));
    } finally {
      progress("");
    }
  }
  async function generate() {
    progress("Approving brief…");
    fail("");
    setNotice("");
    try {
      if (!p.example) {
        const spec = await api.approve(p);
        update(p.id, { approved: true, opened: true, status: "specified" });
        progress("Generating blueprint…");
        await api.runJob(
          p.id,
          "blueprint",
          { specification_id: spec.id },
          progress,
        );
        progress("Loading generated blueprint…");
        const [bp, bundle] = await Promise.all([
          api.getBlueprint(p.id),
          api.artifacts(p.id),
        ]);
        update(p.id, {
          ...api.blueprintToProjectPatch(bp),
          bundle,
        });
      }
      update(p.id, { approved: true, opened: true, status: "ready" });
      nav("/project/" + p.id);
    } catch (e) {
      fail(api.message(e));
    } finally {
      progress("");
    }
  }
  return (
    <>
      <Header />
      <main className="desk formDesk">
        <Link className="crumb" to={"/project/" + p.id}>
          {p.name} / {p.example ? "Example brief" : "Engineering brief"}
        </Link>
        <div className="titleRow">
          <div>
            <h1>
              Analysis review<span className="terminal">.</span>
            </h1>
            <p>Revise the brief before approving the blueprint.</p>
          </div>
        </div>
        <fieldset className="review" disabled={!!busy}>
          {groups.map(({ key, label }) => {
            const raw = p.brief[key];
            const isArray = key !== "problem" && key !== "solution";
            const value = isArray ? (Array.isArray(raw) ? raw : []) : (raw ?? "");
            return (
              <label key={key}>
                <span>{label}</span>
                <textarea
                  aria-label={label}
                  rows={Array.isArray(value) ? Math.max(2, value.length) : 2}
                  value={Array.isArray(value) ? value.join("\n") : value}
                  onChange={(e) =>
                    update(p.id, {
                      approved: false,
                      brief: {
                        ...p.brief,
                        [key]: isArray
                          ? e.target.value.split("\n")
                          : e.target.value,
                      },
                    })
                  }
                />
              </label>
            );
          })}
        </fieldset>
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <div className="actionBar">
          <span>
            {p.example
              ? "Example · Saved locally"
              : p.approved
                ? "Approved specification saved"
                : "Draft saved locally"}
          </span>
          <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
            {!p.example && (
              <button
                type="button"
                disabled={!!busy}
                onClick={() => void saveApproval()}
              >
                {busy === "Approving analysis…" ? busy : "Approve analysis"}
              </button>
            )}
            <button className="primary" disabled={!!busy} onClick={generate}>
              {busy || "Approve & generate blueprint"}
            </button>
          </div>
        </div>
      </main>
    </>
  );
}
