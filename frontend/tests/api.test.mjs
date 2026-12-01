import test from "node:test";
import assert from "node:assert/strict";
import { emptyBrief } from "../src/model.ts";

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
