import { test, expect } from "@playwright/test";
test("local chat, streaming, file, regeneration and deletion", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.getByRole("heading")).toBeVisible();
  await page.screenshot({ path: "../.tools/home.png" });
  await click("Toggle theme");
  await page.reload();
  await expect(page.locator("html")).toHaveClass("dark");
  await click("Settings");
  await page.getByLabel("Context tokens").selectOption("2048");
  await click("Settings");
  await page.getByLabel("Model").selectOption("small");
  await page.locator("input[type=file]").setInputFiles({
    name: "example.py",
    mimeType: "text/plain",
    buffer: Buffer.from("print(42)"),
  });
  await expect(page.getByText("example.py")).toBeVisible();
  await page
    .getByLabel("Message", { exact: true })
    .fill("Return this file in a fenced python code block.");
  await click("Send");
  await expect(page.getByRole("button", { name: "Regenerate" })).toBeVisible({
    timeout: 40000,
  });
  await expect(page.locator("pre code").first()).toContainText("42");
  await page.screenshot({ path: "../.tools/chat.png" });
  await click("Regenerate");
  await expect(page.getByRole("button", { name: "Regenerate" })).toBeVisible({
    timeout: 40000,
  });
  await page.reload();
  await page.locator(".entry button").first().click();
  await expect(page.locator("article")).toHaveCount(1);
  page.on("dialog", (d) => d.accept());
  await click("Delete chat");
  await expect(page.locator("article")).toHaveCount(0);
  await page.setViewportSize({ width: 375, height: 740 });
  await page.reload();
  await expect(page.locator("aside")).toHaveCount(0);
  await page.screenshot({ path: "../.tools/mobile.png" });
  expect(errors).toEqual([]);
});

test("stop a Z-Image job and switch to Qwen", async ({ page, request }) => {
  await page.goto("/");
  const send = async (text) => {
    await page.getByLabel("Message", { exact: true }).fill(text);
    await page.getByRole("button", { name: "Send", exact: true }).click();
  };
  await send("Draw a small blue porcelain vase");
  await expect(page.getByText("Rendering locally…")).toBeVisible();
  await page.waitForTimeout(1100);
  const concurrent = await request.post("/api/chat", {
    headers: { "x-aryan": "1" },
    data: { chat: crypto.randomUUID(), prompt: "hello" },
  });
  expect(concurrent.status()).toBe(409);
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect
    .poll(async () => (await (await request.get("/api/status")).json()).busy, {
      timeout: 3000,
    })
    .toBe(false);
  await page.getByLabel("Model").selectOption("small");
  await send("What is 2+2? Respond with just the number.");
  await expect(page.locator(".prose")).toContainText("4", { timeout: 30000 });
  await expect(page.getByRole("button", { name: "Regenerate" })).toBeVisible();
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete chat" }).first().click();
  await expect(page.locator("article")).toHaveCount(0);
});

test("upload and edit an image locally", async ({ page }) => {
  await page.goto("/");
  await page.locator("input[type=file]").setInputFiles("../docs/generated.png");
  await expect(page.getByText("generated.png")).toBeVisible();
  await page
    .getByLabel("Message", { exact: true })
    .fill("Turn the blue teapot green.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByRole("button", { name: "Edit image" })).toBeVisible({
    timeout: 60000,
  });
  const img = page.locator("article > img");
  await expect(img).toBeVisible();
  expect(await img.evaluate((i) => i.naturalWidth)).toBe(512);
  await page.getByRole("button", { name: "Edit image" }).click();
  await expect(page.getByText("Generated image")).toBeVisible();
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete chat" }).first().click();
  await expect(page.locator("article")).toHaveCount(0);
});

test("math typesetting with Qwen3", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Model").selectOption("general");
  await page
    .getByLabel("Message", { exact: true })
    .fill(
      "Use a dollar-delimited LaTeX equation to show the sum of 7 and 8. Example format $1+2=3$.",
    );
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByRole("button", { name: "Regenerate" })).toBeVisible({
    timeout: 30000,
  });
  await expect(page.locator(".katex").first()).toBeVisible();
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete chat" }).first().click();
  await expect(page.locator("article")).toHaveCount(0);
});
