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
