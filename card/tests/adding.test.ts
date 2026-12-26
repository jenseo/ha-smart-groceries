import { expect, test, view, withoutStores, type Dashboard } from "./card";

const items = [
  { summary: "apples", section: "produce" },
  { summary: "milk 2 l", section: "dairy" },
  { summary: "milk x3", section: "dairy" },
];
const similar: { uid: string; summary: string; note?: string }[] = [
  { uid: "uid-milk 2 l", summary: "milk 2 l" },
  { uid: "uid-milk x3", summary: "milk x3" },
];
const request = { entity_id: "todo.groceries", store: "shop" };

async function add({ page }: Dashboard, item: string) {
  await page.getByRole("textbox", { name: "Add item" }).fill(item);
  await page.getByRole("textbox", { name: "Add item" }).press("Enter");
}

async function answer(dashboard: Dashboard, result: string, found = similar) {
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result, similar: found },
  });
}

test("an item is added for the store that is shown", async ({ dashboard, page }) => {
  await answer(dashboard, "added", []);
  await dashboard.show(view(items));

  await add(dashboard, "bread");

  await expect
    .poll(() => dashboard.asked())
    .toEqual([["smart_groceries/list/add_item", { ...request, item: "bread" }]]);
  await expect(page.getByRole("textbox", { name: "Add item" })).toHaveValue("");
});

test("the same item is not added, and the card says so", async ({
  dashboard,
  page,
}) => {
  await answer(dashboard, "already_there");
  await dashboard.show(view(items));

  await add(dashboard, "2L Milk");

  await expect.poll(() => dashboard.get("messages")).toEqual([
    "2L Milk is already on the list",
  ]);
  await expect(page.getByRole("group")).toHaveCount(0);
});

test("another amount asks first, with Replace beside each similar item", async ({
  dashboard,
  page,
}) => {
  await answer(dashboard, "similar");
  await dashboard.show(view(items));

  await add(dashboard, "milk 1 l");

  const question = page.getByRole("group", {
    name: "Also add milk 1 l? The list already has:",
  });
  await expect(question.getByRole("listitem")).toHaveText([/milk 2 l/, /milk x3/]);
  await expect(question.getByRole("button")).toHaveText([
    "Replace",
    "Replace",
    "Cancel",
    "Add too",
  ]);
  expect(await dashboard.get("messages")).toEqual([]);
});

test("the question shows notes, to tell the items apart", async ({ dashboard, page }) => {
  await answer(dashboard, "similar", [
    { uid: "uid-1", summary: "Milk", note: "lactose-free" },
    { uid: "uid-2", summary: "Milk 2 l" },
  ]);
  await dashboard.show(view(items));

  await add(dashboard, "Milk");

  const question = page.getByRole("group", { name: "Also add Milk? The list already has:" });
  await expect(question.getByRole("listitem")).toHaveText([
    /^\s*Milk\s+lactose-free\s+Replace\s*$/,
    /^\s*Milk 2 l\s+Replace\s*$/,
  ]);
  await expect(
    question.getByRole("button", { name: "Replace Milk (lactose-free)" }),
  ).toBeVisible();
});

test("only the chosen item is replaced", async ({ dashboard, page }) => {
  await answer(dashboard, "similar");
  await dashboard.show(view(items));
  await add(dashboard, "milk 1 l");
  await answer(dashboard, "replaced");

  await page.getByRole("button", { name: "Replace milk x3" }).tap();

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([
      "smart_groceries/list/add_item",
      { ...request, item: "milk 1 l", replace: "uid-milk x3" },
    ]);
  await expect(page.getByRole("group")).toHaveCount(0);
});

test("another amount can be added too", async ({ dashboard, page }) => {
  await answer(dashboard, "similar");
  await dashboard.show(view(items));
  await add(dashboard, "milk 1 l");
  await answer(dashboard, "added");

  await page.getByRole("button", { name: "Add too" }).tap();

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([
      "smart_groceries/list/add_item",
      { ...request, item: "milk 1 l", add_too: true },
    ]);
  await expect(page.getByRole("group")).toHaveCount(0);
});

test("cancelling changes nothing", async ({ dashboard, page }) => {
  await answer(dashboard, "similar");
  await dashboard.show(view(items));
  await add(dashboard, "milk 1 l");

  await page.getByRole("button", { name: "Cancel" }).tap();

  await expect(page.getByRole("group")).toHaveCount(0);
  expect(await dashboard.asked()).toHaveLength(1);
});

test("without stores, items are still added", async ({ dashboard }) => {
  await answer(dashboard, "added", []);
  await dashboard.show(view(items, withoutStores));

  await add(dashboard, "bread");

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      ["smart_groceries/list/add_item", { entity_id: "todo.groceries", item: "bread" }],
    ]);
});

test("adding is explained if it does not work", async ({ dashboard, page }) => {
  await dashboard.fail("smart_groceries/list/add_item");
  await dashboard.show(view(items));

  await add(dashboard, "bread");

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  // So that it can be tried again without typing it.
  await expect(page.getByRole("textbox", { name: "Add item" })).toHaveValue("bread");
});

test("what the list does not support is not offered", async ({ dashboard, page }) => {
  await answer(dashboard, "similar");
  // Only checking off.
  await dashboard.show(view(items), {
    states: { "todo.groceries": { state: "0", attributes: { supported_features: 4 } } },
  });

  await expect(page.getByRole("textbox", { name: "Add item" })).toHaveCount(0);
  await page.getByRole("button", { name: "Menu for apples" }).tap();
  await expect(page.getByRole("menuitem")).toHaveText([/^\s*Move to/, /^\s*Same as/, "Rename"]);
});

test("only Add too and Cancel are offered if items cannot be renamed", async ({
  dashboard,
  page,
}) => {
  await answer(dashboard, "similar");
  // Adding and deleting.
  await dashboard.show(view(items), {
    states: { "todo.groceries": { state: "0", attributes: { supported_features: 3 } } },
  });

  await add(dashboard, "milk 1 l");

  await expect(page.getByRole("group").getByRole("button")).toHaveText([
    "Cancel",
    "Add too",
  ]);
  await page.getByRole("button", { name: "Menu for apples" }).tap();
  await expect(page.getByRole("menuitem")).toHaveText([/^\s*Move to/, /^\s*Same as/, "Delete"]);
});

test("checked-off items are offered while typing, and one tap brings one back", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": {
      items: [
        { uid: "uid-mild cheddar", summary: "mild cheddar" },
        { uid: "uid-milk 2 l", summary: "milk 2 l" },
      ],
    },
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));

  await page.getByRole("textbox", { name: "Add item" }).fill("mi");

  const offered = page.getByRole("group", { name: "Checked off before" });
  await expect(offered.getByRole("button")).toHaveText(["mild cheddar", "milk 2 l"]);
  await offered.getByRole("button", { name: "milk 2 l" }).tap();

  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      ["smart_groceries/list/find_checked_off", { entity_id: "todo.groceries", text: "mi" }],
      [
        "smart_groceries/list/add_item",
        { ...request, item: "milk 2 l", uncheck: "uid-milk 2 l" },
      ],
    ]);
  await expect(page.getByRole("textbox", { name: "Add item" })).toHaveValue("");
  await expect(offered).toHaveCount(0);
});

test("a checked-off item is offered with its note, and brought back with it", async ({
  dashboard,
  page,
}) => {
  const milk = { uid: "uid-1", summary: "Milk", note: "lactose-free" };
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": { items: [milk] },
    "smart_groceries/list/add_item": {
      result: "similar",
      similar: [{ uid: "uid-2", summary: "Milk" }],
    },
  });
  await dashboard.show(view([{ summary: "Milk", section: "dairy" }]));

  await page.getByRole("textbox", { name: "Add item" }).fill("mi");
  const offered = page.getByRole("group", { name: "Checked off before" });
  await expect(offered.getByRole("button")).toHaveText(/^\s*Milk\s+lactose-free\s*$/);
  await offered.getByRole("button").tap();
  await page
    .getByRole("group", { name: "Also add Milk (lactose-free)? The list already has:" })
    .getByRole("button", { name: "Add too" })
    .tap();

  const brought = { ...request, item: "Milk", uncheck: "uid-1", note: "lactose-free" };
  await expect
    .poll(async () => (await dashboard.asked()).slice(1))
    .toEqual([
      ["smart_groceries/list/add_item", brought],
      ["smart_groceries/list/add_item", { ...brought, add_too: true }],
    ]);
});

test("a long note does not make what is offered wider than the field", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": {
      items: [{ uid: "uid-1", summary: "Milk", note: "the one in the blue carton ".repeat(20) }],
    },
  });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));

  await page.getByRole("textbox", { name: "Add item" }).fill("mi");

  const offered = page.getByRole("group", { name: "Checked off before" });
  const box = (await offered.boundingBox())!;
  const note = (await offered.locator(".note").boundingBox())!;
  expect(note.x + note.width).toBeLessThanOrEqual(box.x + box.width);
  expect(note.height).toBeLessThan(30);
});

test("what is offered is always for what is typed now", async ({ dashboard, page }) => {
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": {
      items: [{ uid: "uid-milk 2 l", summary: "milk 2 l" }],
    },
  });
  await dashboard.hold("smart_groceries/list/find_checked_off");
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
  const field = page.getByRole("textbox", { name: "Add item" });

  await field.fill("mi");
  await expect.poll(() => dashboard.asked()).toHaveLength(1);
  await field.fill("");
  await dashboard.release("smart_groceries/list/find_checked_off");

  await expect.poll(() => dashboard.asked()).toHaveLength(1);
  await expect(page.getByRole("group", { name: "Checked off before" })).toHaveCount(0);
});

test("what is offered lies over the list, until something else is touched", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": {
      items: [{ uid: "uid-milk 2 l", summary: "milk 2 l" }],
    },
  });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
  const heading = page.getByRole("heading", { name: "Fruit and vegetables" });
  const before = await heading.boundingBox();

  await page.getByRole("textbox", { name: "Add item" }).fill("mi");

  const offered = page.getByRole("group", { name: "Checked off before" });
  await expect(offered).toBeVisible();
  expect(await heading.boundingBox()).toEqual(before);

  await page.getByRole("textbox", { name: "Add item" }).press("Escape");
  await expect(offered).toHaveCount(0);

  await page.getByRole("textbox", { name: "Add item" }).fill("mil");
  await expect(offered).toBeVisible();
  await page.getByText("apples").tap();
  await expect(offered).toHaveCount(0);
});

test("the arrow keys choose what is offered, round from the last to the first", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", {
    "smart_groceries/list/find_checked_off": {
      items: [
        { uid: "uid-mild cheddar", summary: "mild cheddar" },
        { uid: "uid-milk 2 l", summary: "milk 2 l" },
      ],
    },
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
  const field = page.getByRole("textbox", { name: "Add item" });
  await field.fill("mi");
  const offered = page.getByRole("group", { name: "Checked off before" });
  const chosen = offered.locator("[aria-current=true]");
  await expect(offered).toBeVisible();

  await field.press("ArrowDown");
  await expect(chosen).toHaveText("mild cheddar");
  await field.press("ArrowDown");
  await expect(chosen).toHaveText("milk 2 l");
  await field.press("ArrowDown");
  await expect(chosen).toHaveText("mild cheddar");
  await field.press("ArrowUp");
  await expect(chosen).toHaveCount(0);
  await field.press("ArrowUp");
  await expect(chosen).toHaveText("milk 2 l");
  await field.press("Enter");

  await expect
    .poll(() => dashboard.asked())
    .toContainEqual([
      "smart_groceries/list/add_item",
      { ...request, item: "milk 2 l", uncheck: "uid-milk 2 l" },
    ]);
  await expect(field).toHaveValue("");
});
