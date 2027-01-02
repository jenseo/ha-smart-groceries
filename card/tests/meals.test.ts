import type { Page } from "@playwright/test";
import { expect, test, view, type Dashboard } from "./card";

const FIND = "smart_groceries/list/find_checked_off";
const CHECK = "smart_groceries/list/check_items";
const ADD = "smart_groceries/list/add_items";
const UNDO = "smart_groceries/list/undo_add_items";
const SAVE = "smart_groceries/meal/save";
const entity_id = "todo.groceries";

const tacos = { id: "1", name: "Taco night", items: ["tortillas", "minced meat 500 g", "salsa"] };

const allNew = (count: number) => ({
  items: Array.from({ length: count }, (_, place) => ({
    result: "added",
    similar: [],
    same_as: place,
  })),
});

const field = (page: Page) => page.getByRole("textbox", { name: "Add item" });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const meals = (page: Page) => page.getByRole("group", { name: "Meals" });
const lines = (page: Page, title: string) =>
  page.getByRole("group", { name: title }).getByRole("listitem");

const paste = (page: Page, text: string) =>
  field(page).evaluate((element, pasted) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData("text/plain", pasted);
    element.dispatchEvent(
      new ClipboardEvent("paste", {
        clipboardData,
        bubbles: true,
        cancelable: true,
        composed: true,
      }),
    );
  }, text);

async function show(dashboard: Dashboard, answers: object = {}) {
  await dashboard.set("answers", {
    [FIND]: { meals: [tacos], items: [{ uid: "uid-1", summary: "tacky glue" }] },
    [CHECK]: allNew(3),
    ...answers,
  });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
}

test("a meal is offered while typing, and shows its items before they are added", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [ADD]: { done: 2, error: null, undo: null } });

  await field(page).fill("tac");
  await expect(meals(page).getByRole("button")).toHaveText([/^\s*Taco night\s+\(3\)\s*$/]);
  // The checked-off items come after it, as usual.
  await expect(
    page.getByRole("group", { name: "Checked off before" }).getByRole("button"),
  ).toHaveText(["tacky glue"]);
  await meals(page).getByRole("button").tap();

  await expect(lines(page, "Add Taco night?")).toHaveText(tacos.items);
  await expect(field(page)).toHaveValue("");
  await expect(meals(page)).toHaveCount(0);
  expect((await dashboard.asked()).map(([name]) => name)).not.toContain(ADD);

  await page.getByRole("checkbox", { name: "salsa" }).tap();
  await button(page, "Add 2").tap();

  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([ADD, { entity_id, store: "shop", items: ["tortillas", "minced meat 500 g"] }]);
  await expect(page.getByRole("group", { name: "Add Taco night?" })).toHaveCount(0);
});

test("the arrow keys go through the meals and then the checked-off items", async ({
  dashboard,
  page,
}) => {
  await show(dashboard);
  await field(page).fill("tac");
  await expect(meals(page)).toBeVisible();

  await field(page).press("ArrowDown");
  await field(page).press("ArrowDown");
  await expect(button(page, "tacky glue")).toHaveAttribute("aria-current", "true");
  await field(page).press("ArrowUp");
  await field(page).press("Enter");

  await expect(lines(page, "Add Taco night?")).toHaveCount(3);
});

test("adding several items can be undone", async ({ dashboard, page }) => {
  const undo = [{ uid: "uid-2" }, { uid: "uid-3", was: { uid: "uid-3", summary: "salsa" } }];
  await show(dashboard, { [ADD]: { done: 3, error: null, undo } });
  await field(page).fill("tac");
  await meals(page).getByRole("button").tap();

  await button(page, "Add 3").tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["Added to the list: 2"]);
  await page.evaluate(() => (window as any).notification.action.action());
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([UNDO, { entity_id, undo }]);
});

test("there is no Undo if the list cannot undo it", async ({ dashboard, page }) => {
  await show(dashboard, { [ADD]: { done: 3, error: null, undo: null } });
  await field(page).fill("tac");
  await meals(page).getByRole("button").tap();

  await button(page, "Add 3").tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["Added to the list: 3"]);
  expect(await dashboard.get("notification")).not.toHaveProperty("action");
});

test("pasted lines can be saved as a meal, also those that are not added now", async ({
  dashboard,
  page,
}) => {
  const [first, second, third] = allNew(3).items;
  await show(dashboard, {
    [CHECK]: {
      items: [{ ...first, result: "already_there" }, second, third, { ...third, same_as: 1 }],
    },
  });
  await dashboard.set("typed", " Taco night ");
  await paste(page, "salsa\ntortillas\ncheese\nTortillas");
  await page.getByRole("checkbox", { name: "cheese" }).tap();

  await button(page, "Save as meal").tap();

  // Each once, and the lines are still there to be added.
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toEqual([SAVE, { entity_id, name: "Taco night", items: ["salsa", "tortillas", "cheese"] }]);
  await expect.poll(() => dashboard.get("messages")).toEqual(["Taco night is saved as a meal"]);
  await expect(lines(page, "Add Taco night?")).toHaveCount(4);
  await expect(button(page, "Add 1")).toBeEnabled();
  // It is saved already.
  await expect(button(page, "Save as meal")).toHaveCount(0);
});

test("nothing is saved without a name", async ({ dashboard, page }) => {
  await show(dashboard);
  await dashboard.set("typed", null);
  await paste(page, "salsa\ntortillas\ncheese");

  await button(page, "Save as meal").tap();

  await expect.poll(() => dashboard.get("dialog")).toMatchObject({ title: "Save as meal" });
  expect((await dashboard.asked()).map(([name]) => name)).toEqual([CHECK]);
  await expect(button(page, "Save as meal")).toBeVisible();
});

test("a meal that could not be saved can be saved again", async ({ dashboard, page }) => {
  await show(dashboard);
  await dashboard.set("typed", "Taco night");
  await dashboard.fail(SAVE);
  await paste(page, "salsa\ntortillas\ncheese");

  await button(page, "Save as meal").tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(button(page, "Save as meal")).toBeVisible();
});

test("a meal chosen while lines are shown comes after them, to save them together", async ({
  dashboard,
  page,
}) => {
  await show(dashboard, { [CHECK]: allNew(2) });
  await paste(page, "beans\nrice");
  await dashboard.set("answers", { [FIND]: { meals: [tacos], items: [] }, [CHECK]: allNew(5) });

  await field(page).fill("tac");
  await meals(page).getByRole("button").tap();

  await expect(lines(page, "Add these items?")).toHaveText(["beans", "rice", ...tacos.items]);
  await expect(button(page, "Save as meal")).toBeVisible();
});
