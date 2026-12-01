import test from "node:test";
import assert from "node:assert/strict";
import { emptyBrief, mermaidSource, snapshot } from "../src/model.ts";

test("emptyBrief includes all 11 structured analysis fields", () => {
  const b = emptyBrief();
  assert.deepEqual(Object.keys(b).sort(), [
    "assumptions",
    "constraints",
    "features",
    "non_functional_requirements",
    "optional",
    "problem",
    "requirements",
    "risks",
    "solution",
    "user_needs",
    "users",
  ]);
  assert.equal(b.problem, "");
  assert.equal(b.solution, "");
  assert.deepEqual(b.requirements, []);
});

test("renaming a generated architecture node updates Mermaid source and export snapshot", () => {
  const project = {
    id: "p1",
    name: "Generated App",
    description: "Live blueprint",
    example: false,
    updated: "",
    status: "ready",
    approved: true,
    opened: true,
    brief: emptyBrief(),
    nodes: [
      { id: "web", name: "Web Client", tech: "React", kind: "client", x: 0, y: 100 },
      { id: "api", name: "API Server", tech: "FastAPI", kind: "service", x: 250, y: 100 },
    ],
    wires: [{ from: "web", to: "api", port: "HTTPS" }],
  };
  project.nodes[1].name = "Core Gateway";
  assert.match(mermaidSource(project), /Core Gateway/);
  assert.match(snapshot(project).mermaid, /Core Gateway/);
});
