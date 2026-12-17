import { expect, test, view, withoutStores } from "./card";

const items = [
  { summary: "apples", section: "produce" },
  { summary: "milk 2 l", section: "dairy" },
];

test("each item has a menu with Move to, Same as, Rename and Delete", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for apples" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText([
    /^\s*Move to/,
    /^\s*Same as/,
    "Rename",
    "Delete",
  ]);
});

test("an item can be renamed", async ({ dashboard, page }) => {
  await dashboard.set("typed", " milk 1 l ");
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for milk 2 l" }).tap();
  await page.getByRole("menuitem", { name: "Rename" }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      [
        "todo.update_item",
        { entity_id: "todo.groceries", item: "uid-milk 2 l", rename: "milk 1 l" },
      ],
    ]);
  expect(await dashboard.get("dialog")).toMatchObject({ defaultValue: "milk 2 l" });
});

for (const typed of [null, "milk 2 l", "  "]) {
  test(`renaming changes nothing when the dialog gives ${JSON.stringify(typed)}`, async ({
    dashboard,
    page,
  }) => {
    await dashboard.set("typed", typed);
    await dashboard.show(view(items));

    await page.getByRole("button", { name: "Menu for milk 2 l" }).tap();
    await page.getByRole("menuitem", { name: "Rename" }).tap();

    await expect.poll(() => dashboard.get("dialog")).toBeTruthy();
    expect(await dashboard.asked()).toEqual([]);
  });
}

test("an item is deleted without asking", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for apples" }).tap();
  await page.getByRole("menuitem", { name: "Delete" }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([["todo.remove_item", { entity_id: "todo.groceries", item: "uid-apples" }]]);
  expect(await dashboard.get("dialog")).toBeUndefined();
});

test("without stores, the menu has Same as, Rename and Delete", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items, withoutStores));

  await page.getByRole("button", { name: "Menu for apples" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText([/^\s*Same as/, "Rename", "Delete"]);
});
