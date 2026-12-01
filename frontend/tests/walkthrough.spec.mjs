import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { unzipSync, strFromU8 } from "fflate";
test("module navigation, file tree and archive content", async ({ page }) => {
  await page.goto("/project/field/repository");
  await page.getByRole("button", { name: "schema.sql" }).click();
  await expect(page.locator("pre")).toContainText("CREATE TABLE observations");
  await page.getByRole("link", { name: "API Contracts" }).click();
  await page.getByRole("button", { name: /POST/ }).click();
  await expect(
    page.getByRole("heading", { name: "Create a new observation" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Team Schema" }).click();
  await expect(page.getByText("Depends on API gateway")).toBeVisible();
  await page.getByRole("link", { name: "Sprint Planner" }).click();
  await expect(page.locator(".task .critical")).toHaveCount(4);
  await page.getByRole("link", { name: "Antigravity Prompt Studio" }).click();
  await page.getByLabel("Module", { exact: true }).selectOption("2");
  await expect(page.locator("pre")).toContainText("Implement Database");
  await page.getByRole("link", { name: "Judge Evaluation" }).click();
  await page.getByRole("button", { name: "Evaluate project" }).click();
  await expect(page.locator("pre")).toContainText("Example readiness review");
  await page.getByRole("link", { name: "Architecture Validator" }).click();
  await page.getByRole("button", { name: "Run validation" }).click();
  await expect(page.locator("pre")).toContainText("Passed");
  await page.getByRole("link", { name: "Deployment Studio" }).click();
  await expect(page.getByText(/Migrate the PostgreSQL schema/)).toBeVisible();
  await page.getByRole("link", { name: "Export Center" }).click();
  await page.getByLabel("File format").selectOption("ZIP");
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download blueprint" }).click();
  const file = await pending;
  const entries = unzipSync(await readFile(await file.path()));
  expect(strFromU8(entries["brief.md"])).toContain("Field Notes");
  expect(
    JSON.parse(strFromU8(entries["blueprint.json"])).outputs.validator.status,
  ).toBe("Passed");
});
for (const width of [1440, 390])
  test(
    "PDF boundary and edited example export at " + width,
    async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      const shot = async (name) => {
        await page.screenshot({
          path: join(tmpdir(), "nirmaan-" + width + "-" + name + ".png"),
        });
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
      };
      await page.goto("/");
      await expect(page.getByText("API connected")).toBeVisible();
      await shot("dashboard");
      await page.getByRole("link", { name: "New project" }).click();
      await page.getByLabel("Project name").fill("Walkthrough " + width);
      await page.getByRole("button", { name: "Upload PDF" }).click();
      const pdfPage = await page.context().newPage();
      await pdfPage.setContent(
        "<h1>Incident response brief</h1><p>Route incidents to the on-call responder.</p>",
      );
      const pdf = await pdfPage.pdf();
      await pdfPage.close();
      await page.getByLabel("Upload PDF file").setInputFiles({
        name: "incident-brief.pdf",
        mimeType: "application/pdf",
        buffer: pdf,
      });
      await shot("intake");
      const response = page.waitForResponse((r) =>
        r.url().endsWith("/inputs/pdf"),
      );
      await page.getByRole("button", { name: "Analyze my idea" }).click();
      expect((await response).status()).toBe(501);
      await expect(page.getByText("incident-brief.pdf")).toBeVisible();
      await page
        .getByRole("link", { name: "Review the Relay example" })
        .click();
      await page
        .getByLabel("Core requirements")
        .fill("Escalate an incident to the named responder.");
      await shot("review");
      await page
        .getByRole("button", { name: "Approve & generate blueprint" })
        .click();
      await page
        .locator(".react-flow__node")
        .filter({ hasText: "API gateway" })
        .click();
      await page.getByLabel("Service name").fill("Dispatch service");
      await expect(
        page
          .locator(".flowNode strong")
          .filter({ hasText: "Dispatch service" }),
      ).toHaveCount(1);
      if (width < 900)
        await page.getByRole("button", { name: "Close inspector" }).click();
      await shot("workspace");
      await page.getByRole("button", { name: "Mermaid source" }).click();
      await expect(page.locator("pre")).toContainText("Dispatch service");
      await page.getByRole("link", { name: "Export", exact: true }).click();
      const pending = page.waitForEvent("download");
      await page.getByRole("button", { name: "Download blueprint" }).click();
      const download = await pending;
      const data = JSON.parse(await readFile(await download.path(), "utf8"));
      expect(data.brief.requirements).toContain(
        "Escalate an incident to the named responder.",
      );
      expect(data.mermaid).toContain("Dispatch service");
      expect(data.example).toBe(true);
      expect(data.approved).toBe(true);
      await page.goto("/");
      await expect(page.locator(".schematic")).toContainText(
        "Dispatch service",
      );
      await page.reload();
      await expect(page.locator(".schematic")).toContainText(
        "Dispatch service",
      );
      await page.goto("/project/relay/database");
      await expect(page.locator(".mermaid svg")).toBeVisible({
        timeout: 30000,
      });
      expect(errors).toEqual([]);
    },
  );
