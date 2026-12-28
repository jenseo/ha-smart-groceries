import { expect, test, view, type Dashboard } from "./card";

const before = { milk: "dairy" };
const items = [
  { summary: "apples", section: "produce" },
  { summary: "milk 2 l", section: "dairy" },
];
const moved = [items[0], { summary: "milk 2 l", section: "bakery" }];
const request = {
  entity_id: "todo.groceries",
  store: "shop",
};

/** What the integration does when an item is moved. */
async function canMove(dashboard: Dashboard) {
  await dashboard.set("answers", { "smart_groceries/list/move_item": { before } });
  await dashboard.set("changes", {
    "smart_groceries/list/move_item": view(moved),
    "smart_groceries/list/undo_move": view(items),
  });
}

async function moveInMenu({ page }: Dashboard, item: string, section: string) {
  await page.getByRole("button", { name: `Menu for ${item}` }).tap();
  await page.getByRole("menuitem", { name: "Move to" }).tap();
  await page.getByRole("menuitem", { name: section, exact: true }).tap();
}

test("an item can be moved to another section in its menu", async ({ dashboard }) => {
  await canMove(dashboard);
  await dashboard.show(view(items));

  await moveInMenu(dashboard, "milk 2 l", "Bakery");

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      [
        "smart_groceries/list/move_item",
        { ...request, item: "milk 2 l", section: "bakery" },
      ],
    ]);
});

test("all sections can be chosen, also empty ones and Other", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for apples" }).tap();
  await page.getByRole("menuitem", { name: "Move to" }).tap();

  const sections = page.getByRole("menuitem", { name: "Move to" }).getByRole("menuitem");
  await expect(sections).toHaveText([
    "Fruit and vegetables",
    "Bakery",
    "Dairy",
    "Other",
    "Not in this store",
    "New section…",
  ]);
  await expect(sections.and(page.locator("[aria-current=true]"))).toHaveText([
    "Fruit and vegetables",
  ]);
});

test("dividers keep Not in this store apart from the sections and from New section…", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for apples" }).tap();
  await page.getByRole("menuitem", { name: "Move to" }).tap();

  const dividers = page.getByRole("separator");
  await expect(dividers).toHaveCount(2);
  const above = (await dividers.first().boundingBox())!.y;
  const below = (await dividers.last().boundingBox())!.y;
  const top = async (name: string) =>
    (await page.getByRole("menuitem", { name, exact: true }).boundingBox())!.y;
  expect(above).toBeGreaterThan(await top("Other"));
  expect(above).toBeLessThanOrEqual(await top("Not in this store"));
  expect(below).toBeGreaterThan(await top("Not in this store"));
  expect(below).toBeLessThanOrEqual(await top("New section…"));
});

test("moving an item to Not in this store says so, and folds it away", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", { "smart_groceries/list/move_item": { before } });
  await dashboard.set("changes", {
    "smart_groceries/list/move_item": view([
      items[0],
      { summary: "milk 2 l", section: "not_in_store" },
    ]),
  });
  await dashboard.show(view(items));

  await moveInMenu(dashboard, "milk 2 l", "Not in this store");

  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["milk 2 l goes under Not in this store at Corner Shop from now on"]);
  expect(await dashboard.asked()).toEqual([
    [
      "smart_groceries/list/move_item",
      { ...request, item: "milk 2 l", section: "not_in_store" },
    ],
  ]);
  await expect(page.getByRole("button", { name: "Not in this store" })).toHaveText(
    "Not in this store (1)",
  );
});

test("New section… adds a section and moves the item there", async ({
  dashboard,
  page,
}) => {
  const shown = view(items);
  const [shop, market] = shown.stores;
  const fridge = { id: "fridge", name: "Fridge" };
  const added = view([items[0], { summary: "milk 2 l", section: "fridge" }], {
    stores: [
      { ...shop, sections: [...shop.sections.slice(0, 3), fridge, ...shop.sections.slice(3)] },
      market,
    ],
  });
  await dashboard.set("typed", " Fridge ");
  await dashboard.set("answers", {
    "smart_groceries/list/add_section": { section: "fridge", before },
  });
  await dashboard.set("changes", {
    "smart_groceries/list/add_section": added,
    "smart_groceries/list/undo_add_section": view(items),
  });
  await dashboard.show(view(items));

  await moveInMenu(dashboard, "milk 2 l", "New section…");

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      [
        "smart_groceries/list/add_section",
        { ...request, item: "milk 2 l", name: "Fridge" },
      ],
    ]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Fridge", ["milk 2 l"]]);
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["milk 2 l goes under Fridge at Corner Shop from now on"]);

  await page.evaluate(() => (window as any).notification.action.action());

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([
      "smart_groceries/list/undo_add_section",
      { ...request, section: "fridge", before },
    ]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Dairy", ["milk 2 l"]]);
});

for (const typed of [null, "  "]) {
  test(`New section… changes nothing when the dialog gives ${JSON.stringify(typed)}`, async ({
    dashboard,
  }) => {
    await dashboard.set("typed", typed);
    await dashboard.show(view(items));

    await moveInMenu(dashboard, "milk 2 l", "New section…");

    await expect.poll(() => dashboard.get("dialog")).toMatchObject({
      title: "New section",
      inputLabel: "Name",
    });
    expect(await dashboard.asked()).toEqual([]);
  });
}

test("a problem with a new section is explained", async ({ dashboard }) => {
  await dashboard.set("typed", "Dairy");
  await dashboard.fail("smart_groceries/list/add_section", { message: "Repeated" });
  await dashboard.show(view(items));

  await moveInMenu(dashboard, "milk 2 l", "New section…");

  await expect.poll(() => dashboard.get("messages")).toEqual(["Repeated"]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Dairy", ["milk 2 l"]]);
});

test("moving an item can be undone", async ({ dashboard, page }) => {
  await canMove(dashboard);
  await dashboard.show(view(items));
  await moveInMenu(dashboard, "milk 2 l", "Bakery");
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["milk 2 l goes under Bakery at Corner Shop from now on"]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Bakery", ["milk 2 l"]]);

  await page.evaluate(() => (window as any).notification.action.action());

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual(["smart_groceries/list/undo_move", { ...request, before }]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Dairy", ["milk 2 l"]]);
});

test("a problem with moving or undoing is explained", async ({ dashboard, page }) => {
  await canMove(dashboard);
  await dashboard.show(view(items));
  await dashboard.fail("smart_groceries/list/move_item", { message: "No move" });
  await dashboard.fail("smart_groceries/list/undo_move", { message: "No undo" });

  await moveInMenu(dashboard, "milk 2 l", "Bakery");
  await expect.poll(() => dashboard.get("messages")).toEqual(["No move"]);

  await dashboard.recover("smart_groceries/list/move_item");
  await moveInMenu(dashboard, "milk 2 l", "Bakery");
  await expect.poll(() => dashboard.get("messages")).toHaveLength(2);
  await page.evaluate(() => (window as any).notification.action.action());
  await expect.poll(async () => (await dashboard.get("messages"))[2]).toBe("No undo");
});

test("keyboard users stay at the item they moved", async ({ dashboard, page }) => {
  await canMove(dashboard);
  await dashboard.show(view(items));

  await moveInMenu(dashboard, "milk 2 l", "Bakery");

  await expect.poll(() => dashboard.sections()).toContainEqual(["Bakery", ["milk 2 l"]]);
  await expect(page.getByRole("button", { name: "Menu for milk 2 l" })).toBeFocused();
});

test("focus is not taken back when a slow list has been sorted", async ({
  dashboard,
  page,
}) => {
  await canMove(dashboard);
  await dashboard.show(view(items));
  await page.evaluate(() => {
    const { hass } = window as any;
    const { callWS } = hass;
    hass.callWS = async (message: object) => {
      await new Promise((done) => ((window as any).finish = done));
      return callWS(message);
    };
  });
  await moveInMenu(dashboard, "milk 2 l", "Bakery");
  await expect(page.getByRole("button", { name: "Menu for milk 2 l" })).toBeFocused();

  const apples = page.getByRole("button", { name: "Menu for apples" });
  await apples.focus();
  await page.evaluate(() => (window as any).finish());

  await expect.poll(() => dashboard.get("messages")).toHaveLength(1);
  await expect(apples).toBeFocused();
});

test("Move to shows that it opens a submenu", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for apples" }).tap();

  await expect(page.getByRole("menuitem", { name: "Move to" })).toHaveAttribute(
    "aria-haspopup",
    "menu",
  );
});
