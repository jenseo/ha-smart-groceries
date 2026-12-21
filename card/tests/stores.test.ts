import { expect, test, view, withoutStores } from "./card";

const items = [
  { summary: "milk", section: "dairy" },
  { summary: "apples", section: "produce" },
];
const useStore = (store: string) => [
  "smart_groceries/list/use_store",
  { entity_id: "todo.groceries", store },
];

test("the store that is shown can be switched in a menu", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Market" }).tap();

  await expect.poll(() => dashboard.asked()).toEqual([useStore("market")]);

  await dashboard.send(view(items, { store: "market" }));
  await expect(page.getByRole("button", { name: "Market" })).toBeVisible();
});

test("the list waits while the store is switched", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  await dashboard.hold("smart_groceries/list/use_store");

  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Market" }).tap();

  await expect(page.getByRole("status")).toHaveText("Switching to Market…");
  await expect(page.getByRole("button", { name: "Corner Shop" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  // Without waiting for it to be possible, since it never is.
  await page.getByRole("checkbox", { name: "milk" }).tap({ force: true });
  expect(await dashboard.asked()).toEqual([useStore("market")]);

  await dashboard.release("smart_groceries/list/use_store");
  await expect(page.getByRole("status")).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "milk" })).toBeEnabled();
});

test("the list waits while it is sorted", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { needs_sorting: true }));
  await dashboard.hold("smart_groceries/list/use_store");

  await page.getByRole("button", { name: "Sort" }).tap();

  await expect(page.getByRole("status")).toHaveText("Sorting…");
  await expect(page.getByRole("button", { name: "Sort" })).toHaveCount(0);

  await dashboard.release("smart_groceries/list/use_store");
  await expect(page.getByRole("status")).toHaveCount(0);
});

test("a problem with switching store is explained", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  await dashboard.fail("smart_groceries/list/use_store");

  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Market" }).tap();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect(page.getByRole("button", { name: "Corner Shop" })).toBeVisible();
});

test("a problem is explained in the user's language", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { needs_sorting: true }), { language: "sv" });
  await dashboard.fail("smart_groceries/list/use_store", {
    message: "That store no longer exists",
    translation_domain: "smart_groceries",
    translation_key: "store_removed",
  });

  await page.getByRole("button", { name: "Sortera" }).tap();

  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["Den butiken finns inte längre"]);
});

test("a lost connection is explained", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { needs_sorting: true }));
  // This is what Home Assistant's connection throws, unlike other problems.
  await dashboard.fail("smart_groceries/list/use_store", {
    type: "result",
    success: false,
    error: { code: 3, message: "Connection lost" },
  });

  await page.getByRole("button", { name: "Sort" }).tap();

  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["There is no connection to Home Assistant."]);
});

test("administrators can add a store from the store menu", async ({ dashboard, page }) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Add store" }).tap();

  await expect
    .poll(() => page.evaluate(() => location.pathname))
    .toBe("/config/integrations/integration/smart_groceries");
  expect(await dashboard.asked()).toEqual([]);
});

test("administrators get the store menu also with only one store", async ({
  dashboard,
  page,
}) => {
  const { stores } = view(items);
  await dashboard.show(view(items, { stores: [stores[0]] }));

  await page.getByRole("button", { name: "Corner Shop" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText([
    "Corner Shop",
    "Edit stores",
    "Add store",
  ]);
});

test("administrators can edit the stores from the store menu", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));

  await page.getByRole("button", { name: "Corner Shop" }).tap();
  await page.getByRole("menuitem", { name: "Edit stores" }).tap();

  await expect
    .poll(() => page.evaluate(() => location.pathname))
    .toBe("/config/integrations/integration/smart_groceries");
  expect(await dashboard.asked()).toEqual([]);
});

test.describe("for those who cannot open the setup screens", () => {
  const notAdmin = { user: { is_admin: false } };

  test("the store menu cannot add a store", async ({ dashboard, page }) => {
    await dashboard.show(view(items), notAdmin);

    await page.getByRole("button", { name: "Corner Shop" }).tap();

    await expect(page.getByRole("menuitem")).toHaveText(["Corner Shop", "Market"]);
  });

  test("the only store is shown without a menu", async ({ dashboard, page }) => {
    const { stores } = view(items);
    await dashboard.show(view(items, { stores: [stores[0]] }), notAdmin);

    await expect(page.getByText("Corner Shop")).toBeVisible();
    await expect(page.getByRole("button", { name: "Corner Shop" })).toHaveCount(0);
  });
});

test("a list that is not in order can be sorted for the store that is shown", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await expect(page.getByText("milk")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sort" })).toHaveCount(0);

  await dashboard.send(view(items, { needs_sorting: true }));
  await page.getByRole("button", { name: "Sort" }).tap();

  await expect.poll(() => dashboard.asked()).toEqual([useStore("shop")]);
});

test.describe("without stores", () => {
  const plain = view(
    items.map((item) => ({ ...item, section: null })),
    withoutStores,
  );

  test("the card is a plain list with a link to the setup screens", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(plain);

    await expect(page.getByRole("listitem")).toHaveText(["milk", "apples"]);
    await expect(page.getByRole("heading")).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Add store" })).toHaveAttribute(
      "href",
      "/config/integrations/integration/smart_groceries",
    );
  });

  test("those who cannot open the setup screens get no link", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(plain, { user: { is_admin: false } });

    await expect(page.getByRole("listitem")).toHaveText(["milk", "apples"]);
    await expect(page.getByRole("link")).toHaveCount(0);
  });
});
