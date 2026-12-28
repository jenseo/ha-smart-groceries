import type { Page } from "@playwright/test";
import { expect, test, view, withoutStores, type Item } from "./card";
import { Finger } from "./finger";

const items: Item[] = [
  { summary: "apples", section: "produce" },
  { summary: "milk", section: "dairy" },
];
const request = { entity_id: "todo.groceries", store: "shop" };
const oneStore = (shown = view(items)) => ({ ...shown, stores: [shown.stores[0]] });

async function editSections(page: Page) {
  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Edit sections" }).tap();
}

test("everyone gets Edit sections in the store menu, also with one store", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(oneStore(), { user: { is_admin: false } });

  await page.getByRole("button", { name: "Corner Shop" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText(["Corner Shop", "Edit sections"]);
});

test("Edit sections shows the headings of all sections, until Done", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await editSections(page);

  await expect(page.getByRole("heading")).toHaveText([
    "Fruit and vegetables",
    "Bakery",
    "Dairy",
    "Other",
    "Not in this store",
  ]);
  await expect(page.getByRole("listitem")).toHaveCount(0);
  await expect(page.getByPlaceholder("Add item")).toHaveCount(0);

  await page.getByRole("button", { name: "Done" }).tap();

  await expect(page.getByRole("heading")).toHaveText(["Fruit and vegetables", "Dairy"]);
  await expect(page.getByRole("listitem")).toHaveCount(2);
});

test("each heading that can be dragged shows a drag icon, also on a touch screen", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await editSections(page);

  const withIcon = page.locator("section").filter({ has: page.locator("ha-svg-icon") });
  await expect(withIcon.getByRole("heading")).toHaveText([
    "Fruit and vegetables",
    "Bakery",
    "Dairy",
  ]);
  for (const icon of await page.locator("section ha-svg-icon").all()) {
    await expect(icon).toBeVisible();
  }
});

test.describe("dragging a heading", () => {
  test.beforeEach(async ({ page }) => {
    await page.clock.install();
  });

  const heading = (page: Page, name: string) =>
    page.locator("section").filter({ has: page.getByRole("heading", { name }) });
  const movedBefore = (section: string, before: string) => [
    "smart_groceries/list/move_section",
    { ...request, section, before },
  ];

  test("a phone ticks each time the place a heading would land changes", async ({
    dashboard,
    page,
  }) => {
    await page.evaluate(() => {
      (window as any).haptics = [];
      window.addEventListener("haptic", (event) =>
        (window as any).haptics.push((event as CustomEvent).detail),
      );
    });
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Dairy" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Bakery"));
    await finger.moveBy(-10);
    await expect(page.getByRole("heading")).toHaveText([
      "Fruit and vegetables",
      "Dairy",
      "Bakery",
      "Other",
      "Not in this store",
    ]);

    expect(await dashboard.get("haptics")).toEqual(["medium", "selection"]);
  });

  test("the others make room while a heading is dragged, so that the gap is where it lands", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Dairy" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Bakery"));
    await finger.moveBy(-10);

    await expect(page.getByRole("heading")).toHaveText([
      "Fruit and vegetables",
      "Dairy",
      "Bakery",
      "Other",
      "Not in this store",
    ]);
    await finger.moveTo(heading(page, "Fruit and vegetables"));
    await finger.moveBy(-10);
    await expect(page.getByRole("heading")).toHaveText([
      "Dairy",
      "Fruit and vegetables",
      "Bakery",
      "Other",
      "Not in this store",
    ]);
    expect(await dashboard.asked()).toEqual([]);
  });

  for (const reducedMotion of ["no-preference", "reduce"] as const) {
    test(`the others glide to their new place, unless motion is reduced (${reducedMotion})`, async ({
      dashboard,
      page,
    }) => {
      await page.emulateMedia({ reducedMotion });
      await dashboard.show(view(items));
      await editSections(page);
      const finger = new Finger(page);

      await finger.press(page.getByRole("heading", { name: "Dairy" }));
      await finger.hold();
      await finger.moveTo(heading(page, "Bakery"));
      await finger.moveBy(-10);
      await expect(page.getByRole("heading").nth(2)).toHaveText("Bakery");

      const gliding = await heading(page, "Bakery").evaluate(
        (element) => element.getAnimations().length,
      );
      expect(gliding).toBe(reducedMotion === "reduce" ? 0 : 1);
    });
  }

  test("the spot where the heading would land is outlined and filled, and it floats above", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const resting = await heading(page, "Bakery").evaluate(
      (element) => getComputedStyle(element).backgroundColor,
    );
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Dairy" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Fruit and vegetables"));
    await finger.moveBy(-10);

    await expect(heading(page, "Dairy")).toHaveCSS("outline-style", "solid");
    await expect(heading(page, "Dairy")).not.toHaveCSS("background-color", resting);
    await expect(heading(page, "Bakery")).toHaveCSS("outline-style", "none");
    await expect(heading(page, "Bakery")).toHaveCSS("background-color", resting);
    // The spot stays where it lands, while the heading follows the finger.
    const spot = (await heading(page, "Dairy").boundingBox())!;
    const lifted = (await page.getByRole("heading", { name: "Dairy" }).boundingBox())!;
    expect(Math.abs(lifted.y - spot.y)).toBeGreaterThan(5);
  });

  test("a heading that is pressed and held goes where it is let go", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Dairy" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Fruit and vegetables"));
    await finger.moveBy(-10);
    await finger.release();

    await expect.poll(() => dashboard.asked()).toEqual([movedBefore("dairy", "produce")]);
    await expect(page.getByRole("heading")).toHaveText([
      "Dairy",
      "Fruit and vegetables",
      "Bakery",
      "Other",
      "Not in this store",
    ]);
  });

  test("past the middle of the headings below, it goes after them, but never after Other", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Fruit and vegetables" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Bakery"));
    await finger.moveBy(10);
    await finger.release();
    await finger.press(page.getByRole("heading", { name: "Bakery" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Other"));
    await finger.moveBy(30);
    await finger.release();

    await expect
      .poll(() => dashboard.asked())
      .toEqual([movedBefore("produce", "dairy"), movedBefore("bakery", "other")]);
  });

  for (const name of ["Other", "Not in this store"]) {
    test(`${name} cannot be moved`, async ({ dashboard, page }) => {
      await dashboard.show(view(items));
      await editSections(page);
      const finger = new Finger(page);

      await finger.press(page.getByRole("heading", { name }));
      await finger.hold();
      await finger.moveTo(heading(page, "Bakery"));
      await finger.release();

      await expect(page.locator(".lifted")).toHaveCount(0);
      expect(await dashboard.asked()).toEqual([]);
    });
  }

  test("a heading dropped below Not in this store lands last before Other", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Bakery" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Not in this store"));
    await finger.moveBy(30);
    await finger.release();

    await expect
      .poll(() => dashboard.asked())
      .toEqual([movedBefore("bakery", "other")]);
  });

  test("dropped where it was, nothing changes", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Bakery" }));
    await finger.hold();
    await finger.moveBy(30);
    await finger.moveBy(-30);
    await finger.release();

    expect(await dashboard.asked()).toEqual([]);
  });

  test("a problem with moving is explained, and the order goes back", async ({
    dashboard,
    page,
  }) => {
    await dashboard.fail("smart_groceries/list/move_section", { message: "Gone" });
    await dashboard.show(view(items));
    await editSections(page);
    const finger = new Finger(page);

    await finger.press(page.getByRole("heading", { name: "Dairy" }));
    await finger.hold();
    await finger.moveTo(heading(page, "Fruit and vegetables"));
    await finger.moveBy(-10);
    await finger.release();

    await expect.poll(() => dashboard.get("messages")).toEqual(["Gone"]);
    await expect(page.getByRole("heading")).toHaveText([
      "Fruit and vegetables",
      "Bakery",
      "Dairy",
      "Other",
      "Not in this store",
    ]);
  });
});

test("a field at the bottom adds a section, last before Other, with Undo", async ({
  dashboard,
  page,
}) => {
  const shown = view(items);
  const [shop, market] = shown.stores;
  const added = view(items, {
    stores: [
      {
        ...shop,
        sections: [...shop.sections.slice(0, 3), { id: "fridge", name: "Fridge" }, ...shop.sections.slice(3)],
      },
      market,
    ],
  });
  await dashboard.set("answers", {
    "smart_groceries/list/add_section": { section: "fridge", before: {} },
  });
  await dashboard.set("changes", {
    "smart_groceries/list/add_section": added,
    "smart_groceries/list/undo_add_section": shown,
  });
  await dashboard.show(shown);
  await editSections(page);

  const field = page.getByPlaceholder("New section");
  await field.fill(" Fridge ");
  await field.press("Enter");

  await expect
    .poll(() => dashboard.asked())
    .toEqual([["smart_groceries/list/add_section", { ...request, name: "Fridge" }]]);
  await expect(page.getByRole("heading")).toHaveText([
    "Fruit and vegetables",
    "Bakery",
    "Dairy",
    "Fridge",
    "Other",
    "Not in this store",
  ]);
  await expect(field).toHaveValue("");
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["Fridge is added to Corner Shop"]);

  await page.evaluate(() => (window as any).notification.action.action());

  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([
      "smart_groceries/list/undo_add_section",
      { ...request, section: "fridge", before: {} },
    ]);
  await expect(page.getByRole("heading")).toHaveCount(5);
});

test("a section that cannot be added is explained, and its name stays in the field", async ({
  dashboard,
  page,
}) => {
  await dashboard.fail("smart_groceries/list/add_section", { message: "Repeated" });
  await dashboard.show(view(items));
  await editSections(page);

  const field = page.getByPlaceholder("New section");
  await field.fill("Dairy");
  await field.press("Enter");

  await expect.poll(() => dashboard.get("messages")).toEqual(["Repeated"]);
  await expect(field).toHaveValue("Dairy");
});

test("Edit sections ends when there is no store to edit", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  await editSections(page);

  await dashboard.send(view(items.map((item) => ({ ...item, section: null })), withoutStores));
  await expect(page.getByRole("listitem")).toHaveCount(2);
  await dashboard.send(view(items));

  await expect(page.getByRole("listitem")).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Done" })).toHaveCount(0);
});
