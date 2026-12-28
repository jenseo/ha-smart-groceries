import type { Page } from "@playwright/test";
import { expect, test, view } from "./card";
import { Finger } from "./finger";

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

test("collapsed sections stay collapsed after reloading the page", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();

  await dashboard.open();
  await dashboard.show(view(items));

  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (2)");
  await expect(heading(page, "Dairy")).toHaveText("Dairy");
});

test("each store and list has its own collapsed sections", async ({ dashboard, page }) => {
  const other = [{ summary: "candles", section: "other" }];
  await dashboard.show(view(other));
  await heading(page, "Other").tap();

  await dashboard.send(view(other, { store: "market" }));
  await expect(heading(page, "Other")).toHaveText("Other");

  await dashboard.send(view(other));
  await expect(heading(page, "Other")).toHaveText("Other (1)");

  await dashboard.open();
  await page.evaluate(() => (window as any).showCard({}, { entity: "todo.summer_house" }));
  await dashboard.send(view(other));
  await expect(heading(page, "Other")).toHaveText("Other");
});

test("an item added to a collapsed section only raises its count", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();

  await dashboard.send(view([...items, { summary: "carrots", section: "produce" }]));

  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (3)");
  await expect(page.getByText("carrots")).toHaveCount(0);
});

test("an item can be dragged to a collapsed section, which stays collapsed", async ({
  dashboard,
  page,
}) => {
  await page.clock.install();
  await dashboard.show(view(items));
  await heading(page, "Fruit and vegetables").tap();
  const finger = new Finger(page);

  await finger.press(page.getByRole("listitem").filter({ hasText: "milk" }));
  await finger.hold();
  await finger.moveTo(page.locator("section[data-id=produce]"));
  await finger.release();

  await expect.poll(() => dashboard.asked()).toEqual([
    [
      "smart_groceries/list/move_item",
      { entity_id: "todo.groceries", store: "shop", item: "milk", section: "produce" },
    ],
  ]);
  await expect(heading(page, "Fruit and vegetables")).toHaveText("Fruit and vegetables (2)");
  await expect(heading(page, "Fruit and vegetables")).toHaveAttribute("aria-expanded", "false");
});

test("a collapsed Other still explains how to teach a new store", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(
    view([{ summary: "milk", section: "other" }], { has_corrections: false }),
  );

  await heading(page, "Other").tap();

  await expect(page.locator("section[data-id=other]")).toContainText(
    "Drag items to their section",
  );
  expect(await dashboard.sections()).toEqual([["Other", []]]);
});

test.describe("Not in this store", () => {
  const withElsewhere = [
    { summary: "candles", section: "other" },
    { summary: "bread", section: "not_in_store" },
    { summary: "rolls", section: "not_in_store" },
  ];

  test("is last and collapsed at first, with how many items there are", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(withElsewhere));

    expect(await dashboard.sections()).toEqual([
      ["Other", ["candles"]],
      ["Not in this store", []],
    ]);
    await expect(heading(page, "Not in this store")).toHaveText("Not in this store (2)");
    await expect(heading(page, "Not in this store")).toHaveAttribute("aria-expanded", "false");
  });

  test("stays open while the card is shown, only in the store it was opened in", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(withElsewhere));
    await heading(page, "Not in this store").tap();
    expect(await dashboard.sections()).toEqual([
      ["Other", ["candles"]],
      ["Not in this store", ["bread", "rolls"]],
    ]);

    await dashboard.send(view(withElsewhere, { store: "market" }));
    await expect(heading(page, "Not in this store")).toHaveText("Not in this store (2)");

    await dashboard.send(view(withElsewhere));
    await expect(heading(page, "Not in this store")).toHaveText("Not in this store");
    await heading(page, "Not in this store").tap();
    await expect(heading(page, "Not in this store")).toHaveText("Not in this store (2)");
  });

  test("is collapsed again after reloading the page, unlike other sections", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(withElsewhere));
    await heading(page, "Not in this store").tap();
    await heading(page, "Other").tap();

    await dashboard.open();
    await dashboard.show(view(withElsewhere));

    await expect(heading(page, "Not in this store")).toHaveText("Not in this store (2)");
    await expect(heading(page, "Other")).toHaveText("Other (1)");
  });

  test("is not shown while empty", async ({ dashboard, page }) => {
    await dashboard.show(view(items));

    await expect(heading(page, "Not in this store")).toHaveCount(0);
  });

  test("has a paler heading, but items like any other", async ({ dashboard, page }) => {
    await dashboard.show(view(withElsewhere));
    await heading(page, "Not in this store").tap();
    const weight = (id: string) =>
      page
        .locator(`section[data-id=${id}] .name`)
        .evaluate((element) => Number(getComputedStyle(element).fontWeight));
    const look = (id: string) =>
      page
        .locator(`section[data-id=${id}] li span`)
        .first()
        .evaluate((element) => {
          const { color, fontWeight, opacity } = getComputedStyle(element);
          return { color, fontWeight, opacity };
        });

    expect(await weight("not_in_store")).toBeLessThan(await weight("other"));
    expect(await look("not_in_store")).toEqual(await look("other"));
  });

  test("does not explain how to teach the store", async ({ dashboard, page }) => {
    await dashboard.show(view(withElsewhere, { has_corrections: false }));

    await expect(page.locator(".how-to-teach")).toHaveCount(1);
    await expect(page.locator("section[data-id=other] .how-to-teach")).toHaveCount(1);
  });

  test("an item can be dragged there while it is empty", async ({ dashboard, page }) => {
    await page.clock.install();
    await dashboard.show(view(items));
    const finger = new Finger(page);

    await finger.press(page.getByRole("listitem").filter({ hasText: "milk" }));
    await finger.hold();
    await finger.moveTo(page.locator("section[data-id=not_in_store]"));
    await finger.release();

    await expect.poll(() => dashboard.asked()).toEqual([
      [
        "smart_groceries/list/move_item",
        { entity_id: "todo.groceries", store: "shop", item: "milk", section: "not_in_store" },
      ],
    ]);
  });
});

test("the count is lighter than the name, so that it reads as an aside", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view([...items, { summary: "tea", section: "dairy", completed: true }]));
  await heading(page, "Fruit and vegetables").tap();
  const weight = (selector: string) =>
    page.locator(selector).first().evaluate((element) => Number(getComputedStyle(element).fontWeight));

  expect(await weight(".toggle .count")).toBeLessThan(await weight(".toggle .name"));
  expect(await weight("summary .count")).toBeLessThan(await weight("summary"));
  await expect(page.locator("summary")).toHaveText("Checked off (1)");
});

const line = (page: Page, selector: string) =>
  page
    .locator(selector)
    .evaluate((element) => getComputedStyle(element, "::before").borderTopStyle);

test("a faint line keeps collapsed sections apart, as between items", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view([...items, { summary: "candles", section: "other" }]));
  await heading(page, "Fruit and vegetables").tap();

  expect(await line(page, "section[data-id=dairy] .toggle")).toBe("solid");
  expect(await line(page, "section[data-id=produce] .toggle")).toBe("none");
  // Not after an open section, whose last item is apart from it already.
  expect(await line(page, "section[data-id=other] .toggle")).toBe("none");
});

test.describe("with a mouse", () => {
  test.use({ hasTouch: false, isMobile: false });

  const visible = (page: Page, selector: string) =>
    page
      .locator(selector)
      .evaluate((element) => getComputedStyle(element, "::before").opacity !== "0");

  test("the lines around what is hovered go, so that its highlight is whole", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(
      view([...items, { summary: "cherries", section: "produce" }, { summary: "tea", section: "other" }]),
    );
    const rows = page.locator("section[data-id=produce] li");
    expect(await visible(page, "section[data-id=produce] li:nth-child(2)")).toBe(true);

    await rows.nth(1).getByText("bananas").hover();

    expect(await visible(page, "section[data-id=produce] li:nth-child(2)")).toBe(false);
    expect(await visible(page, "section[data-id=produce] li:nth-child(3)")).toBe(false);

    await heading(page, "Dairy").click();
    await heading(page, "Dairy").hover();
    expect(await visible(page, "section[data-id=other] .toggle")).toBe(false);
  });
});
