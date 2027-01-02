import type { Page } from "@playwright/test";
import { expect, test, view, type Dashboard } from "./card";

const CHECK = "smart_groceries/list/check_items";
const ADD = "smart_groceries/list/add_items";
const request = { entity_id: "todo.groceries", store: "shop" };

/** What the integration answers about items that are not on the list. */
const allNew = (count: number) => ({
  items: Array.from({ length: count }, (_, place) => ({
    result: "added",
    similar: [],
    same_as: place,
  })),
});

/** Paste in the field for adding. Returns whether it is left to the browser, as usual. */
const paste = (page: Page, text: string) =>
  page.getByRole("textbox", { name: "Add item" }).evaluate((field, pasted) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData("text/plain", pasted);
    return field.dispatchEvent(
      new ClipboardEvent("paste", {
        clipboardData,
        bubbles: true,
        cancelable: true,
        composed: true,
      }),
    );
  }, text);

const preview = (page: Page) => page.getByRole("group", { name: "Add these items?" });

const tick = (page: Page, name: string) =>
  preview(page).getByRole("checkbox", { name, exact: true });

async function show(dashboard: Dashboard, answers: object = {}) {
  await dashboard.set("answers", { [ADD]: { done: 0, error: null }, ...answers });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
}

test("pasted lines are shown before they are added, without what is not an item", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(10) });

  const left = await paste(
    page,
    [
      "For the sauce:",
      "- 2 dl cream",
      "* milk 2 l",
      "• salt",
      "",
      "  - [ ] bread",
      "- [x] eggs",
      "☐ butter",
      "☑️ flour  ",
      "☑\uFE0E rice",
      "⬜ sugar",
      "- [ ]",
      "-",
      "   ",
      "3-grain bread",
      "- To serve:",
    ].join("\r\n"),
  );

  expect(left).toBe(false);
  await expect(preview(page).getByRole("listitem")).toHaveText([
    "2 dl cream",
    "milk 2 l",
    "salt",
    "bread",
    "eggs",
    "butter",
    "flour",
    "rice",
    "sugar",
    "3-grain bread",
  ]);
  // Only asked about, so nothing is added yet.
  expect((await dashboard.asked()).map(([name]) => name)).toEqual([CHECK]);
});

test("pasting a single line works as before", async ({ dashboard, page }) => {
  await show(dashboard);

  expect(await paste(page, "milk 2 l")).toBe(true);
  expect(await paste(page, "\n- milk 2 l\n")).toBe(true);

  await expect(preview(page)).toHaveCount(0);
  expect(await dashboard.asked()).toEqual([]);
});

test("one button adds the lines that are still ticked", async ({ dashboard, page }) => {
  await show(dashboard, { [CHECK]: allNew(3), [ADD]: { done: 2, error: null } });
  await paste(page, "bread\nmilk 2 l\nsalt");

  await expect(preview(page).getByRole("checkbox", { checked: true })).toHaveCount(3);
  await tick(page, "milk 2 l").tap();
  // Still there, to be ticked again.
  await expect(preview(page).getByRole("listitem")).toHaveText(["bread", "milk 2 l", "salt"]);
  await expect(tick(page, "milk 2 l")).not.toBeChecked();
  await preview(page).getByRole("button", { name: "Add 2" }).tap();

  await expect
    .poll(async () => (await dashboard.asked()).slice(1))
    .toEqual([[ADD, { ...request, items: ["bread", "salt"] }]]);
  await expect(preview(page)).toHaveCount(0);
  expect(await dashboard.get("messages")).toEqual(["Added to the list: 2"]);
});

test("cancelling adds nothing, and what was typed is still there", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await page.getByRole("textbox", { name: "Add item" }).fill("oat");
  await paste(page, "bread\nmilk");

  await preview(page).getByRole("button", { name: "Cancel" }).tap();

  await expect(preview(page)).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "Add item" })).toHaveValue("oat");
  expect((await dashboard.asked()).map(([name]) => name)).not.toContain(ADD);
});

test("tapping anywhere on a line unticks it, and ticks it again", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await paste(page, "bread\nmilk");

  await preview(page).getByText("milk").tap();
  await expect(tick(page, "milk")).not.toBeChecked();
  await expect(preview(page).getByRole("button", { name: "Add 1" })).toBeEnabled();

  await preview(page).getByText("milk").tap();
  await expect(tick(page, "milk")).toBeChecked();
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeEnabled();
});

test("nothing can be added without a ticked line, but the lines stay", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await paste(page, "bread\nmilk");

  await tick(page, "bread").tap();
  await tick(page, "milk").tap();

  await expect(preview(page).getByRole("listitem")).toHaveText(["bread", "milk"]);
  await expect(preview(page).getByRole("button", { name: "Add 0" })).toBeDisabled();
});

test("a line stays unticked when more are pasted", async ({ dashboard, page }) => {
  await show(dashboard, { [CHECK]: allNew(4) });
  await paste(page, "bread\nmilk");
  await tick(page, "milk").tap();

  await paste(page, "salt\neggs");

  await expect(preview(page).getByRole("button", { name: "Add 3" })).toBeEnabled();
  await expect(tick(page, "milk")).not.toBeChecked();
});

test("what is on the list already is marked, and only added with another amount", async ({
  dashboard,
  page,
}) => {
  const similar = [
    { uid: "1", summary: "milk 2 l" },
    { uid: "2", summary: "milk", note: "lactose-free" },
  ];
  await show(dashboard, {
    [CHECK]: {
      items: [
        { result: "already_there", similar, same_as: 0 },
        { result: "similar", similar, same_as: 1 },
        { result: "added", similar: [], same_as: 2 },
      ],
    },
  });

  await paste(page, "2L Milk\nmilk 1 l\nbread");

  await expect(preview(page).getByRole("listitem")).toHaveText([
    /^\s*2L Milk\s+Already on the list\s*$/,
    /^\s*milk 1 l\s+Already on the list: milk 2 l, milk \(lactose-free\)\s*$/,
    "bread",
  ]);
  await expect(tick(page, "2L Milk")).toBeDisabled();
  await expect(tick(page, "2L Milk")).not.toBeChecked();
  await expect(tick(page, "milk 1 l")).toBeChecked();
  // Tapping the line does nothing either.
  await preview(page).getByText("2L Milk").tap();
  await preview(page).getByRole("button", { name: "Add 2" }).tap();
  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([ADD, { ...request, items: ["milk 1 l", "bread"] }]);
});

test("what is on the list already can be ticked to buy more, if it has an amount", async ({
  dashboard,
  page,
}) => {
  const more = {
    item: "minced meat 2 x 500 g",
    replace: "uid-1",
    otherwise: "500 g minced meat",
  };
  const similar = [{ uid: "uid-1", summary: "minced meat 500 g" }];
  await show(dashboard, {
    [CHECK]: {
      items: [
        { result: "already_there", similar, same_as: 0, more },
        { result: "added", similar: [], same_as: 1 },
      ],
    },
    [ADD]: { done: 2, error: null, undo: null },
  });
  await paste(page, "500 g minced meat\nbread");
  await expect(tick(page, "500 g minced meat")).not.toBeChecked();
  await expect(preview(page).getByRole("button", { name: "Add 1" })).toBeEnabled();

  await tick(page, "500 g minced meat").tap();

  await expect(preview(page).getByRole("listitem").first()).toHaveText(
    /^\s*500 g minced meat\s+Becomes minced meat 2 x 500 g on the list\s*$/,
  );
  await preview(page).getByRole("button", { name: "Add 2" }).tap();
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([ADD, { ...request, items: [more, "bread"] }]);
});

test("nothing can be added if all lines are on the list already", async ({
  dashboard,
  page,
}) => {
  const there = { result: "already_there", similar: [{ uid: "1", summary: "milk" }] };
  await show(dashboard, {
    [CHECK]: { items: [{ ...there, same_as: 0 }, { ...there, same_as: 0 }] },
  });

  await paste(page, "milk\nMilk");

  await expect(preview(page).getByRole("button", { name: "Add 0" })).toBeDisabled();
});

test("a line that is there twice is added once, and goes with the first", async ({
  dashboard,
  page,
}) => {
  const added = { result: "added", similar: [] };
  await show(dashboard, {
    [CHECK]: {
      items: [
        { ...added, same_as: 0 },
        { ...added, same_as: 1 },
        { ...added, same_as: 0 },
      ],
    },
  });
  await paste(page, "salt\nbread\nSalt");
  const lines = preview(page).getByRole("listitem");

  await expect(lines).toHaveText(["salt", "bread", /^\s*Salt\s+Same as above\s*$/]);
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeVisible();
  await expect(tick(page, "Salt")).toBeDisabled();
  await expect(tick(page, "Salt")).not.toBeChecked();
  await tick(page, "salt").tap();

  await expect(preview(page).getByRole("button", { name: "Add 1" })).toBeEnabled();
});

test("nothing is added before it is known what is on the list", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await dashboard.hold(CHECK);

  await paste(page, "bread\nmilk");

  await expect(preview(page).getByRole("listitem")).toHaveText(["bread", "milk"]);
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeDisabled();
  await dashboard.release(CHECK);
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeEnabled();
});

test("lines can be added also if it is not known what is on the list", async ({
  dashboard,
  page,
}) => {
  await show(dashboard);
  await dashboard.fail(CHECK);

  await paste(page, "bread\nmilk");

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeEnabled();
});

test("lines pasted while others are shown come after them", async ({ dashboard, page }) => {
  await show(dashboard, { [CHECK]: allNew(4) });
  await paste(page, "bread\nmilk");

  await paste(page, "salt\neggs");

  await expect(preview(page).getByRole("listitem")).toHaveText([
    "bread",
    "milk",
    "salt",
    "eggs",
  ]);
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([
      CHECK,
      { entity_id: "todo.groceries", items: ["bread", "milk", "salt", "eggs"] },
    ]);
});

test("only so many lines are included, and the card says so", async ({ dashboard, page }) => {
  await show(dashboard, { [CHECK]: allNew(100) });
  const lines = Array.from({ length: 101 }, (_, index) => `thing ${index}`);

  await paste(page, lines.slice(0, 100).join("\n"));
  await expect(preview(page).getByRole("listitem")).toHaveCount(100);
  await expect(preview(page).getByText("Only the first 100 lines")).toHaveCount(0);
  await preview(page).getByRole("button", { name: "Cancel" }).tap();
  await paste(page, lines.join("\n"));

  await expect(preview(page).getByRole("listitem")).toHaveCount(100);
  await expect(preview(page).getByText("Only the first 100 lines are included.")).toBeVisible();
});

test("while lines are added the card says so, and they cannot be changed", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2), [ADD]: { done: 2, error: null } });
  await dashboard.hold(ADD);
  await paste(page, "bread\nmilk");

  await preview(page).getByRole("button", { name: "Add 2" }).tap();

  await expect(preview(page).getByRole("status")).toHaveText("Adding…");
  await expect(preview(page).getByRole("button", { name: /Add|Cancel/ })).toHaveCount(0);
  await expect(preview(page).locator("ul[inert]")).toHaveCount(1);
  // Nor can more be pasted, which would be mixed up with those on their way.
  await expect(page.locator(".add[inert]")).toHaveCount(1);
  await dashboard.release(ADD);
  await expect(preview(page)).toHaveCount(0);
  await expect(page.locator(".add[inert]")).toHaveCount(0);
});

test("lines pasted after some failed are not said to have failed", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, {
    [CHECK]: allNew(3),
    [ADD]: { done: 1, error: { message: "It is full" } },
  });
  await paste(page, "bread\nmilk");
  await preview(page).getByRole("button", { name: "Add 2" }).tap();
  const failed = page.getByRole("group", { name: "These were not added:" });
  await expect(failed.getByRole("listitem")).toHaveText(["milk"]);

  await paste(page, "salt\neggs");

  await expect(failed).toHaveCount(0);
  await expect(preview(page).getByRole("listitem")).toHaveText(["milk", "salt", "eggs"]);
});

test("lines on their way do not come back in a card that shows another list", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, {
    [CHECK]: allNew(2),
    [ADD]: { done: 0, error: { message: "It is full" } },
  });
  await dashboard.hold(ADD);
  await paste(page, "bread\nmilk");
  await preview(page).getByRole("button", { name: "Add 2" }).tap();
  await expect(preview(page).getByRole("status")).toBeVisible();

  await page.evaluate(() =>
    (window as any).card.setConfig({
      type: "custom:smart-groceries-card",
      entity: "todo.summer_house",
    }),
  );
  await dashboard.release(ADD);

  await expect.poll(() => dashboard.get("messages")).toEqual(["It is full"]);
  await expect(page.getByRole("group")).toHaveCount(0);
});

test("lines that were not added stay, to be tried again", async ({ dashboard, page }) => {
  const there = { result: "already_there", similar: [{ uid: "1", summary: "apples" }] };
  const [bread, milk, salt] = allNew(4).items.slice(1);
  await show(dashboard, {
    [CHECK]: { items: [{ ...there, same_as: 0 }, bread, milk, salt] },
    [ADD]: { done: 1, error: { message: "It is full" } },
  });
  await paste(page, "apples\nbread\nmilk\nsalt");
  const button = (name: string) => page.getByRole("button", { name });
  await expect(button("Add 3")).toBeEnabled();
  await dashboard.set("answers", {
    [CHECK]: allNew(2),
    [ADD]: { done: 1, error: { message: "It is full" } },
  });

  await button("Add 3").tap();

  const left = page.getByRole("group", { name: "These were not added:" });
  await expect(left.getByRole("listitem")).toHaveText(["milk", "salt"]);
  expect(await dashboard.get("messages")).toEqual(["It is full"]);
  await dashboard.set("answers", { [ADD]: { done: 2, error: null } });
  await button("Add 2").tap();
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([ADD, { ...request, items: ["milk", "salt"] }]);
  await expect(left).toHaveCount(0);
});

test("all lines stay if there is no answer, such as without a connection", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await dashboard.fail(ADD);
  await paste(page, "bread\nmilk");

  await preview(page).getByRole("button", { name: "Add 2" }).tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  // Not said to be missing, since nobody knows whether they were added.
  await expect(preview(page).getByRole("listitem")).toHaveText(["bread", "milk"]);
  await expect(preview(page).getByRole("button", { name: "Add 2" })).toBeEnabled();
});
