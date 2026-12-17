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
