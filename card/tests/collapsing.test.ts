import type { Page } from "@playwright/test";
import { expect, test, view } from "./card";
import { Finger } from "./finger";

const items = [
  { summary: "apples", section: "produce" },
  { summary: "bananas", section: "produce" },
  { summary: "milk", section: "dairy" },
];
const heading = (page: Page, name: string) => page.getByRole("button", { name });

test("tapping a heading collapses its section, and tapping it again opens it", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await heading(page, "Fruit and vegetables").tap();

  // How many it hides, so that nothing is forgotten in the store.
  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (2)");
  await expect(heading(page, "Fruit and vegetables")).toHaveAttribute("aria-expanded", "false");
  expect(await dashboard.sections()).toEqual([
    ["Fruit and vegetables", []],
    ["Dairy", ["milk"]],
  ]);

  await heading(page, "Fruit and vegetables").tap();

  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables");
  expect(await dashboard.sections()).toEqual([
    ["Fruit and vegetables", ["apples", "bananas"]],
    ["Dairy", ["milk"]],
  ]);
});

test("collapsed sections stay collapsed after reloading the page", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();

  await dashboard.open();
  await dashboard.show(view(items));

  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (2)");
  await expect(heading(page, "Dairy")).toHaveText("Dairy");
});

test("each store and list has its own collapsed sections", async ({ dashboard, page }) => {
  const other = [{ summary: "candles", section: "other" }];
  await dashboard.show(view(other));
  await heading(page, "Other").tap();

  await dashboard.send(view(other, { store: "market" }));
  await expect(heading(page, "Other")).toHaveText("Other");

  await dashboard.send(view(other));
  await expect(heading(page, "Other")).toHaveText("Other (1)");

  await dashboard.open();
  await page.evaluate(() => (window as any).showCard({}, { entity: "todo.summer_house" }));
  await dashboard.send(view(other));
  await expect(heading(page, "Other")).toHaveText("Other");
});

test("an item added to a collapsed section only raises its count", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();

  await dashboard.send(view([...items, { summary: "carrots", section: "produce" }]));

  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (3)");
  await expect(page.getByText("carrots")).toHaveCount(0);
});

test("an item can be dragged to a collapsed section, which stays collapsed", async ({
  dashboard,
  page,
}) => {
  await page.clock.install();
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();
  const finger = new Finger(page);

  await finger.press(page.getByRole("listitem").filter({ hasText: "milk" }));
  await finger.hold();
  await finger.moveTo(page.locator("section[data-id=produce]"));
  await finger.release();

  await expect.poll(() => dashboard.asked()).toEqual([
    [
      "smart_groceries/list/move_item",
      { entity_id: "todo.groceries", store: "shop", item: "milk", section: "produce" },
    ],
  ]);
  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (2)");
  await expect(heading(page, "Fruit and vegetables")).toHaveAttribute("aria-expanded", "false");
});

test("a collapsed Other still explains how to teach a new store", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(
    view([{ summary: "milk", section: "other" }], { has_corrections: false }),
  );

  await heading(page, "Other").tap();

  await expect(page.locator("section[data-id=other]")).toContainText(
    "Drag items to their section",
  );
  expect(await dashboard.sections()).toEqual([["Other", []]]);
});

test("the count is lighter than the name, so that it reads as an aside", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view([...items, { summary: "tea", section: "dairy", completed: true }]));
  await heading(page, "Fruit and vegetables").tap();
  const weight = (selector: string) =>
    page.locator(selector).first().evaluate((element) => Number(getComputedStyle(element).fontWeight));

  expect(await weight(".toggle .count")).toBeLessThan(await weight(".toggle .name"));
  expect(await weight("summary .count")).toBeLessThan(await weight("summary"));
  await expect(page.locator("summary")).toHaveText("Checked off (1)");
});
