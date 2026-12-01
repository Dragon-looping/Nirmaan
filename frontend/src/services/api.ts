import axios from "axios";
import {
  emptyBrief,
  type BlueprintData,
  type Brief,
  type Bundle,
  type Project,
  type Service,
  type Wire,
} from "../model";
export const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  timeout: 45000,
});
export function message(e: unknown) {
  return axios.isAxiosError(e)
    ? e.response?.data?.error?.message ||
        (e.response?.status === 501
          ? "This capability is not yet implemented on the backend."
          : "Cannot reach the project API. Check the backend connection and retry.")
    : e instanceof Error
      ? e.message
      : "Request failed.";
}
type RecordProject = {
  id: string;
  name: string;
  description: string | null;
  status: string;
  updated_at: string;
};
export function fromRecord(r: RecordProject): Project {
  return {
    id: r.id,
    name: r.name,
    description: r.description || "",
    updated: r.updated_at,
    status: r.status,
    example: false,
    approved: false,
    opened: false,
    nodes: [],
    wires: [],
    brief: emptyBrief(),
  };
}
export async function listProjects() {
  const items: RecordProject[] = [];
  let total = 0;
  do {
    const r = await http.get<{ items: RecordProject[]; total: number }>(
      "/projects",
      { params: { limit: 100, offset: items.length } },
    );
    items.push(...r.data.items);
    total = r.data.total;
    if (!r.data.items.length) break;
  } while (items.length < total);
  return items;
}
export const getProject = async (id: string) =>
  (await http.get<RecordProject>("/projects/" + encodeURIComponent(id))).data;
export const createProject = async (
  name: string,
  description: string,
  target_stack: Record<string, string>,
) =>
  (
    await http.post<RecordProject>("/projects", {
      name,
      description,
      target_stack,
    })
  ).data;
const path = (id: string) => "/projects/" + encodeURIComponent(id);
export const editProject = async (
  id: string,
  name: string,
  description: string,
  target_stack: Record<string, string>,
) =>
  (
    await http.patch<RecordProject>(path(id), {
      name,
      description,
      target_stack,
    })
  ).data;
export const deleteProject = (id: string) => http.delete(path(id));
export async function attach(id: string, input: File | string) {
  if (typeof input === "string")
    return (
      await http.post<{ id: string }>(path(id) + "/inputs/text", {
        raw_text: input,
      })
    ).data;
  const data = new FormData();
  data.append("file", input);
  return (await http.post<{ id: string }>(path(id) + "/inputs/pdf", data)).data;
}
type Job = {
  id: string;
  status: string;
  current_step: string | null;
  progress_percent: number;
  error_message: string | null;
};
export async function runJob(
  id: string,
  action: string,
  payload: object,
  progress: (s: string) => void,
) {
  let job = (await http.post<Job>(path(id) + "/" + action, payload)).data;
  while (["running", "queued"].includes(job.status)) {
    progress(
      (job.current_step || job.status) + " · " + job.progress_percent + "%",
    );
    await new Promise((r) => setTimeout(r, 1700));
    job = (await http.get<Job>("/jobs/" + job.id)).data;
  }
  if (job.status !== "succeeded")
    throw Error(job.error_message || "Job " + job.status);
}
type Spec = {
  id: string;
  title: string;
  problem_statement: string;
  functional_requirements: string[];
  non_functional_requirements?: string[];
  constraints: string[];
  spec_payload: Partial<Brief>;
};
export async function briefFor(id: string): Promise<Brief> {
  const { data } = await http.get<Spec>(path(id) + "/specification");
  return {
    ...emptyBrief(),
    ...data.spec_payload,
    problem: data.problem_statement,
    requirements: data.functional_requirements,
    non_functional_requirements:
      data.non_functional_requirements ??
      data.spec_payload.non_functional_requirements ??
      [],
    user_needs: data.spec_payload.user_needs ?? [],
    constraints: data.constraints,
  };
}
export const approve = async (p: Project) =>
  (
    await http.put<Spec>(path(p.id) + "/specification", {
      title: p.name,
      problem_statement: p.brief.problem,
      functional_requirements: p.brief.requirements,
      non_functional_requirements: p.brief.non_functional_requirements ?? [],
      constraints: p.brief.constraints,
      spec_payload: p.brief,
    })
  ).data;
export const artifacts = async (id: string) =>
  (await http.get<Bundle>(path(id) + "/artifacts")).data;
export const getBlueprint = async (id: string) =>
  (await http.get<BlueprintData>(path(id) + "/blueprint")).data;
export function blueprintToProjectPatch(bp: BlueprintData): Partial<Project> {
  const nodes: Service[] = bp.architecture.nodes.map((n) => ({
    id: n.id,
    name: n.name,
    tech: n.technology,
    kind: n.kind || "service",
    x: n.x,
    y: n.y,
    component_type: n.component_type,
    description: n.description,
    responsibilities: n.responsibilities,
    dependencies: n.dependencies,
  }));
  const wires: Wire[] = bp.architecture.connections.map((c) => ({
    id: c.id,
    from: c.source,
    to: c.target,
    port: c.relationship_type,
    description: c.description,
  }));
  return {
    nodes,
    wires,
    blueprint: bp,
    opened: true,
    approved: true,
    status: "ready",
  };
}
export async function saveArchitecture(
  id: string,
  nodes: Service[],
  wires: Wire[],
  existing?: BlueprintData,
) {
  const existingMap = new Map(
    existing?.architecture.nodes.map((n) => [n.id, n]) || [],
  );
  const payload = {
    nodes: nodes.map((n) => {
      const prev = existingMap.get(n.id);
      return {
        id: n.id,
        name: n.name.trim() || prev?.name || n.id,
        component_type:
          n.component_type ||
          prev?.component_type ||
          (n.kind === "client"
            ? "frontend"
            : n.kind === "storage"
              ? "database"
              : n.kind === "worker"
                ? "queue"
                : "backend"),
        kind: n.kind,
        description: n.description || prev?.description || n.name,
        technology: n.tech.trim() || prev?.technology || "Unknown",
        responsibilities: n.responsibilities || prev?.responsibilities || [n.name],
        inputs: prev?.inputs || [],
        outputs: prev?.outputs || [],
        dependencies: n.dependencies || prev?.dependencies || [],
        x: n.x,
        y: n.y,
      };
    }),
    connections: wires.map((w, idx) => ({
      id: w.id || `conn_${idx + 1}`,
      source: w.from,
      target: w.to,
      relationship_type: w.port || "HTTPS",
      description: w.description || `${w.from} -> ${w.to}`,
    })),
  };
  return (await http.put<BlueprintData>(path(id) + "/architecture", payload)).data;
}
export const moduleAction = async (id: string, action: string, body: object) =>
  (await http.post<unknown>(path(id) + "/" + action, body)).data;

// --- Phase 05: Team, Tasks, Sprint Planner, Prompt Studio, Repo Scaffold ---
export type TeamMemberRecord = {
  id: string;
  project_id: string;
  name: string;
  role: string;
  email: string | null;
  skills: string[];
  experience_level: string;
  preferred_technologies: string[];
  availability_hours: number;
  capacity_hours_per_sprint: number;
  assigned_task_count: number;
  workload_hours: number;
};
export type RoleRecommendationRecord = {
  member_id: string;
  member_name: string;
  recommended_role: string;
  matched_skills: string[];
  responsibilities: string[];
  assigned_components: string[];
  expected_workload_hours: number;
  skill_gaps: string[];
  why_selected: string;
};
export type RoleAllocationRecord = {
  project_id: string;
  recommendations: RoleRecommendationRecord[];
  unassigned_components: string[];
  summary: string;
};
export type TaskRecord = {
  id: string;
  project_id: string;
  assignee_id: string | null;
  assignee_name: string | null;
  task_key: string | null;
  title: string;
  description: string | null;
  related_component: string | null;
  status: string;
  priority: string;
  estimated_hours: number;
  complexity: string;
  dependencies: string[];
  recommended_tools: string[];
  start_hour: number | null;
  end_hour: number | null;
  is_critical: boolean;
  acceptance_criteria: string[];
};
export type SprintSlotRecord = {
  task_id: string;
  task_key: string;
  title: string;
  assignee_id: string | null;
  assignee_name: string;
  related_component: string | null;
  start_hour: number;
  end_hour: number;
  duration_hours: number;
  dependencies: string[];
  is_critical: boolean;
  status: string;
};
export type SprintScheduleRecord = {
  project_id: string;
  duration_hours: number;
  start_time: string;
  buffer_hours: number;
  total_scheduled_hours: number;
  critical_path_hours: number;
  critical_path_task_keys: string[];
  slots: SprintSlotRecord[];
  milestones: Array<{
    name: string;
    start_hour: number;
    end_hour: number;
    kind: string;
    description: string;
  }>;
  risks: string[];
  bottlenecks: string[];
};
export type PromptItemRecord = {
  id: string;
  category: string;
  title: string;
  developer_role: string;
  related_components: string[];
  related_task_id: string | null;
  expected_files: string[];
  content: string;
  updated_at?: string | null;
};
export type ScaffoldFileRecord = {
  path: string;
  language: string;
  description: string;
  related_module: string;
  size_bytes: number;
  content: string;
};
export type ScaffoldResponseRecord = {
  project_id: string;
  stack_summary: string;
  file_count: number;
  total_bytes: number;
  files: ScaffoldFileRecord[];
};

export const listTeam = async (id: string) =>
  (await http.get<TeamMemberRecord[]>(path(id) + "/team")).data;
export const addTeamMember = async (
  id: string,
  body: {
    name: string;
    role: string;
    skills: string[];
    experience_level: string;
    preferred_technologies: string[];
    availability_hours: number;
  },
) => (await http.post<TeamMemberRecord>(path(id) + "/team", body)).data;
export const updateTeamMember = async (
  id: string,
  memberId: string,
  body: Partial<TeamMemberRecord>,
) =>
  (await http.patch<TeamMemberRecord>(path(id) + "/team/" + memberId, body))
    .data;
export const deleteTeamMember = (id: string, memberId: string) =>
  http.delete(path(id) + "/team/" + memberId);
export const allocateTeam = async (id: string) =>
  (await http.post<RoleAllocationRecord>(path(id) + "/team/allocate")).data;
export const getTeamAllocation = async (id: string) =>
  (await http.get<RoleAllocationRecord>(path(id) + "/team/allocation")).data;

export const listTasks = async (id: string) =>
  (await http.get<TaskRecord[]>(path(id) + "/tasks")).data;
export const generateTasks = async (id: string, auto_assign = true) =>
  (
    await http.post<TaskRecord[]>(path(id) + "/tasks/generate", {
      regenerate: true,
      auto_assign,
    })
  ).data;
export const createTask = async (
  id: string,
  body: {
    title: string;
    description?: string;
    priority?: string;
    estimated_hours?: number;
    related_component?: string;
  },
) => (await http.post<TaskRecord>(path(id) + "/tasks", body)).data;
export const updateTask = async (
  id: string,
  taskId: string,
  body: Record<string, unknown>,
) => (await http.patch<TaskRecord>(path(id) + "/tasks/" + taskId, body)).data;
export const deleteTask = (id: string, taskId: string) =>
  http.delete(path(id) + "/tasks/" + taskId);

export const getSprints = async (id: string) =>
  (await http.get<SprintScheduleRecord>(path(id) + "/sprints")).data;
export const generateSprints = async (
  id: string,
  body: { duration_hours: number; start_time: string; buffer_percent: number },
) => (await http.post<SprintScheduleRecord>(path(id) + "/sprints", body)).data;
export const updateSprints = async (
  id: string,
  slots: Array<{
    task_id: string;
    start_hour: number;
    end_hour: number;
    assignee_id: string | null;
  }>,
) =>
  (await http.put<SprintScheduleRecord>(path(id) + "/sprints", { slots })).data;

export const listPrompts = async (id: string) =>
  (
    await http.get<{ project_id: string; prompts: PromptItemRecord[] }>(
      path(id) + "/prompts",
    )
  ).data.prompts;
export const generatePrompts = async (id: string, taskId?: string) =>
  (
    await http.post<{ project_id: string; prompts: PromptItemRecord[] }>(
      path(id) + "/prompts",
      null,
      { params: taskId ? { task_id: taskId } : undefined },
    )
  ).data.prompts;
export const updatePrompt = async (
  id: string,
  promptId: string,
  body: { title?: string; content: string },
) =>
  (
    await http.put<PromptItemRecord>(
      path(id) + "/prompts/" + encodeURIComponent(promptId),
      body,
    )
  ).data;
export const downloadPromptsMarkdown = async (id: string) =>
  (await http.get<Blob>(path(id) + "/prompts/export", { responseType: "blob" }))
    .data;

export const generateScaffold = async (id: string) =>
  (await http.post<ScaffoldResponseRecord>(path(id) + "/repository", {})).data;
export const downloadScaffoldZip = async (id: string) =>
  (
    await http.get<Blob>(path(id) + "/repository/zip", {
      responseType: "blob",
    })
  ).data;
