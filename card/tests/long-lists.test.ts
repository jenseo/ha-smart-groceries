import type { Page } from "@playwright/test";
import { expect, test, view, type Item } from "./card";

// Each item and menu entry costs time in Home Assistant, which sets up a lot for each.
// A list with hundreds of checked-off items took seconds to show.
const checkedOff: Item[] = Array.from({ length: 500 }, (_, index) => ({
  summary: `bought ${index}`,
  section: "dairy",
  completed: true,
}));
const left: Item[] = [
  { summary: "apples", section: "produce" },
  { summary: "bread", section: "bakery" },
  { summary: "milk", section: "dairy" },
];

/** How many elements the card has built. */
const builtInCard = (page: Page) =>
  page
    .locator("smart-groceries-card")
    .evaluate((card) => card.shadowRoot!.querySelectorAll("*").length);

test("a long list builds only what is shown", async ({ dashboard, page }) => {
  await dashboard.show(view([...left, ...checkedOff]));
  await expect(page.getByText("Checked off (500)")).toBeVisible();

  expect(await builtInCard(page)).toBeLessThan(100);
});

test("checked-off items are shown when they are opened", async ({ dashboard, page }) => {
  await dashboard.show(view([...left, ...checkedOff]));

  await page.getByText("Checked off (500)").tap();

  await expect(page.getByRole("checkbox", { name: "bought 499" })).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(503);
});

test("checked-off items are only asked for while they are unfolded", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view([...left, ...checkedOff]));
  await expect(page.getByText("Checked off (500)")).toBeVisible();
  expect(await dashboard.subscriptions()).toEqual([
    ["smart_groceries/list/subscribe", { entity_id: "todo.groceries", checked_off: false }],
  ]);

  await page.getByText("Checked off (500)").tap();
  await expect(page.getByRole("checkbox", { name: "bought 499" })).toBeVisible();
  await page.getByText("Checked off (500)").tap();

  await expect.poll(() => dashboard.subscriptions()).toEqual([
    ["smart_groceries/list/subscribe", { entity_id: "todo.groceries", checked_off: false }],
    ["smart_groceries/list/subscribe", { entity_id: "todo.groceries", checked_off: true }],
    ["smart_groceries/list/subscribe", { entity_id: "todo.groceries", checked_off: false }],
  ]);
  expect(await page.evaluate("subscribedTo()")).toEqual(["todo.groceries"]);
});

test("a long list of items to buy builds the sections of a menu only when it opens", async ({
  dashboard,
  page,
}) => {
  const many: Item[] = Array.from({ length: 100 }, (_, index) => ({
    summary: `item ${index}`,
    section: "dairy",
  }));
  await dashboard.show(view(many));
  await expect(page.getByRole("checkbox")).toHaveCount(100);

  // A row has its checkbox, its text, a drag hint and a menu with its own section, but
  // not every section yet. With all four, it would be twelve elements.
  expect(await builtInCard(page)).toBeLessThan(100 * 10);
});

test("rows off screen are skipped by the browser until they are scrolled to", async ({
  dashboard,
  page,
}) => {
  const many: Item[] = Array.from({ length: 300 }, (_, index) => ({
    summary: `item ${index}`,
    section: "dairy",
  }));
  await dashboard.show(view(many));
  const row = (summary: string) =>
    page.getByRole("listitem").filter({ has: page.getByText(summary, { exact: true }) });
  const isRendered = (summary: string) =>
    // Only what is in a row is skipped, not the row itself.
    page
      .getByText(summary, { exact: true })
      .evaluate((element) => element.checkVisibility({ contentVisibilityAuto: true }));
  await expect(row("item 0")).toBeVisible();

  expect(await isRendered("item 0")).toBe(true);
  await expect.poll(() => isRendered("item 299")).toBe(false);

  await row("item 299").scrollIntoViewIfNeeded();
  await expect.poll(() => isRendered("item 299")).toBe(true);
});
