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
