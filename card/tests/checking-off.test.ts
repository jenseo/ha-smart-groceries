import { expect, test, view } from "./card";

const list = view([
  { summary: "apples", section: "produce" },
  { summary: "milk", section: "dairy" },
  { summary: "bread", section: "bakery", completed: true },
]);
const checkedOff = (item: string, status: string) => [
  "todo.update_item",
  { entity_id: "todo.groceries", item: `uid-${item}`, status },
];

test("the checkbox checks an item off", async ({ dashboard, page }) => {
  await dashboard.show(list);

  await page.getByRole("checkbox", { name: "apples" }).tap();

  await expect.poll(() => dashboard.asked()).toEqual([checkedOff("apples", "completed")]);
});

const undone = (item: string) => [
  "smart_groceries/list/add_item",
  {
    entity_id: "todo.groceries",
    store: "shop",
    item,
    add_too: true,
    uncheck: `uid-${item}`,
  },
];

test("checking an item off can be undone, so that a wrong tap is easy to put right", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);

  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect.poll(() => dashboard.get("messages")).toEqual(["apples checked off"]);
  // Short, since it comes after every item checked off in the store.
  expect(await dashboard.get("notification")).toMatchObject({
    duration: 5000,
    action: { text: "Undo" },
  });

  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await page.evaluate(() => (window as any).notification.action.action());

  // Brought back as it was. If another amount of it is left to buy, the item checked off
  // is gone at once, as a duplicate, so it is added beside that again, as it was.
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual(undone("apples"));
});

test("undo brings an item back with its note", async ({ dashboard, page }) => {
  await dashboard.show(view([{ summary: "Milk", section: "dairy", note: "lactose-free" }]));

  await page.getByRole("checkbox", { name: "Milk" }).tap();
  await expect.poll(() => dashboard.get("messages")).toEqual(["Milk checked off"]);
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await page.evaluate(() => (window as any).notification.action.action());

  // It can be gone, as a duplicate of one without a note, so its note is told.
  const [name, sent] = undone("Milk") as [string, object];
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([name, { ...sent, note: "lactose-free" }]);
});

test("only the last item checked off can be undone", async ({ dashboard, page }) => {
  await dashboard.show(list);

  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect.poll(() => dashboard.get("messages")).toHaveLength(1);
  const first = await dashboard.get("notification");
  await page.getByRole("checkbox", { name: "milk" }).tap();
  await expect.poll(() => dashboard.get("messages")).toHaveLength(2);

  // The same message, so that the second replaces the first.
  expect((await dashboard.get("notification")).id).toBe(first.id);
  await page.evaluate(() => (window as any).notification.action.action());
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual(undone("milk"));
});

test("a large area around the checkbox checks an item off too", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  const row = (item: string) => page.getByRole("listitem").filter({ hasText: item });
  const { height } = (await row("apples").boundingBox())!;
  expect(height).toBeGreaterThanOrEqual(48);

  // The corners of 48 by 48 pixels, which is what a thumb needs.
  await row("apples").tap({ position: { x: 2, y: 2 } });
  await expect.poll(() => dashboard.asked()).toHaveLength(1);
  await row("milk").tap({ position: { x: 46, y: height - 2 } });
  await expect.poll(() => dashboard.asked()).toHaveLength(2);
});

test("tapping the rest of the row does nothing", async ({ dashboard, page }) => {
  await dashboard.show(list);
  const row = page.getByRole("listitem").filter({ hasText: "apples" });
  const { width, height } = (await row.boundingBox())!;

  await page.getByText("apples").tap();
  await row.tap({ position: { x: width - 4, y: height / 2 } });

  expect(await dashboard.asked()).toEqual([]);
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
});

test("an item that could not be checked off goes back, with why", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item");

  await page.getByRole("checkbox", { name: "apples" }).tap();

  await expect.poll(() => dashboard.asked()).toHaveLength(1);
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["apples checked off", "It did not work"]);
  // In place of the message with Undo, since there is nothing to undo.
  expect(await dashboard.get("notification")).toEqual({
    id: "smart-groceries-checked-off",
    message: "It did not work",
  });
});

test("items cannot be checked off if the list does not allow it", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list, {
    states: { "todo.groceries": { state: "2", attributes: { supported_features: 1 } } },
  });

  await expect(page.getByRole("checkbox", { name: "apples" })).toBeDisabled();
  await page
    .getByRole("listitem")
    .filter({ hasText: "apples" })
    .tap({ position: { x: 2, y: 2 } });
  expect(await dashboard.asked()).toEqual([]);

  await page.getByText("Checked off (1)").tap();
  await expect(page.getByText("bread")).toBeVisible();
  await expect(page.getByRole("button", { name: "Clear" })).toHaveCount(0);
});

test("checked-off items are in a collapsed group, where they can be brought back", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await expect(page.getByText("milk")).toBeVisible();
  await expect(page.getByText("bread")).toBeHidden();

  await page.getByText("Checked off (1)").tap();
  await expect(page.getByRole("checkbox", { name: "bread" })).toBeChecked();
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await page.getByRole("checkbox", { name: "bread" }).tap();

  // As when it is added, so that the product is never on the list twice.
  await expect
    .poll(() => dashboard.asked())
    .toEqual([
      [
        "smart_groceries/list/add_item",
        {
          entity_id: "todo.groceries",
          store: "shop",
          item: "bread",
          uncheck: "uid-bread",
        },
      ],
    ]);
});

test("bringing back what is left to buy asks or says so, as when adding", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await page.getByText("Checked off (1)").tap();
  const similar = [{ uid: "uid-bread 2", summary: "bread 2 st" }];

  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "already_there", similar },
  });
  await page.getByRole("checkbox", { name: "bread" }).tap();
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["bread is already on the list"]);

  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "similar", similar },
  });
  await page.getByRole("checkbox", { name: "bread" }).tap();
  await page.getByRole("button", { name: "Add too" }).tap();

  // Still the item that was tapped.
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([
      "smart_groceries/list/add_item",
      {
        entity_id: "todo.groceries",
        store: "shop",
        item: "bread",
        add_too: true,
        uncheck: "uid-bread",
      },
    ]);
});

test("the group stays open when the list changes", async ({ dashboard, page }) => {
  await dashboard.show(list);
  await page.getByText("Checked off (1)").tap();

  await dashboard.send(
    view([
      { summary: "milk", section: "dairy", completed: true },
      { summary: "bread", section: "bakery", completed: true },
    ]),
  );

  await expect(page.locator("summary")).toHaveText("Checked off");
  await expect(page.getByText("milk")).toBeVisible();
});

test("the group is still open when items are checked off again after all were cleared", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await page.getByText("Checked off (1)").tap();
  await dashboard.send(view([{ summary: "milk", section: "dairy" }]));
  await expect(page.getByText("Checked off")).toHaveCount(0);

  await dashboard.send(
    view([
      { summary: "milk", section: "dairy" },
      { summary: "bread", section: "bakery", completed: true },
    ]),
  );

  await expect(page.getByRole("checkbox", { name: "bread" })).toBeVisible();
});

test("clearing the group asks first", async ({ dashboard, page }) => {
  await dashboard.show(list);
  await page.getByText("Checked off (1)").tap();

  await dashboard.set("answer", false);
  await page.getByRole("button", { name: "Clear" }).tap();
  await expect
    .poll(() => dashboard.get("dialog"))
    .toMatchObject({ title: "Clear checked-off items?", destructive: true });
  expect(await dashboard.asked()).toEqual([]);

  await dashboard.set("answer", true);
  await page.getByRole("button", { name: "Clear" }).tap();
  await expect
    .poll(() => dashboard.asked())
    .toEqual([["todo.remove_completed_items", { entity_id: "todo.groceries" }]]);
});

test("checked-off items are shown by section, in the store's order", async ({
  dashboard,
  page,
}) => {
  // In the order the integration sends them, with unknown products under "Other".
  await dashboard.show(
    view([
      { summary: "apples", section: "produce", completed: true },
      { summary: "bread", section: "bakery", completed: true },
      { summary: "rolls", section: "bakery", completed: true },
      { summary: "milk", section: "dairy" },
      { summary: "candles", section: "other", completed: true },
    ]),
  );

  await page.getByText("Checked off (4)").tap();

  // Dairy has nothing checked off, so it is not shown.
  await expect
    .poll(() => dashboard.checkedOffSections())
    .toEqual([
      ["Fruit and vegetables", ["apples"]],
      ["Bakery", ["bread", "rolls"]],
      ["Other", ["candles"]],
    ]);
  await expect(page.getByRole("checkbox", { name: "milk" })).not.toBeChecked();
});

test("the group only says how many items it has while it is closed", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  const group = page.locator("summary");

  await page.getByText("Checked off (1)").tap();

  await expect(group).toHaveText("Checked off");
  await group.tap();
  await expect(group).toHaveText("Checked off (1)");
});

test("checkboxes line up with the headings above them", async ({ dashboard, page }) => {
  await dashboard.show(list);

  // Home Assistant's checkbox draws its box where it starts.
  const checkbox = (await page.locator("li ha-checkbox").first().boundingBox())!;
  const name = (await page.locator("section h2 .name").first().boundingBox())!;

  expect(checkbox.x).toBeCloseTo(name.x, 0);
});
