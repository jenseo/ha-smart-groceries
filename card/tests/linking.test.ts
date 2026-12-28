import { expect, test, view, type Dashboard } from "./card";

const items = [
  { summary: "tomato", section: "produce" },
  { summary: "tomato x2", section: "produce", product: "tomato" },
  { summary: "bread", section: "bakery" },
  { summary: "tomatoes x3", section: "other" },
];
const linked = [
  ...items.slice(0, 3),
  { summary: "tomatoes x3", section: "produce", product: "tomato", same_as: "tomato" },
];
const request = { entity_id: "todo.groceries", store: "shop" };

async function canLink(dashboard: Dashboard) {
  await dashboard.set("changes", {
    "smart_groceries/list/link_item": view(linked),
    "smart_groceries/list/unlink_item": view(items),
  });
}

async function openSameAs({ page }: Dashboard, item: string) {
  await page.getByRole("button", { name: `Menu for ${item}`, exact: true }).tap();
  await page.getByRole("menuitem", { name: "Same as" }).tap();
}

const products = ({ page }: Dashboard) =>
  page.getByRole("menuitem", { name: "Same as" }).getByRole("menuitem");

test("an item can be linked to another product in its menu", async ({
  dashboard,
  page,
}) => {
  await canLink(dashboard);
  await dashboard.show(view(items));

  await openSameAs(dashboard, "tomatoes x3");
  await page.getByRole("menuitem", { name: "tomato", exact: true }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      [
        "smart_groceries/list/link_item",
        { ...request, item: "tomatoes x3", same_as: "tomato" },
      ],
    ]);
  await expect
    .poll(() => dashboard.sections())
    .toContainEqual(["Fruit and vegetables", ["tomato", "tomato x2", "tomatoes x3"]]);
});

test("Same as offers each other product once, alphabetically if none looks like it", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await openSameAs(dashboard, "bread");

  await expect(products(dashboard)).toHaveText(["tomato", "tomatoes x3"]);
  await expect(page.getByRole("separator")).toHaveCount(0);
});

test("Same as offers products that look like the item first, above a line", async ({
  dashboard,
  page,
}) => {
  const names = ["apples", "tomatoes", "courgette", "tomatos", "zucchini", "tomato"];
  await dashboard.show(view(names.map((summary) => ({ summary, section: "other" }))));

  await openSameAs(dashboard, "tomato");

  // The most alike first. The others are still there, since zucchini is courgette.
  await expect(products(dashboard)).toHaveText([
    "tomatos",
    "tomatoes",
    "apples",
    "courgette",
    "zucchini",
  ]);
  const divider = page.getByRole("separator");
  await expect(divider).toHaveCount(1);
  const { y } = (await divider.boundingBox())!;
  const top = async (name: string) =>
    (await page.getByRole("menuitem", { name, exact: true }).boundingBox())!.y;
  expect(y).toBeGreaterThan(await top("tomatoes"));
  expect(y).toBeLessThanOrEqual(await top("apples"));
});

test("Same as has at most three products that look alike first", async ({ dashboard }) => {
  const names = ["bread", "breads", "bread rolls", "breaded", "bread 1", "apples"];
  await dashboard.show(
    view(names.map((summary) => ({ summary, section: "other", product: summary }))),
  );

  await openSameAs(dashboard, "bread");

  await expect(products(dashboard)).toHaveText([
    "breads",
    "bread 1",
    "breaded",
    "apples",
    "bread rolls",
  ]);
});

test("Same as has no line when all other products look alike", async ({ dashboard, page }) => {
  await dashboard.show(
    view(["tomato", "tomatoes"].map((summary) => ({ summary, section: "other" }))),
  );

  await openSameAs(dashboard, "tomato");

  await expect(products(dashboard)).toHaveText(["tomatoes"]);
  await expect(page.getByRole("separator")).toHaveCount(0);
});

test("Same as does not offer the item's own product", async ({ dashboard }) => {
  await dashboard.show(view(items));

  await openSameAs(dashboard, "tomato x2");

  await expect(products(dashboard)).toHaveText(["tomatoes x3", "bread"]);
});

test("Same as shows that it opens a submenu", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Menu for bread" }).tap();

  await expect(page.getByRole("menuitem", { name: "Same as" })).toHaveAttribute(
    "aria-haspopup",
    "menu",
  );
});

test("Same as is only there when the list has another product", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items.slice(0, 2)));

  await page.getByRole("button", { name: "Menu for tomato x2" }).tap();

  await expect(page.getByRole("menuitem", { name: "Move to" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "Same as" })).toHaveCount(0);
});

test("linking can be undone right after", async ({ dashboard, page }) => {
  await canLink(dashboard);
  await dashboard.show(view(items));
  await openSameAs(dashboard, "tomatoes x3");
  await page.getByRole("menuitem", { name: "tomato", exact: true }).tap();
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["tomatoes x3 is now the same as tomato"]);

  await page.evaluate(() => (window as any).notification.action.action());

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual(["smart_groceries/list/unlink_item", { ...request, item: "tomatoes x3" }]);
  await expect.poll(() => dashboard.sections()).toContainEqual(["Other", ["tomatoes x3"]]);
});

test("a linked item can be made a product of its own in its menu", async ({
  dashboard,
  page,
}) => {
  await canLink(dashboard);
  await dashboard.show(view(linked));

  await page.getByRole("button", { name: "Menu for tomatoes x3" }).tap();
  await page.getByRole("menuitem", { name: "Not the same as tomato" }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([["smart_groceries/list/unlink_item", { ...request, item: "tomatoes x3" }]]);
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["tomatoes x3 is no longer the same as tomato"]);
});

test("only linked items can be made a product of their own", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(linked));

  await page.getByRole("button", { name: "Menu for tomato x2" }).tap();

  await expect(page.getByRole("menuitem", { name: "Move to" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: /^Not the same as/ })).toHaveCount(0);
});

test("a problem with linking or unlinking is explained", async ({ dashboard, page }) => {
  await dashboard.show(view(linked));
  await dashboard.fail("smart_groceries/list/link_item", { message: "No link" });
  await dashboard.fail("smart_groceries/list/unlink_item", { message: "No unlink" });

  await openSameAs(dashboard, "bread");
  await page.getByRole("menuitem", { name: "tomato", exact: true }).tap();
  await expect.poll(() => dashboard.get("messages")).toEqual(["No link"]);

  await page.getByRole("button", { name: "Menu for tomatoes x3" }).tap();
  await page.getByRole("menuitem", { name: "Not the same as tomato" }).tap();
  await expect.poll(() => dashboard.get("messages")).toEqual(["No link", "No unlink"]);
});

const asked = view(
  [
    { summary: "tomato", section: "produce" },
    { summary: "tomatos", section: "produce", same_as: "tomato" },
    { summary: "tomatoe", section: "produce", same_as: "tomato" },
  ],
  {
    questions: [
      { item: "tomatos", same_as: "tomato" },
      { item: "tomatoe", same_as: "tomato" },
    ],
  },
);

test("the card asks whether a spelling the AI suggested is the same, one at a time", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(asked);

  const question = page.getByRole("group", { name: "Is tomatos the same as tomato?" });
  await expect(question.getByRole("button")).toHaveText(["Not the same", "Same"]);
  await expect(page.getByRole("group", { name: /tomatoe/ })).toHaveCount(0);
});

test("saying it is the same links it, which can be undone", async ({ dashboard, page }) => {
  await dashboard.show(asked);

  await page.getByRole("button", { name: "Same", exact: true }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      ["smart_groceries/list/link_item", { ...request, item: "tomatos", same_as: "tomato" }],
    ]);
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["tomatos is now the same as tomato"]);
  await page.evaluate(() => (window as any).notification.action.action());
  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual(["smart_groceries/list/unlink_item", { ...request, item: "tomatos" }]);
});

test("saying it is not the same undoes the spelling without a message", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(asked);

  await page.getByRole("button", { name: "Not the same" }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([["smart_groceries/list/unlink_item", { ...request, item: "tomatos" }]]);
  expect(await dashboard.get("messages")).toEqual([]);
});

test("the question waits while the card asks about adding", async ({ dashboard, page }) => {
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": {
      result: "similar",
      similar: [{ uid: "uid-tomato", summary: "tomato" }],
    },
  });
  await dashboard.show(asked);

  const field = page.getByRole("textbox", { name: "Add item" });
  await field.fill("tomato 2 kg");
  await field.press("Enter");

  await expect(page.getByRole("group", { name: /^Also add/ })).toBeVisible();
  await expect(page.getByRole("group", { name: /^Is tomatos/ })).toHaveCount(0);
});
