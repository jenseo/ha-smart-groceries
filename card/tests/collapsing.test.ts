import type { Page } from "@playwright/test";
import { expect, test, view } from "./card";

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
