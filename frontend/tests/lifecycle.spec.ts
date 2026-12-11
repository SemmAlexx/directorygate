import { test, expect } from "@playwright/test";
import { readFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../../", import.meta.url));
const accounts = () =>
  JSON.parse(
    readFileSync(root + ".artifacts/runtime/demo-accounts.json", "utf8"),
  );
const patchSchema = "urn:ietf:params:scim:api:messages:2.0:PatchOp";
async function patch(
  request: any,
  tenant: string,
  kind: string,
  id: string,
  operations: unknown[],
) {
  const response = await request.patch(
    `http://127.0.0.1:8798/scim/${tenant}/v2/${kind}/${id}`,
    {
      headers: {
        Authorization: "Bearer " + accounts()[tenant].scim_token,
        "Content-Type": "application/scim+json",
      },
      data: { schemas: [patchSchema], Operations: operations },
    },
  );
  expect(response.ok()).toBeTruthy();
  return response.json();
}
async function login(page: any, tenant = "northstar", person = "maya") {
  await page.goto("/");
  await page
    .getByRole("link", {
      name: tenant === "northstar" ? /Northstar Labs/ : /Arbor Studio/,
    })
    .click();
  await expect(page).toHaveURL(
    new RegExp(
      "127.0.0.1:8898/realms/dg-" + tenant + "/protocol/openid-connect/auth",
    ),
  );
  const url = new URL(page.url());
  expect(url.searchParams.get("code_challenge_method")).toBe("S256");
  expect(url.searchParams.get("nonce")).toBeTruthy();
  expect(url.searchParams.get("state")).toBeTruthy();
  const who = accounts()[tenant].people[person];
  // Wait for the provider form before inspecting its optional reauthentication control.
  await page.locator("#kc-login").waitFor({ state: "visible" });
  if (await page.getByRole("button", { name: "Restart login" }).isVisible())
    await page.getByRole("button", { name: "Restart login" }).click();
  await page.locator("#username").fill(who.username);
  await page.locator("#password").fill(who.password);
  await page.locator("#kc-login").click();
  await expect(page).toHaveURL("http://127.0.0.1:8798/");
}
test("actual Keycloak authorization code and PKCE grant the directory workspace", async ({
  page,
}) => {
  await login(page);
  await expect(page.getByRole("heading", { name: "People", exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Review Alice Rivera" }),
  ).toBeVisible();
  await expect(page.locator(".identity")).toContainText("Maya Chen");
  expect(
    (await page.context().cookies()).find((c) => c.name === "dg_session")
      ?.httpOnly,
  ).toBe(true);
});
test("tenant-scoped bearer cannot provision a different organization", async ({
  request,
}) => {
  const r = await request.get("/scim/arbor/v2/Users", {
    headers: { Authorization: "Bearer " + accounts().northstar.scim_token },
  });
  expect(r.status()).toBe(401);
  expect((await r.json()).schemas).toContain(
    "urn:ietf:params:scim:api:messages:2.0:Error",
  );
});
test("real SCIM deactivation ends an active browser session and reactivation does not resurrect it", async ({
  browser,
  request,
}) => {
  const alice = accounts().northstar.people.alice;
  await patch(request, "northstar", "Users", alice.resource_id, [
    { op: "replace", path: "active", value: true },
  ]);
  const context = await browser.newContext();
  const page = await context.newPage();
  try {
    await login(page, "northstar", "alice");
    await expect(page.getByText("You have application access.")).toBeVisible();
    const before = await context.request.get("/api/me");
    expect(before.status()).toBe(200);
    await patch(request, "northstar", "Users", alice.resource_id, [
      { op: "replace", path: "active", value: false },
    ]);
    expect((await context.request.get("/api/me")).status()).toBe(401);
    await patch(request, "northstar", "Users", alice.resource_id, [
      { op: "replace", path: "active", value: true },
    ]);
    expect((await context.request.get("/api/me")).status()).toBe(401);
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "Choose your organization" }),
    ).toBeVisible();
    await login(page, "northstar", "alice");
    expect((await context.request.get("/api/me")).status()).toBe(200);
  } finally {
    await patch(request, "northstar", "Users", alice.resource_id, [
      { op: "replace", path: "active", value: true },
    ]);
    await context.close();
  }
});
test("verified but inactive Keycloak identity receives no application session", async ({
  page,
  request,
}) => {
  const alice = accounts().northstar.people.alice;
  await patch(request, "northstar", "Users", alice.resource_id, [
    { op: "replace", path: "active", value: false },
  ]);
  try {
    await page.goto("/");
    await page.getByRole("link", { name: /Northstar Labs/ }).click();
    await page.locator("#username").fill("alice");
    await page.locator("#password").fill(alice.password);
    await page.locator("#kc-login").click();
    await expect(page).toHaveURL(/signin=denied/);
    await expect(page.getByRole("alert")).toContainText(
      "has not granted application access",
    );
    expect((await page.request.get("/api/me")).status()).toBe(401);
  } finally {
    await patch(request, "northstar", "Users", alice.resource_id, [
      { op: "replace", path: "active", value: true },
    ]);
  }
});
test("group removal revokes access over actual SCIM HTTP", async ({
  browser,
  request,
}) => {
  const a = accounts().northstar;
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  try {
    await login(page, "northstar", "alice");
    await patch(request, "northstar", "Groups", a.app_group, [
      {
        op: "remove",
        path: `members[value eq "${a.people.alice.resource_id}"]`,
      },
    ]);
    expect((await ctx.request.get("/api/me")).status()).toBe(401);
  } finally {
    await patch(request, "northstar", "Groups", a.app_group, [
      {
        op: "add",
        path: "members",
        value: [{ value: a.people.alice.resource_id }],
      },
    ]);
    await ctx.close();
  }
});
test("operator review, filtering and guarded deactivation work", async ({
  page,
  request,
}) => {
  await login(page);
  await page.getByPlaceholder("Search people or email").fill("Leo");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "Review Leo Martin" }).click();
  await expect(page.getByText("PERSON DETAILS")).toBeVisible();
  await page
    .getByRole("button", { name: "Deactivate identity", exact: true })
    .click();
  await page.getByRole("button", { name: "Confirm deactivation" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Application sessions revoked",
  );
  await page.getByRole("button", { name: "Review Leo Martin" }).click();
  await expect(
    page.getByRole("button", { name: "Reactivate identity" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Reactivate identity" }).click();
  await page.getByRole("button", { name: "Confirm reactivation" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Fresh sign-in required",
  );
});
test("operator groups and audit evidence export work without leaking credentials", async ({
  page,
}) => {
  await login(page);
  await page
    .getByRole("button", { name: "Access groups", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Workspace members" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Activity", exact: true }).click();
  await expect(page.locator("tbody")).toContainText("PATCH Users");
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Export JSON" }).click(),
  ]);
  const stream = await download.createReadStream();
  let body = "";
  for await (const chunk of stream!) body += chunk.toString();
  expect(JSON.parse(body).tenant).toBe("northstar");
  expect(body).not.toContain(accounts().northstar.scim_token);
  await page.getByRole("button", { name: "Connection", exact: true }).click();
  await expect(page.getByText("Directory provisioning endpoint")).toBeVisible();
});
test("second Keycloak realm stays isolated from the first directory", async ({
  page,
}) => {
  await login(page, "arbor", "sam");
  await expect(page.locator(".identity")).toContainText("Sam Brooks");
  await expect(page.locator("tbody")).not.toContainText("Alice Rivera");
  await expect(page.locator("tbody tr")).toHaveCount(1);
});
test("missing state and replayed callback cannot establish a session", async ({
  page,
}) => {
  await page.goto("/auth/northstar/callback?code=invalid&state=untrusted");
  await expect(page).toHaveURL(/signin=failed/);
  expect((await page.request.get("/api/me")).status()).toBe(401);
});
test("sign out terminates the application session", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(
    page.getByRole("heading", { name: "Choose your organization" }),
  ).toBeVisible();
  expect((await page.request.get("/api/me")).status()).toBe(401);
});
for (const width of [320, 390, 768, 1440])
  test(`usable workspace at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1050 });
    await page.goto("/");
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await login(page);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    for (const tab of ["Access groups", "Connection", "Activity"]) {
      await page.getByRole("button", { name: tab, exact: true }).click();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    }
  });
test("capture actual Keycloak-integrated application", async ({ page }) => {
  mkdirSync(root + "docs/images", { recursive: true });
  await page.goto("/");
  await page.screenshot({
    path: root + "docs/images/sign-in.png",
    fullPage: true,
  });
  await login(page);
  await page.screenshot({
    path: root + "docs/images/directory.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Review Alice Rivera" }).click();
  await page.screenshot({
    path: root + "docs/images/person.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Activity", exact: true }).click();
  await page.screenshot({
    path: root + "docs/images/activity.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Directory", exact: true }).click();
  await page.screenshot({
    path: root + "docs/images/mobile.png",
    fullPage: true,
  });
});

test("status, membership and search filters combine without hiding the reset path", async ({
  page,
}) => {
  await login(page);
  await page
    .getByRole("combobox", { name: "Filter access group", exact: true })
    .selectOption({ label: "Directory administrators" });
  await expect(page.locator(".people tbody")).toContainText("Maya Chen");
  await expect(page.locator(".people tbody")).not.toContainText("Alice Rivera");
  await page
    .getByRole("textbox", { name: "Search people", exact: true })
    .fill("alice");
  await expect(page.locator(".empty-directory")).toBeVisible();
  await page
    .getByRole("button", { name: "Reset filters", exact: true })
    .click();
  await expect(page.locator(".people tbody")).toContainText("Alice Rivera");
  await page.getByRole("radio", { name: /^Inactive/ }).check();
  await expect(page.locator(".empty-directory")).toBeVisible();
  await page
    .getByRole("button", { name: "Reset filters", exact: true })
    .click();
  await expect(page.locator(".people tbody tr")).toHaveCount(3);
});
