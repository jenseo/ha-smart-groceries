import type { Page } from "@playwright/test";
import { expect, test, view, withoutStores, type Dashboard } from "./card";

const LIST = "smart_groceries/meal/list";
const SAVE = "smart_groceries/meal/save";
const DELETE = "smart_groceries/meal/delete";
const CHECK = "smart_groceries/list/check_items";
const COMBINE = "smart_groceries/list/combine_items";
const ADD = "smart_groceries/list/add_items";
const entity_id = "todo.groceries";

const carbonara = { id: "1", name: "Carbonara", items: ["pasta", "eggs"] };
const tacos = { id: "2", name: "Taco night", items: ["tortillas", "salsa"] };

const tab = (page: Page, name: string) => page.getByRole("tab", { name });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const field = (page: Page, name: string) => page.getByRole("textbox", { name, exact: true });
const meals = (page: Page) => page.getByRole("list", { name: "Meals" }).locator("> li");
/** The name of a meal, which opens it. */
const name = (page: Page, meal: string) => page.getByRole("button", { name: new RegExp(`^${meal}`) });
const items = (page: Page) => page.getByRole("list", { name: "Items" }).getByRole("listitem");
const written = (page: Page) =>
  expect.poll(() =>
    items(page)
      .getByRole("textbox")
      .evaluateAll((fields) => fields.map((each) => (each as HTMLInputElement).value)),
  );

async function open(dashboard: Dashboard, page: Page, saved: object[], answers: object = {}) {
  await dashboard.set("answers", { [LIST]: { meals: saved }, ...answers });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
  await tab(page, "Meals").tap();
}

const asked = async (dashboard: Dashboard, name: string) =>
  (await dashboard.asked()).filter(([what]) => what === name).map(([, data]) => data);

test("tabs switch between the list and the meals", async ({ dashboard, page }) => {
  await dashboard.set("answers", { [LIST]: { meals: [carbonara, tacos] } });
  await dashboard.show(view([{ summary: "apples", section: "produce" }]));
  await expect(tab(page, "List")).toHaveAttribute("aria-selected", "true");
  // Not asked for until they are shown.
  expect(await dashboard.asked()).toEqual([]);

  await tab(page, "Meals").tap();

  await expect(tab(page, "Meals")).toHaveAttribute("aria-selected", "true");
  await expect(meals(page)).toHaveText([/^\s*Carbonara \(2\)\s*$/, /^\s*Taco night \(2\)\s*$/]);
  await expect(page.getByText("apples")).toHaveCount(0);

  await tab(page, "List").tap();
  await expect(page.getByText("apples")).toBeVisible();
  await expect(meals(page)).toHaveCount(0);
});

test("the card opens on the list, also when it is shown again", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, [tacos]);

  // As when going to another dashboard and back.
  await page.evaluate(() => {
    const { card } = window as any;
    card.remove();
    document.body.append(card);
  });

  await expect(tab(page, "List")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("apples")).toBeVisible();
});

test("after a while in the background the list is shown, but what is typed is kept", async ({
  dashboard,
  page,
}) => {
  await page.clock.install();
  const away = async (time: string) => {
    const look = (state: string) =>
      page.evaluate((visibility) => {
        Object.defineProperty(document, "visibilityState", {
          value: visibility,
          configurable: true,
        });
        document.dispatchEvent(new Event("visibilitychange"));
      }, state);
    await look("hidden");
    await page.clock.fastForward(time);
    await look("visible");
  };
  await open(dashboard, page, []);
  await button(page, "New meal").tap();
  await field(page, "Name").fill("Soup");

  // Such as to copy a recipe.
  await away("09:00");
  await expect(tab(page, "Meals")).toHaveAttribute("aria-selected", "true");

  await away("11:00");
  await expect(tab(page, "List")).toHaveAttribute("aria-selected", "true");
  await tab(page, "Meals").tap();
  await expect(field(page, "Name")).toHaveValue("Soup");
});

test("the button for asking the AI is on a row below the tabs", async ({ dashboard, page }) => {
  await dashboard.show(
    view([{ summary: "apples", section: "produce" }], { can_suggest: true }),
  );

  const tabs = (await page.getByRole("tablist").boundingBox())!;
  const sort = (await button(page, "Sort with AI").boundingBox())!;
  const store = (await page.getByRole("button", { name: "Corner Shop" }).boundingBox())!;
  expect(sort.y).toBeGreaterThanOrEqual(tabs.y + tabs.height);
  expect(tabs.x).toBeGreaterThan(store.x + store.width);
  expect(Math.abs(tabs.y + tabs.height / 2 - store.y - store.height / 2)).toBeLessThan(8);
});

test("meals can be used without stores", async ({ dashboard, page }) => {
  await dashboard.set("answers", { [LIST]: { meals: [tacos] } });
  await dashboard.show(view([{ summary: "apples", section: null }], withoutStores));

  await tab(page, "Meals").tap();

  await expect(meals(page)).toHaveCount(1);
});

test("there are no tabs if nothing can be added to the list", async ({ dashboard, page }) => {
  await dashboard.show(view([{ summary: "apples", section: "produce" }]), {
    states: { "todo.groceries": { state: "0", attributes: { supported_features: 4 } } },
  });

  await expect(page.getByText("apples")).toBeVisible();
  await expect(page.getByRole("tab")).toHaveCount(0);
});

test("without meals, the view says what they are for, and a new one can be made", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, []);
  await expect(page.getByText("No meals yet")).toBeVisible();

  await button(page, "New meal").tap();
  await field(page, "Name").fill(" Taco night ");
  await field(page, "Add item").fill("tortillas");
  await field(page, "Add item").press("Enter");
  // Ready for the next one.
  await expect(field(page, "Add item")).toBeFocused();
  await expect(field(page, "Add item")).toHaveValue("");
  await page.keyboard.type("salsa");
  await page.keyboard.press("Enter");
  // Left in the field, as is easy to do with the last one.
  await field(page, "Add item").fill("minced meat 500 g");
  await written(page).toEqual(["tortillas", "salsa"]);
  await dashboard.set("answers", { [LIST]: { meals: [tacos] } });
  await button(page, "Save").tap();

  await expect(meals(page)).toHaveText([/Taco night/]);
  expect(await asked(dashboard, SAVE)).toEqual([
    { entity_id, name: "Taco night", items: ["tortillas", "salsa", "minced meat 500 g"] },
  ]);
});

test("items can be pasted in a meal, and removed", async ({ dashboard, page }) => {
  await open(dashboard, page, []);
  await button(page, "New meal").tap();

  await field(page, "Add item").evaluate((element) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData("text/plain", "Serves 4\nYou need:\n- pasta\n- eggs\n- pasta");
    element.dispatchEvent(
      new ClipboardEvent("paste", { clipboardData, bubbles: true, cancelable: true, composed: true }),
    );
  });
  await written(page).toEqual(["Serves 4", "pasta", "eggs"]);
  await button(page, "Remove Serves 4").tap();

  await written(page).toEqual(["pasta", "eggs"]);
  await expect(page.getByRole("checkbox")).toHaveCount(0);
});

test("an item can be added with the plus too, as at the list", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, []);
  await button(page, "New meal").tap();

  await field(page, "Add item").tap();
  await page.keyboard.type("salsa");
  await button(page, "Add item").tap();

  await written(page).toEqual(["salsa"]);
  // The keyboard stays, for the next one.
  await expect(field(page, "Add item")).toBeFocused();
  await expect(field(page, "Add item")).toHaveValue("");
});

test("a meal needs a name and an item to be saved", async ({ dashboard, page }) => {
  await open(dashboard, page, []);
  await button(page, "New meal").tap();
  await expect(button(page, "Save")).toBeDisabled();

  await field(page, "Name").fill("Taco night");
  await expect(button(page, "Save")).toBeDisabled();

  await field(page, "Add item").fill("salsa");
  await expect(button(page, "Save")).toBeEnabled();
});

test("only so many items are included in a meal, and the view says so", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, [
    { ...tacos, items: Array.from({ length: 50 }, (_, index) => `thing ${index}`) },
  ]);
  await name(page, "Taco night").tap();
  await button(page, "Edit").tap();
  await expect(page.getByText("Only the first 50 lines")).toHaveCount(0);

  await field(page, "Add item").fill("one more");
  await field(page, "Add item").press("Enter");

  await expect(items(page)).toHaveCount(50);
  await expect(page.getByText("Only the first 50 lines are included.")).toBeVisible();
});

test("tapping a meal's name shows what is in it, and does not choose it", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, [carbonara, tacos]);
  await expect(name(page, "Taco night")).toHaveAttribute("aria-expanded", "false");
  await expect(button(page, "Edit")).toHaveCount(0);

  await name(page, "Taco night").tap();

  await expect(name(page, "Taco night")).toHaveAttribute("aria-expanded", "true");
  await expect(items(page)).toHaveText(["tortillas", "salsa"]);
  await expect(page.getByRole("checkbox", { name: "Taco night" })).not.toBeChecked();

  // One at a time, so that the others stay near.
  await name(page, "Carbonara").tap();
  await expect(items(page)).toHaveText(["pasta", "eggs"]);

  await name(page, "Carbonara").tap();
  await expect(items(page)).toHaveCount(0);
});

test("the text of an item in a meal can be changed", async ({ dashboard, page }) => {
  await open(dashboard, page, [{ ...tacos, items: ["tortillas", "salsa", "cheese"] }]);
  await name(page, "Taco night").tap();
  await button(page, "Edit").tap();

  await items(page).getByRole("textbox").nth(0).fill(" 8 tortillas ");
  // Nothing is left of an item without text, or of one that is there already.
  await items(page).getByRole("textbox").nth(1).fill("");
  await items(page).getByRole("textbox").nth(2).fill("cheddar");
  await items(page).getByRole("textbox").nth(2).press("Enter");
  await expect(field(page, "Add item")).toBeFocused();
  await page.keyboard.type("cheddar");
  await button(page, "Save").tap();

  await expect
    .poll(() => asked(dashboard, SAVE))
    .toEqual([{ entity_id, meal: "2", name: "Taco night", items: ["8 tortillas", "cheddar"] }]);
});

test("a meal can be changed", async ({ dashboard, page }) => {
  await open(dashboard, page, [carbonara, tacos]);

  await name(page, "Taco night").tap();
  await button(page, "Edit").tap();
  await expect(field(page, "Name")).toHaveValue("Taco night");
  await field(page, "Name").fill("Tacos");
  await button(page, "Remove salsa").tap();
  await button(page, "Save").tap();

  await expect
    .poll(() => asked(dashboard, SAVE))
    .toEqual([{ entity_id, meal: "2", name: "Tacos", items: ["tortillas"] }]);
});

test("cancelling changes nothing, and looking at the list keeps what is typed", async ({
  dashboard,
  page,
}) => {
  await open(dashboard, page, [tacos]);
  await button(page, "New meal").tap();
  await field(page, "Name").fill("Soup");

  await tab(page, "List").tap();
  await tab(page, "Meals").tap();
  await expect(field(page, "Name")).toHaveValue("Soup");

  await button(page, "Cancel").tap();
  await expect(meals(page)).toHaveCount(1);
  expect(await asked(dashboard, SAVE)).toEqual([]);
});

test("a meal that cannot be saved stays, with why", async ({ dashboard, page }) => {
  await open(dashboard, page, []);
  await dashboard.fail(SAVE);
  await button(page, "New meal").tap();
  await field(page, "Name").fill("Taco night");
  await field(page, "Add item").fill("salsa");

  await button(page, "Save").tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(field(page, "Name")).toHaveValue("Taco night");
  await written(page).toEqual(["salsa"]);
  await expect(button(page, "Save")).toBeEnabled();
});

test("deleting a meal can be undone", async ({ dashboard, page }) => {
  await open(dashboard, page, [carbonara, tacos]);
  await dashboard.set("answers", { [LIST]: { meals: [carbonara] } });

  await name(page, "Taco night").tap();
  await button(page, "Delete").tap();

  await expect(meals(page)).toHaveText([/Carbonara/]);
  expect(await asked(dashboard, DELETE)).toEqual([{ entity_id, meal: "2" }]);
  await expect.poll(() => dashboard.get("messages")).toEqual(["Taco night deleted"]);

  await dashboard.set("answers", { [LIST]: { meals: [carbonara, tacos] } });
  await page.evaluate(() => (window as any).notification.action.action());
  await expect(meals(page)).toHaveCount(2);
  expect(await asked(dashboard, SAVE)).toEqual([
    { entity_id, meal: "2", name: "Taco night", items: ["tortillas", "salsa"] },
  ]);
});

test("ticked meals show their items in place of the meals, before they are added", async ({
  dashboard,
  page,
}) => {
  const texts = ["pasta", "eggs", "tortillas", "salsa"];
  await open(dashboard, page, [carbonara, tacos], {
    [COMBINE]: {
      items: texts.map((text, place) => ({ text, result: "added", similar: [], same_as: place })),
    },
  });
  await expect(button(page, "Add…")).toHaveCount(0);

  await page.getByRole("checkbox", { name: "Carbonara" }).tap();
  await page.getByRole("checkbox", { name: "Taco night" }).tap();
  await button(page, "Add…").tap();

  const asking = page.getByRole("group", { name: "Add these items?" });
  await expect(asking.getByRole("listitem")).toHaveText(texts);
  await expect(tab(page, "Meals")).toHaveAttribute("aria-selected", "true");
  await expect(meals(page)).toHaveCount(0);
  await expect(page.getByText("apples")).toHaveCount(0);
  await expect(button(page, "Add 4")).toBeEnabled();
  expect(await asked(dashboard, COMBINE)).toEqual([
    { entity_id, sources: [carbonara.items, tacos.items] },
  ]);

  // They are not among what is added at the list, and are kept while it is shown.
  await tab(page, "List").tap();
  await expect(page.getByText("apples")).toBeVisible();
  await expect(asking).toHaveCount(0);
  await tab(page, "Meals").tap();
  await expect(asking.getByRole("listitem")).toHaveText(texts);

  // Back to the meals, to choose others.
  await button(page, "Cancel").tap();
  await expect(asking).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "Carbonara" })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: "Taco night" })).toBeChecked();
});

test("the list is shown when the items of the meals have been added", async ({
  dashboard,
  page,
}) => {
  const added = { result: "added", similar: [] };
  await open(dashboard, page, [carbonara, tacos], {
    [CHECK]: { items: [{ ...added, same_as: 0 }, { ...added, same_as: 1 }] },
    [ADD]: { done: 2, error: null, undo: null },
  });
  await page.getByRole("checkbox", { name: "Taco night" }).tap();
  await button(page, "Add…").tap();

  await button(page, "Add 2").tap();

  await expect(tab(page, "List")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("apples")).toBeVisible();
  await expect.poll(() => dashboard.get("messages")).toEqual(["Added to the list: 2"]);
  // Ready for the next time.
  await tab(page, "Meals").tap();
  await expect(page.getByRole("checkbox", { name: "Taco night" })).not.toBeChecked();
});

test("items of meals that could not be added stay, with the meals", async ({
  dashboard,
  page,
}) => {
  const added = { result: "added", similar: [] };
  await open(dashboard, page, [tacos], {
    [CHECK]: { items: [{ ...added, same_as: 0 }, { ...added, same_as: 1 }] },
    [ADD]: { done: 1, error: { code: "unknown_error", message: "It is full" }, undo: null },
  });
  await page.getByRole("checkbox", { name: "Taco night" }).tap();
  await button(page, "Add…").tap();

  await button(page, "Add 2").tap();

  await expect(button(page, "Add 1")).toBeVisible();
  await expect(tab(page, "Meals")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("salsa")).toBeVisible();
});

test("meals can be added also if they could not be combined", async ({ dashboard, page }) => {
  await open(dashboard, page, [carbonara, tacos]);
  await dashboard.fail(COMBINE);
  await page.getByRole("checkbox", { name: "Carbonara" }).tap();
  await page.getByRole("checkbox", { name: "Taco night" }).tap();

  await button(page, "Add…").tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(button(page, "Add 4")).toBeEnabled();
});

test("one ticked meal is asked about by its name", async ({ dashboard, page }) => {
  await open(dashboard, page, [carbonara, tacos], { [CHECK]: { items: [] } });
  await dashboard.hold(CHECK);

  await page.getByRole("checkbox", { name: "Taco night" }).tap();
  await button(page, "Add…").tap();

  await expect(
    page.getByRole("group", { name: "Add Taco night?" }).getByRole("listitem"),
  ).toHaveText(["tortillas", "salsa"]);
});

test("meals that cannot be loaded say why", async ({ dashboard, page }) => {
  await dashboard.fail(LIST);
  await open(dashboard, page, []);

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(page.getByText("No meals yet")).toHaveCount(0);
});
