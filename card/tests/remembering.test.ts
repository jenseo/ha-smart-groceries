import { expect, test, view } from "./card";

const milk = view([{ summary: "milk", section: "dairy" }]);
const bread = view([{ summary: "bread", section: "bakery" }]);

// Loading the page again: the integration has not answered yet when the card is shown.
test("a list shown before is shown at once after reloading the page", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await dashboard.open();
  await page.evaluate(() => (window as any).showCard());

  await expect(page.getByText("milk")).toBeVisible();
  await expect(page.getByRole("button", { name: "Corner Shop" })).toBeVisible();

  await dashboard.send(bread);
  await expect(page.getByText("bread")).toBeVisible();
  await expect(page.getByText("milk")).toHaveCount(0);
});

test("a card that is made again shows the list at once", async ({ dashboard, page }) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();
  // Like a pop-up that is opened again, before the integration has answered.
  await page.evaluate(() => ((window as any).view = undefined));

  await page.evaluate(() => (window as any).showCard());

  await expect(page.getByText("milk")).toBeVisible();
});

test("a remembered list is not shown for another list", async ({ dashboard, page }) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await dashboard.open();
  await page.evaluate(() =>
    (window as any).showCard({}, { entity: "todo.summer_house" }),
  );

  await expect.poll(() => page.evaluate("subscribedTo()")).toEqual(["todo.summer_house"]);
  await expect(page.getByText("milk")).toHaveCount(0);
});

test("a remembered list is replaced if the list is gone", async ({ dashboard, page }) => {
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  await dashboard.send(view(null));
  await expect(page.getByRole("alert")).toBeVisible();
  await dashboard.open();
  await page.evaluate(() => (window as any).showCard());

  await expect.poll(() => page.evaluate("subscribedTo()")).toEqual(["todo.groceries"]);
  await expect(page.getByText("milk")).toHaveCount(0);
});

test("a remembered list is kept if the integration does not answer yet", async ({
  dashboard,
  page,
}) => {
  await page.clock.install();
  await dashboard.show(milk);
  await expect(page.getByText("milk")).toBeVisible();

  // Such as while Home Assistant restarts, before Smart Groceries has started.
  await dashboard.open();
  await dashboard.fail("smart_groceries/list/subscribe");
  await page.evaluate(() => (window as any).showCard());
  await expect(page.getByRole("alert")).toHaveText("The list is not available right now.");
  await dashboard.open();
  await page.evaluate(() => (window as any).showCard());

  await expect(page.getByText("milk")).toBeVisible();
});

test("checked-off items are not remembered, only how many there are", async ({
  dashboard,
  page,
}) => {
  const list = view([
    { summary: "milk", section: "dairy" },
    { summary: "bread", section: "bakery", completed: true },
  ]);
  await dashboard.show(list);
  await page.getByText("Checked off (1)").tap();
  await expect(page.getByText("bread")).toBeVisible();

  await dashboard.open();
  await page.evaluate(() => (window as any).showCard());

  await expect(page.getByText("Checked off (1)")).toBeVisible();
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage }));
  expect(stored).toContain("milk");
  expect(stored).not.toContain("bread");
});
