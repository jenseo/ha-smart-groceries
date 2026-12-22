import type { Page } from "@playwright/test";
import { expect, test, view, type Item } from "./card";

const items: Item[] = [
  { summary: "apples", section: "produce" },
  { summary: "bread", section: "bakery", completed: true },
];

const row = (page: Page, item: string) =>
  page.getByRole("listitem").filter({ hasText: item });
const dragHint = (page: Page, item: string) => row(page, item).locator(".drag-hint");

test.describe("with a mouse", () => {
  test.use({ hasTouch: false, isMobile: false });

  test("an item that can be dragged shows it when hovered", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const apples = row(page, "apples");
    await expect(dragHint(page, "apples")).toBeHidden();
    const resting = await apples.evaluate((li) => getComputedStyle(li).backgroundColor);

    await apples.getByText("apples").hover();

    await expect(dragHint(page, "apples")).toBeVisible();
    await expect(apples).toHaveCSS("cursor", "grab");
    await expect(apples).not.toHaveCSS("background-color", resting);
  });

  test("the checkbox shows that it can be clicked", async ({ dashboard, page }) => {
    await dashboard.show(view(items));

    await expect(row(page, "apples").locator(".check")).toHaveCSS("cursor", "pointer");
  });

  test("a checked-off item is not shown as something to drag", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await page.getByText("Checked off (1)").click();
    const bread = row(page, "bread");

    await bread.getByText("bread").hover();

    await expect(dragHint(page, "bread")).toHaveCount(0);
    await expect(bread).not.toHaveCSS("cursor", "grab");
  });
});

test.describe("with a mouse, what opens and closes is highlighted when hovered", () => {
  test.use({ hasTouch: false, isMobile: false });

  for (const [name, find] of [
    ["a section's heading", (page: Page) => page.getByRole("button", { name: "Fruit and vegetables" })],
    ["the checked-off group", (page: Page) => page.locator("summary")],
  ] as const) {
    test(name, async ({ dashboard, page }) => {
      await dashboard.show(view(items));
      const target = find(page);
      const resting = await target.evaluate((element) => getComputedStyle(element).backgroundColor);

      await target.hover();

      await expect(target).not.toHaveCSS("background-color", resting);
      await expect(target).toHaveCSS("cursor", "pointer");
    });
  }
});

test("on a touch screen, no drag hint is shown", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await row(page, "apples").getByText("apples").tap();

  await expect(dragHint(page, "apples")).toBeHidden();
});
