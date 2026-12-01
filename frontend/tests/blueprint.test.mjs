import test from "node:test";
import assert from "node:assert/strict";
import { examples, snapshot, mermaidSource } from "../src/model.ts";
test("export includes approved corrections and renamed services", () => {
  const [p] = examples();
  p.brief.requirements[0] = "Notify the incident owner";
  p.approved = true;
  p.nodes[1].name = "Dispatch service";
  const edited = snapshot(p);
  assert.equal(edited.brief.requirements[0], "Notify the incident owner");
  assert.equal(edited.approved, true);
  assert.match(edited.mermaid, /Dispatch service/);
  assert.equal(edited.nodes[1].name, "Dispatch service");
});
test("examples have independent graphs with valid connections", () => {
  const all = examples();
  all[0].nodes[0].name = "Changed";
  assert.equal(all[1].nodes[0].name, "Web client");
  for (const p of all)
    for (const w of p.wires) {
      assert.ok(p.nodes.some((n) => n.id === w.from));
      assert.ok(p.nodes.some((n) => n.id === w.to));
    }
});
test("diagram labels escape Mermaid syntax", () => {
  const [p] = examples();
  p.nodes[1].name = 'Gateway "]';
  assert.match(mermaidSource(p), /Gateway #34;#93;/);
});
