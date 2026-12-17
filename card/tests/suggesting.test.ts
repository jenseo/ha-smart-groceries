import { expect, test, view } from "./card";

const items = [
  { summary: "milk", section: "dairy" },
  { summary: "cheese", section: "other" },
];
const suggest = [
  "smart_groceries/list/suggest_sections",
  { entity_id: "todo.groceries", store: "shop" },
];

test("the AI is only offered while there is something to ask it about", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await expect(page.getByText("milk")).toBeVisible();
  await expect(page.getByRole("button", { name: "Suggest sections" })).toHaveCount(0);

  await dashboard.send(view(items, { can_suggest: true }));
  await page.getByRole("button", { name: "Suggest sections" }).tap();

  await expect.poll(() => dashboard.asked()).toEqual([suggest]);
  await dashboard.send(view(items));
  await expect(page.getByRole("button", { name: "Suggest sections" })).toHaveCount(0);
});

test("the list waits while the AI is asked", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { can_suggest: true }));
  await dashboard.hold("smart_groceries/list/suggest_sections");

  await page.getByRole("button", { name: "Suggest sections" }).tap();

  await expect(page.getByRole("status")).toHaveText("Suggesting sections…");
  await expect(page.getByRole("button", { name: "Suggest sections" })).toHaveCount(0);
  // Without waiting for it to be possible, since it never is.
  await page.getByRole("checkbox", { name: "milk" }).tap({ force: true });
  await page.getByPlaceholder("Add item").fill("bread", { force: true });
  await expect(page.getByPlaceholder("Add item")).toHaveValue("");
  expect(await dashboard.asked()).toEqual([suggest]);

  await dashboard.release("smart_groceries/list/suggest_sections");
  await expect(page.getByRole("status")).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "milk" })).toBeEnabled();
});

test("a problem with the AI is explained", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { can_suggest: true }));
  await dashboard.fail("smart_groceries/list/suggest_sections");

  await page.getByRole("button", { name: "Suggest sections" }).tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(page.getByRole("button", { name: "Suggest sections" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "milk" })).toBeEnabled();
});

test("the AI is offered in the user's language", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { can_suggest: true }), { language: "sv" });

  await expect(page.getByRole("button", { name: "Föreslå avdelningar" })).toBeVisible();
});

test("the store cannot be switched while the AI is asked", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { can_suggest: true, needs_sorting: true }));
  await dashboard.hold("smart_groceries/list/suggest_sections");

  await page.getByRole("button", { name: "Suggest sections" }).tap();

  await expect(page.getByRole("button", { name: "Corner Shop" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await expect(page.getByRole("button", { name: "Sort" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
});
