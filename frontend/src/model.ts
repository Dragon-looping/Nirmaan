export type Service = {
  id: string;
  name: string;
  tech: string;
  kind: "client" | "service" | "storage" | "worker";
  x: number;
  y: number;
  component_type?: string;
  description?: string;
  responsibilities?: string[];
  dependencies?: string[];
};
export type Wire = {
  id?: string;
  from: string;
  to: string;
  port: string;
  description?: string;
};
export type BlueprintValidationFinding = {
  severity: string;
  category: string;
  message: string;
  affected_artifact: string;
  suggested_correction?: string | null;
};
export type BlueprintData = {
  project_id: string;
  specification_id?: string | null;
  architecture: {
    nodes: Array<{
      id: string;
      name: string;
      component_type: string;
      kind?: "client" | "service" | "storage" | "worker";
      description: string;
      technology: string;
      responsibilities: string[];
      inputs: string[];
      outputs: string[];
      dependencies: string[];
      x: number;
      y: number;
    }>;
    connections: Array<{
      id: string;
      source: string;
      target: string;
      relationship_type: string;
      description: string;
    }>;
    rationale?: string | null;
  };
  database_schema: {
    dialect: string;
    tables: Array<{
      name: string;
      description: string;
      columns: Array<{
        name: string;
        data_type: string;
        primary_key: boolean;
        nullable: boolean;
        unique: boolean;
      }>;
      foreign_keys: Array<{
        column: string;
        references_table: string;
        references_column: string;
      }>;
      indexes: string[];
    }>;
    relationships: Array<{
      source_table: string;
      source_column: string;
      target_table: string;
      target_column: string;
      cardinality: string;
    }>;
  };
  api_contracts: Array<{
    id: string;
    method: string;
    path: string;
    summary: string;
    description: string;
    auth_required: boolean;
    path_params: Array<Record<string, unknown>>;
    query_params: Array<Record<string, unknown>>;
    request_schema: Record<string, unknown> | null;
    response_schema: Record<string, unknown>;
    success_status: number;
    related_service_id: string;
  }>;
  repository: {
    stack_summary: string;
    entries: Array<{
      name: string;
      path: string;
      entry_type: "file" | "directory";
      description: string;
      related_module: string;
      responsibility: string;
      content?: string | null;
    }>;
  };
  technology_stack: {
    recommendations: Array<{
      technology: string;
      category: string;
      reason: string;
      alternatives: string[];
      trade_offs: string;
      related_component_id: string;
    }>;
  };
  validation?: {
    status: string;
    score: number;
    summary: string;
    errors: BlueprintValidationFinding[];
    warnings: BlueprintValidationFinding[];
    suggestions: BlueprintValidationFinding[];
    affected_artifacts: string[];
  } | null;
  mermaid_architecture: string;
  mermaid_erd: string;
};
export type Brief = {
  problem: string;
  solution: string;
  users: string[];
  user_needs?: string[];
  requirements: string[];
  non_functional_requirements?: string[];
  optional: string[];
  features: string[];
  constraints: string[];
  risks: string[];
  assumptions: string[];
};
export type Bundle = {
  artifacts: { name: string; content: string | null; artifact_type: string }[];
  diagrams: { title: string; source: string; diagram_type: string }[];
  api_contracts: {
    method: string;
    path: string;
    summary: string | null;
    request_schema: unknown;
    response_schema: unknown;
  }[];
};
export type Project = {
  id: string;
  name: string;
  description: string;
  example: boolean;
  updated: string;
  status: string;
  brief: Brief;
  nodes: Service[];
  wires: Wire[];
  approved: boolean;
  opened: boolean;
  bundle?: Bundle;
  blueprint?: BlueprintData;
  outputs?: Record<string, unknown>;
};
export const emptyBrief = (): Brief => ({
  problem: "",
  solution: "",
  users: [],
  user_needs: [],
  requirements: [],
  non_functional_requirements: [],
  optional: [],
  features: [],
  constraints: [],
  risks: [],
  assumptions: [],
});
export function mermaidSource(p: Project) {
  const label = (v: string) =>
    Array.from(v)
      .map((c) =>
        /[\p{L}\p{N} _.-]/u.test(c) ? c : "#" + c.codePointAt(0) + ";",
      )
      .join("");
  return [
    "flowchart LR",
    ...p.nodes.map((n) => "  " + n.id + '["' + label(n.name) + '"]'),
    ...p.wires.map(
      (e) => "  " + e.from + " -->|" + label(e.port) + "| " + e.to,
    ),
  ].join("\n");
}
export function snapshot(p: Project) {
  return {
    ...p,
    mermaid: p.nodes.length
      ? mermaidSource(p)
      : (p.bundle?.diagrams.find(
          (d) => d.diagram_type === "system_architecture",
        )?.source ?? ""),
  };
}
export const exampleDefinitions = [
  [
    "relay",
    "Relay",
    "Real-time incident coordination for on-call engineering teams.",
    "Route incidents to the available responder",
    "incident",
    "Incidents",
    "Responders",
  ],
  [
    "campus",
    "Campus Atlas",
    "A shared directory of campus spaces, events and student groups.",
    "Find campus events by location",
    "event",
    "Events",
    "Students",
  ],
  [
    "field",
    "Field Notes",
    "Offline-first field observations for research teams.",
    "Capture observations while offline",
    "observation",
    "Observations",
    "Researchers",
  ],
] as const;
export function examples(): Project[] {
  return exampleDefinitions.map(
    ([id, name, description, requirement, item, collection, people]) => ({
      id,
      name,
      description,
      example: true,
      updated: "",
      status: "ready",
      approved: false,
      opened: false,
      brief: {
        problem: people + " need one place to track each " + item + ".",
        solution: description,
        users: [people, "Team leads"],
        requirements: [requirement, "Track changes with a timestamped history"],
        optional: ["Send a daily summary"],
        features: [collection + " dashboard", "Activity feed"],
        constraints: ["Ship a working prototype in 24 hours"],
        risks: ["Background delivery can fail"],
        assumptions: ["Team members have workspace access"],
      },
      nodes: [
        {
          id: "client",
          name: "Web client",
          tech: "React",
          kind: "client",
          x: 0,
          y: 100,
        },
        {
          id: "api",
          name: "API gateway",
          tech: "FastAPI",
          kind: "service",
          x: 235,
          y: 100,
        },
        {
          id: "db",
          name: "Database",
          tech: "PostgreSQL",
          kind: "storage",
          x: 470,
          y: 15,
        },
        {
          id: "worker",
          name: "Job worker",
          tech: "Redis",
          kind: "worker",
          x: 470,
          y: 190,
        },
      ],
      wires: [
        { from: "client", to: "api", port: "HTTPS" },
        { from: "api", to: "db", port: "SQL" },
        { from: "api", to: "worker", port: "QUEUE" },
      ],
    }),
  );
}
