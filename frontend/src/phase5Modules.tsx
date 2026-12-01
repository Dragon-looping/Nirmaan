import { useEffect, useState } from "react";
import {
  Check,
  Copy,
  Download,
  FolderTree,
  GitBranch,
  Plus,
  RefreshCw,
  Save,
  Trash2,
} from "lucide-react";
import type { Project } from "./model";
import {
  addTeamMember,
  allocateTeam,
  createTask,
  deleteTask,
  deleteTeamMember,
  downloadPromptsMarkdown,
  downloadScaffoldZip,
  generatePrompts,
  generateScaffold,
  generateSprints,
  generateTasks,
  getSprints,
  getTeamAllocation,
  listPrompts,
  listTasks,
  listTeam,
  message,
  updatePrompt,
  updateSprints,
  updateTask,
  updateTeamMember,
  type PromptItemRecord,
  type RoleAllocationRecord,
  type ScaffoldFileRecord,
  type SprintScheduleRecord,
  type TaskRecord,
  type TeamMemberRecord,
} from "./services/api";

const ROLES = [
  "Frontend Developer",
  "Backend Developer",
  "AI/ML Engineer",
  "Database Engineer",
  "UI/UX Designer",
  "DevOps Engineer",
  "Full-stack Developer",
  "Project Lead",
];

const TASK_STATUSES = [
  "backlog",
  "ready",
  "in_progress",
  "blocked",
  "review",
  "completed",
];

const PRIORITIES = ["critical", "high", "medium", "low"];

function triggerBlobDownload(filename: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function TeamModule({ p }: { p: Project }) {
  const [members, setMembers] = useState<TeamMemberRecord[]>([]);
  const [allocation, setAllocation] = useState<RoleAllocationRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [name, setName] = useState("");
  const [role, setRole] = useState(ROLES[6]);
  const [skills, setSkills] = useState("");
  const [tech, setTech] = useState("");
  const [experience, setExperience] = useState("intermediate");
  const [availability, setAvailability] = useState("24");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [m, a] = await Promise.all([
        listTeam(p.id),
        getTeamAllocation(p.id).catch(() => null),
      ]);
      setMembers(m);
      setAllocation(a);
    } catch (e) {
      setError(message(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [p.id]);

  async function onAdd(e: React.FormEvent) {
    e.preventDefault();
    setBusy("Adding member…");
    setError("");
    setNotice("");
    try {
      const created = await addTeamMember(p.id, {
        name,
        role,
        skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
        experience_level: experience,
        preferred_technologies: tech.split(",").map((s) => s.trim()).filter(Boolean),
        availability_hours: Number(availability) || 24,
      });
      setMembers((prev) => [...prev, created]);
      setName("");
      setSkills("");
      setTech("");
      setNotice("Member added.");
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy("");
    }
  }

  async function onAllocate() {
    setBusy("Computing skill-based allocation…");
    setError("");
    setNotice("");
    try {
      const res = await allocateTeam(p.id);
      setAllocation(res);
      setNotice(res.summary);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy("");
    }
  }

  async function onRoleChange(memberId: string, nextRole: string) {
    setError("");
    try {
      const updated = await updateTeamMember(p.id, memberId, { role: nextRole });
      setMembers((prev) => prev.map((m) => (m.id === memberId ? updated : m)));
      setNotice("Role updated.");
    } catch (err) {
      setError(message(err));
    }
  }

  async function onRemove(memberId: string) {
    setError("");
    try {
      await deleteTeamMember(p.id, memberId);
      setMembers((prev) => prev.filter((m) => m.id !== memberId));
      setNotice("Member removed.");
    } catch (err) {
      setError(message(err));
    }
  }

  if (loading) return <p>Loading team roster…</p>;

  return (
    <div className="module">
      <div className="ledgerHead">
        <h2>Team Roster ({members.length})</h2>
        <button className="secondary" disabled={!!busy || !members.length} onClick={onAllocate}>
          {busy === "Computing skill-based allocation…" ? busy : "Recommend roles"}
        </button>
      </div>

      <form onSubmit={onAdd} className="config" style={{ marginBottom: "1.25rem" }}>
        <h3>Add team member</h3>
        <div style={{ display: "grid", gap: "0.75rem", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))" }}>
          <label>
            Name
            <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Aarav" />
          </label>
          <label>
            Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </label>
          <label>
            Experience
            <select value={experience} onChange={(e) => setExperience(e.target.value)}>
              {["beginner", "intermediate", "advanced"].map((lvl) => (
                <option key={lvl} value={lvl}>{lvl}</option>
              ))}
            </select>
          </label>
          <label>
            Availability (hours)
            <input type="number" min="1" max="168" value={availability} onChange={(e) => setAvailability(e.target.value)} />
          </label>
          <label>
            Skills (comma-separated)
            <input value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="React, TypeScript, CSS" />
          </label>
          <label>
            Preferred tech
            <input value={tech} onChange={(e) => setTech(e.target.value)} placeholder="FastAPI, PostgreSQL" />
          </label>
        </div>
        <button className="primary" type="submit" disabled={!!busy} style={{ marginTop: "0.75rem" }}>
          <Plus size={15} /> {busy === "Adding member…" ? busy : "Add member"}
        </button>
      </form>

      {members.length === 0 ? (
        <p>No team members added yet. Add your team above to run skill-based allocation.</p>
      ) : (
        <div>
          {members.map((m) => (
            <article className="ownership" key={m.id}>
              <GitBranch size={20} />
              <div style={{ flex: 1 }}>
                <div className="ledgerHead">
                  <h3>{m.name}</h3>
                  <code>{m.workload_hours}h / {m.availability_hours}h · {m.assigned_task_count} task(s)</code>
                </div>
                <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "center", marginTop: "0.35rem" }}>
                  <select aria-label={`Role for ${m.name}`} value={m.role} onChange={(e) => void onRoleChange(m.id, e.target.value)}>
                    {ROLES.map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                  <span className="tag">{m.experience_level}</span>
                  <small>Skills: {m.skills.join(", ") || "None"}</small>
                  <button type="button" onClick={() => void onRemove(m.id)} aria-label={`Remove ${m.name}`}>
                    <Trash2 size={14} /> Remove
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {allocation && (
        <section style={{ marginTop: "1.5rem" }}>
          <h3>Advisory Role Allocation</h3>
          <p>{allocation.summary}</p>
          {allocation.recommendations.map((rec) => (
            <article className="ownership" key={rec.member_id}>
              <div>
                <h3>{rec.member_name} — {rec.recommended_role}</h3>
                <p>{rec.why_selected}</p>
                <small>
                  Components: {rec.assigned_components.join(", ") || "Support"} · Expected workload:{" "}
                  {rec.expected_workload_hours}h
                  {rec.matched_skills.length ? ` · Matched: ${rec.matched_skills.join(", ")}` : ""}
                  {rec.skill_gaps.length ? ` · Gaps: ${rec.skill_gaps.join(", ")}` : ""}
                </small>
              </div>
            </article>
          ))}
        </section>
      )}

      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status"><Check size={14} /> {notice}</p>}
    </div>
  );
}

export function TaskModule({ p }: { p: Project }) {
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [members, setMembers] = useState<TeamMemberRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newHours, setNewHours] = useState("2");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [t, m] = await Promise.all([listTasks(p.id), listTeam(p.id)]);
      setTasks(t);
      setMembers(m);
    } catch (e) {
      setError(message(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [p.id]);

  async function onGenerate() {
    setBusy("Decomposing blueprint into tasks…");
    setError("");
    setNotice("");
    try {
      const generated = await generateTasks(p.id, true);
      setTasks(generated);
      setNotice(`Generated ${generated.length} traceable tasks.`);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setBusy("Adding task…");
    setError("");
    try {
      const created = await createTask(p.id, {
        title: newTitle,
        estimated_hours: Number(newHours) || 2,
      });
      setTasks((prev) => [...prev, created]);
      setNewTitle("");
      setNotice("Task created.");
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy("");
    }
  }

  async function onPatch(taskId: string, body: Record<string, unknown>) {
    setError("");
    try {
      const updated = await updateTask(p.id, taskId, body);
      setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)));
      setNotice("Task updated.");
    } catch (err) {
      setError(message(err));
    }
  }

  async function onDelete(taskId: string) {
    setError("");
    try {
      await deleteTask(p.id, taskId);
      setTasks((prev) => prev.filter((t) => t.id !== taskId));
      setNotice("Task removed.");
    } catch (err) {
      setError(message(err));
    }
  }

  if (loading) return <p>Loading tasks…</p>;

  return (
    <div className="module">
      <div className="ledgerHead">
        <h2>Task Planner ({tasks.length})</h2>
        <button className="primary" disabled={!!busy} onClick={onGenerate}>
          {busy === "Decomposing blueprint into tasks…" ? busy : "Generate tasks from blueprint"}
        </button>
      </div>

      <form onSubmit={onCreate} style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", margin: "1rem 0" }}>
        <input
          required
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="Add custom task title"
          style={{ flex: "1 1 240px" }}
        />
        <input
          type="number"
          step="0.5"
          min="0.5"
          value={newHours}
          onChange={(e) => setNewHours(e.target.value)}
          aria-label="Estimated hours"
          style={{ width: "90px" }}
        />
        <button type="submit" disabled={!!busy}>Add task</button>
      </form>

      {tasks.length === 0 ? (
        <p>No tasks yet. Generate tasks from your approved blueprint.</p>
      ) : (
        <div>
          {tasks.map((t) => (
            <article className="ownership" key={t.id}>
              <div style={{ flex: 1 }}>
                <div className="ledgerHead">
                  <h3>
                    <code>{t.task_key || "TASK"}</code> {t.title}
                  </h3>
                  <code>{t.estimated_hours}h · {t.related_component || "General"}</code>
                </div>
                {t.description && <p>{t.description}</p>}
                {t.dependencies.length > 0 && (
                  <small>Depends on: {t.dependencies.join(", ")}</small>
                )}
                <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
                  <select
                    aria-label={`Status for ${t.title}`}
                    value={t.status}
                    onChange={(e) => void onPatch(t.id, { status: e.target.value })}
                  >
                    {TASK_STATUSES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                  <select
                    aria-label={`Priority for ${t.title}`}
                    value={t.priority}
                    onChange={(e) => void onPatch(t.id, { priority: e.target.value })}
                  >
                    {PRIORITIES.map((pr) => (
                      <option key={pr} value={pr}>{pr}</option>
                    ))}
                  </select>
                  <select
                    aria-label={`Assignee for ${t.title}`}
                    value={t.assignee_id || ""}
                    onChange={(e) =>
                      void onPatch(
                        t.id,
                        e.target.value ? { assignee_id: e.target.value } : { clear_assignee: true },
                      )
                    }
                  >
                    <option value="">Unassigned</option>
                    {members.map((m) => (
                      <option key={m.id} value={m.id}>{m.name} ({m.role})</option>
                    ))}
                  </select>
                  <button type="button" onClick={() => void onDelete(t.id)}>
                    <Trash2 size={14} /> Delete
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status"><Check size={14} /> {notice}</p>}
    </div>
  );
}

export function SprintModule({ p }: { p: Project }) {
  const [schedule, setSchedule] = useState<SprintScheduleRecord | null>(null);
  const [duration, setDuration] = useState("24");
  const [startTime, setStartTime] = useState("09:00");
  const [bufferPct, setBufferPct] = useState("10");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const s = await getSprints(p.id);
      setSchedule(s);
    } catch {
      setSchedule(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [p.id]);

  async function onGenerate() {
    setBusy("Scheduling tasks & critical path…");
    setError("");
    setNotice("");
    try {
      const s = await generateSprints(p.id, {
        duration_hours: Number(duration) || 24,
        start_time: startTime || "09:00",
        buffer_percent: Number(bufferPct) || 10,
      });
      setSchedule(s);
      setNotice("24-hour sprint schedule generated.");
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  async function onSaveEdits() {
    if (!schedule) return;
    setBusy("Saving schedule…");
    setError("");
    setNotice("");
    try {
      const updated = await updateSprints(
        p.id,
        schedule.slots.map((s) => ({
          task_id: s.task_id,
          start_hour: s.start_hour,
          end_hour: s.end_hour,
          assignee_id: s.assignee_id,
        })),
      );
      setSchedule(updated);
      setNotice("Schedule saved.");
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  if (loading) return <p>Loading sprint schedule…</p>;

  const totalHours = schedule?.duration_hours || 24;

  return (
    <div className="module">
      <div className="ledgerHead">
        <h2>{totalHours}-hour sprint schedule</h2>
        {schedule && (
          <span className="status">
            Critical path: {schedule.critical_path_hours}h · Buffer: {schedule.buffer_hours}h
          </span>
        )}
      </div>

      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "end", margin: "1rem 0" }}>
        <label>
          Duration (h)
          <input type="number" min="4" max="168" value={duration} onChange={(e) => setDuration(e.target.value)} style={{ width: "85px" }} />
        </label>
        <label>
          Start time
          <input value={startTime} onChange={(e) => setStartTime(e.target.value)} style={{ width: "90px" }} />
        </label>
        <label>
          Buffer (%)
          <input type="number" min="0" max="40" value={bufferPct} onChange={(e) => setBufferPct(e.target.value)} style={{ width: "80px" }} />
        </label>
        <button className="primary" disabled={!!busy} onClick={onGenerate}>
          {busy === "Scheduling tasks & critical path…" ? busy : "Generate schedule"}
        </button>
        {schedule && (
          <button className="secondary" disabled={!!busy} onClick={onSaveEdits}>
            <Save size={14} /> {busy === "Saving schedule…" ? busy : "Save schedule"}
          </button>
        )}
      </div>

      {!schedule ? (
        <p>Generate tasks first, then compute the 24-hour sprint schedule.</p>
      ) : (
        <>
          <div className="ruler">
            {[0, 6, 12, 18, 24].map((n) => (
              <code key={n}>{Math.round((n / 24) * totalHours)}h</code>
            ))}
          </div>
          {schedule.slots.map((slot, idx) => (
            <div className="task" key={slot.task_id}>
              <span>
                <code>{slot.task_key}</code> {slot.title}{" "}
                <small>({slot.assignee_name})</small>
              </span>
              <div>
                <i
                  className={slot.is_critical ? "critical" : ""}
                  style={{
                    marginLeft: Math.min(95, (slot.start_hour / totalHours) * 100) + "%",
                    width: Math.max(4, ((slot.end_hour - slot.start_hour) / totalHours) * 100) + "%",
                  }}
                />
              </div>
              <div style={{ display: "flex", gap: "0.4rem", marginTop: "0.3rem" }}>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  aria-label={`Start hour for ${slot.task_key}`}
                  value={slot.start_hour}
                  style={{ width: "70px" }}
                  onChange={(e) => {
                    const v = Number(e.target.value);
                    setSchedule((prev) =>
                      prev
                        ? {
                            ...prev,
                            slots: prev.slots.map((s, i) =>
                              i === idx ? { ...s, start_hour: v } : s,
                            ),
                          }
                        : prev,
                    );
                  }}
                />
                <span>–</span>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  aria-label={`End hour for ${slot.task_key}`}
                  value={slot.end_hour}
                  style={{ width: "70px" }}
                  onChange={(e) => {
                    const v = Number(e.target.value);
                    setSchedule((prev) =>
                      prev
                        ? {
                            ...prev,
                            slots: prev.slots.map((s, i) =>
                              i === idx ? { ...s, end_hour: v } : s,
                            ),
                          }
                        : prev,
                    );
                  }}
                />
                <code>h</code>
              </div>
            </div>
          ))}

          {schedule.risks.length > 0 && (
            <section style={{ marginTop: "1rem" }}>
              <h3>Schedule Risks</h3>
              <ul>
                {schedule.risks.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </section>
          )}
          {schedule.bottlenecks.length > 0 && (
            <section style={{ marginTop: "0.75rem" }}>
              <h3>Integration Bottlenecks</h3>
              <ul>
                {schedule.bottlenecks.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}

      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status"><Check size={14} /> {notice}</p>}
    </div>
  );
}

export function PromptStudioModule({ p }: { p: Project }) {
  const [prompts, setPrompts] = useState<PromptItemRecord[]>([]);
  const [index, setIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setPrompts(await listPrompts(p.id));
    } catch (e) {
      setError(message(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [p.id]);

  async function onGenerateAll() {
    setBusy("Generating Antigravity prompts…");
    setError("");
    setNotice("");
    try {
      const next = await generatePrompts(p.id);
      setPrompts(next);
      setIndex(0);
      setNotice(`Generated ${next.length} prompts.`);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  async function onSaveCurrent() {
    const curr = prompts[index];
    if (!curr) return;
    setBusy("Saving prompt…");
    setError("");
    setNotice("");
    try {
      const saved = await updatePrompt(p.id, curr.id, {
        title: curr.title,
        content: curr.content,
      });
      setPrompts((prev) => prev.map((item, i) => (i === index ? saved : item)));
      setNotice("Prompt saved.");
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  async function onExportMarkdown() {
    setError("");
    try {
      const blob = await downloadPromptsMarkdown(p.id);
      triggerBlobDownload(`${p.name.toLowerCase().replace(/\s+/g, "-")}-prompts.md`, blob);
      setNotice("Markdown exported.");
    } catch (e) {
      setError(message(e));
    }
  }

  if (loading) return <p>Loading Antigravity Prompt Studio…</p>;

  const active = prompts[index];

  return (
    <div className="module">
      <div className="ledgerHead">
        <h2>Antigravity Prompt Studio ({prompts.length})</h2>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button className="primary" disabled={!!busy} onClick={onGenerateAll}>
            <RefreshCw size={14} /> {busy === "Generating Antigravity prompts…" ? busy : "Generate all prompts"}
          </button>
          {prompts.length > 0 && (
            <button className="secondary" onClick={onExportMarkdown}>
              <Download size={14} /> Export Markdown
            </button>
          )}
        </div>
      </div>

      {!active ? (
        <p>No prompts generated yet. Generate blueprint-grounded Antigravity prompts above.</p>
      ) : (
        <div style={{ marginTop: "1rem" }}>
          <label>
            Prompt
            <select aria-label="Prompt" value={index} onChange={(e) => setIndex(Number(e.target.value))}>
              {prompts.map((item, i) => (
                <option key={item.id} value={i}>
                  [{item.category}] {item.title} ({item.developer_role})
                </option>
              ))}
            </select>
          </label>
          <p className="muted">
            Role: <strong>{active.developer_role}</strong> · Files:{" "}
            {active.expected_files.join(", ") || "TBD"}
          </p>
          <textarea
            aria-label="Prompt editor"
            rows={14}
            style={{ width: "100%", fontFamily: "monospace", marginTop: "0.5rem" }}
            value={active.content}
            onChange={(e) => {
              const val = e.target.value;
              setPrompts((prev) =>
                prev.map((item, i) => (i === index ? { ...item, content: val } : item)),
              );
            }}
          />
          <div style={{ display: "flex", gap: "0.6rem", marginTop: "0.75rem", flexWrap: "wrap" }}>
            <button className="secondary" disabled={!!busy} onClick={onSaveCurrent}>
              <Save size={14} /> Save prompt
            </button>
            <button
              type="button"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(active.content);
                  setNotice("Prompt copied");
                } catch {
                  setError("Clipboard unavailable. Select and copy the prompt text.");
                }
              }}
            >
              <Copy size={14} /> Copy prompt
            </button>
          </div>
        </div>
      )}

      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status"><Check size={14} /> {notice}</p>}
    </div>
  );
}

export function RepositoryModule({
  p,
  renderTree,
}: {
  p: Project;
  renderTree: (paths: string[], active: string, select: (path: string) => void) => React.ReactNode;
}) {
  const [files, setFiles] = useState<ScaffoldFileRecord[]>(() =>
    (p.bundle?.artifacts || [])
      .filter((a) => a.artifact_type === "repository")
      .map((a) => ({
        path: a.name,
        language: "text",
        description: "",
        related_module: "",
        size_bytes: (a.content || "").length,
        content: a.content || "",
      })),
  );
  const [stackSummary, setStackSummary] = useState(p.blueprint?.repository.stack_summary || "");
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function onGenerate() {
    setBusy("Generating starter files…");
    setError("");
    setNotice("");
    try {
      const res = await generateScaffold(p.id);
      setFiles(res.files);
      setStackSummary(res.stack_summary);
      setIndex(0);
      setNotice(`Generated ${res.file_count} starter files.`);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  async function onDownloadZip() {
    setBusy("Building ZIP…");
    setError("");
    setNotice("");
    try {
      const blob = await downloadScaffoldZip(p.id);
      const slug = p.name.toLowerCase().replace(/[^a-z0-9-]+/g, "-") || "blueprint";
      triggerBlobDownload(`${slug}-scaffold.zip`, blob);
      setNotice("ZIP downloaded.");
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }

  const paths = files.map((f) => f.path);
  const active = files[index];

  return (
    <div className="module">
      <div className="ledgerHead">
        <h2>Repository Scaffold ({files.length} files)</h2>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button className="primary" disabled={!!busy} onClick={onGenerate}>
            {busy === "Generating starter files…" ? busy : "Generate starter files"}
          </button>
          <button className="secondary" disabled={!!busy} onClick={onDownloadZip}>
            <Download size={14} /> {busy === "Building ZIP…" ? busy : "Download ZIP"}
          </button>
        </div>
      </div>
      {stackSummary && <p className="muted">Stack: {stackSummary}</p>}

      {files.length === 0 ? (
        <p>Click "Generate starter files" to create starter code, README, .gitignore, and .env.example.</p>
      ) : (
        <div className="split">
          <div>
            <h3>
              <FolderTree size={15} /> Files
            </h3>
            {renderTree(paths, paths[index] || "", (path) => setIndex(paths.indexOf(path)))}
          </div>
          <pre>{active?.content}</pre>
        </div>
      )}

      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status"><Check size={14} /> {notice}</p>}
    </div>
  );
}
