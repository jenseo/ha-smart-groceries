import { expect, test, view } from "./card";

const milk = view([{ summary: "milk", section: "dairy" }]);
const bread = view([{ summary: "bread", section: "bakery" }]);

test("changes made elsewhere are shown", async ({ dashboard, page }) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await dashboard.send(bread);

  await expect(page.getByText("bread")).toBeVisible();
  await expect(page.getByText("milk")).toHaveCount(0);
});

test("the card continues after Home Assistant has restarted", async ({
  dashboard,
  page,
}) => {
  await page.clock.install();
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  // Home Assistant answers before Smart Groceries has started.
  await dashboard.fail("smart_groceries/list/subscribe");
  await page.evaluate(() => (window as any).reconnect());
  await expect(page.getByRole("alert")).toHaveText("The list is not available right now.");

  await dashboard.recover("smart_groceries/list/subscribe");
  await dashboard.send(bread);
  await page.clock.runFor(10_000);

  await expect(page.getByText("bread")).toBeVisible();
});

test("a list that is not available is explained", async ({ dashboard, page }) => {
  await dashboard.show(view(null));
  await expect(page.getByRole("alert")).toHaveText("The list is not available right now.");

  await dashboard.send(milk);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("a list with nothing left to buy says so", async ({ dashboard, page }) => {
  await dashboard.show(view([{ summary: "milk", section: "dairy", completed: true }]));

  await expect(page.getByText("Nothing left to buy.")).toBeVisible();
});

test("the card only says its name when nothing is left to buy", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();
  await expect(page.getByText("Smart Groceries")).toHaveCount(0);

  await dashboard.send(view([]));

  await expect(page.getByText("Smart Groceries")).toBeVisible();
});

test("another list can be chosen while the card is shown", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await page.evaluate(() =>
    (window as any).card.setConfig({
      type: "custom:smart-groceries-card",
      entity: "todo.summer_house",
    }),
  );

  await expect.poll(() => page.evaluate("subscribedTo()")).toEqual(["todo.summer_house"]);
});

test("a card that is removed and put back follows the list once", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await page.evaluate(() => (window as any).card.remove());
  await expect.poll(() => page.evaluate("subscribedTo()")).toEqual([]);

  await page.evaluate(() => document.body.append((window as any).card));
  await expect.poll(() => page.evaluate("subscribedTo()")).toEqual(["todo.groceries"]);
});
