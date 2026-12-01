export type Service = {
  id: string;
  name: string;
  tech: string;
  kind: "client" | "service" | "storage" | "worker";
  x: number;
  y: number;
};
export type Wire = { from: string; to: string; port: string };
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
