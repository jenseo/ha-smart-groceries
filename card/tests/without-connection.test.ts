import type { Page } from "@playwright/test";
import { expect, test, view } from "./card";

const list = view([
  { summary: "apples", section: "produce" },
  { summary: "milk", section: "dairy" },
]);

test("an item goes to the checked-off ones at once, before there is an answer", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.hold("todo.update_item");

  await page.getByRole("checkbox", { name: "apples" }).tap();

  await expect.poll(() => dashboard.sections()).toEqual([["Dairy", ["milk"]]]);
  await expect.poll(() => dashboard.get("messages")).toEqual(["apples checked off"]);
  await page.getByText("Checked off (1)").tap();
  await expect(page.getByRole("checkbox", { name: "apples" })).toBeChecked();
});

test("an item can be taken back before there is an answer", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.hold("todo.update_item");
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });

  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect.poll(() => dashboard.get("messages")).toHaveLength(1);
  await page.evaluate(() => void (window as any).notification.action.action());

  // Back at once, but brought back in the list only once it has been checked off there.
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  expect((await dashboard.asked()).map(([name]) => name)).toEqual(["todo.update_item"]);
  await dashboard.release("todo.update_item");
  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toMatchObject(["smart_groceries/list/add_item", { item: "apples", add_too: true }]);
});

const waiting = (page: Page) => page.getByRole("img", { name: "Waiting for connection" });

/** What Home Assistant's connection says when it is lost. */
const lost = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };
const APPLES = [
  "todo.update_item",
  { entity_id: "todo.groceries", item: "uid-apples", status: "completed" },
];

test("an item checked off without a connection waits, and is sent when it is back", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);

  await page.getByRole("checkbox", { name: "apples" }).tap();

  // The usual message, not that something went wrong.
  await expect(waiting(page)).toBeVisible();
  expect(await dashboard.get("messages")).toEqual(["apples checked off"]);
  await expect.poll(() => dashboard.sections()).toEqual([["Dairy", ["milk"]]]);
  expect(await dashboard.asked()).toEqual([APPLES]);

  await dashboard.recover("todo.update_item");
  await page.evaluate(() => (window as any).reconnect());

  await expect.poll(() => dashboard.asked()).toEqual([APPLES, APPLES]);
  await expect(waiting(page)).toHaveCount(0);
  await expect.poll(() => dashboard.sections()).toEqual([["Dairy", ["milk"]]]);
});

test("what others did meanwhile is left as it is", async ({ dashboard, page }) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await page.getByRole("checkbox", { name: "milk" }).tap();
  await expect.poll(() => dashboard.asked()).toHaveLength(2);

  // The apples are deleted, and the milk is checked off, which can also be by the card
  // itself, if only the answer was lost.
  await dashboard.recover("todo.update_item");
  await dashboard.set(
    "view",
    view([{ summary: "milk", section: "dairy", completed: true }]),
  );
  await page.evaluate(() => (window as any).reconnect());

  await expect(waiting(page)).toHaveCount(0);
  await expect(page.getByText("Checked off (1)")).toBeVisible();
  expect(await dashboard.asked()).toHaveLength(2);
  expect(await dashboard.get("messages")).toEqual(["apples checked off", "milk checked off"]);
});

test("what waits is still there after reloading the page", async ({ dashboard, page }) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect(waiting(page)).toBeVisible();

  await dashboard.open();
  await page.evaluate(() => (window as any).showCard());
  await expect(waiting(page)).toBeVisible();
  expect(await dashboard.sections()).toEqual([["Dairy", ["milk"]]]);

  await dashboard.send(list);
  await expect.poll(() => dashboard.asked()).toEqual([APPLES]);
  await expect(waiting(page)).toHaveCount(0);

  // Sent once, and not again the next time.
  await dashboard.open();
  await dashboard.show(list);
  await expect(page.getByRole("checkbox", { name: "apples" })).toBeVisible();
  expect(await dashboard.asked()).toEqual([]);
});

test("an item that is still being sent is remembered if the page is closed", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  // As when reception is gone, but the phone has not noticed yet.
  await dashboard.hold("todo.update_item");
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect.poll(() => dashboard.asked()).toHaveLength(1);

  await dashboard.open();
  await dashboard.show(list);

  await expect.poll(() => dashboard.asked()).toEqual([APPLES]);
});

test("unchecking an item that waits takes it back", async ({ dashboard, page }) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await page.getByText("Checked off (1)").tap();
  await expect(waiting(page)).toHaveCount(2);

  await page.getByRole("checkbox", { name: "apples" }).tap();

  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  await expect(waiting(page)).toHaveCount(0);
  await dashboard.open();
  await dashboard.show(list);
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  expect(await dashboard.asked()).toEqual([]);
});

for (const [hours, sent] of [
  [11, [APPLES]],
  [13, []],
] as const) {
  test(`an item checked off ${hours} hours ago is ${sent.length ? "sent" : "left to buy again"}`, async ({
    dashboard,
    page,
  }) => {
    await page.clock.install();
    await dashboard.show(list);
    await dashboard.fail("todo.update_item", lost);
    await page.getByRole("checkbox", { name: "apples" }).tap();
    await expect(waiting(page)).toBeVisible();
    await dashboard.recover("todo.update_item");
    await dashboard.set("asked", []);

    // The phone has been in a pocket, with the card open.
    await page.clock.fastForward(hours * 60 * 60 * 1000);
    await page.evaluate(() => (window as any).reconnect());

    await expect(waiting(page)).toHaveCount(0);
    expect(await dashboard.asked()).toEqual(sent);
    await expect(page.getByRole("checkbox", { name: "apples" })).toHaveCount(
      sent.length ? 0 : 1,
    );
  });
}

test("the list stays if the connection is lost when the checked-off items are opened", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await dashboard.fail("smart_groceries/list/subscribe", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await page.getByText("Checked off (1)").tap();
  await expect.poll(() => dashboard.subscriptions()).toHaveLength(2);

  await expect(page.getByRole("checkbox", { name: "apples" })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: "milk" })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("what waits is sent one at a time, and the rest if the connection is lost again", async ({
  dashboard,
  page,
}) => {
  const MILK = [
    "todo.update_item",
    { entity_id: "todo.groceries", item: "uid-milk", status: "completed" },
  ];
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await page.getByRole("checkbox", { name: "milk" }).tap();
  await expect.poll(() => dashboard.asked()).toEqual([APPLES, MILK]);
  await dashboard.set("asked", []);

  // Lost again before there is an answer to the first.
  await dashboard.hold("todo.update_item");
  await page.evaluate(() => (window as any).reconnect());
  await expect.poll(() => dashboard.asked()).toEqual([APPLES]);
  await dashboard.release("todo.update_item");
  await expect(waiting(page)).toBeVisible();
  expect(await dashboard.asked()).toEqual([APPLES]);

  await dashboard.recover("todo.update_item");
  await page.evaluate(() => (window as any).reconnect());
  await expect.poll(() => dashboard.asked()).toEqual([APPLES, APPLES, MILK]);
  await expect(waiting(page)).toHaveCount(0);
});

test("an item that waited but cannot be checked off goes back, with why", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect(waiting(page)).toBeVisible();

  await dashboard.fail("todo.update_item");
  await page.evaluate(() => (window as any).reconnect());

  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  await expect
    .poll(() => dashboard.get("messages"))
    .toEqual(["apples checked off", "It did not work"]);
});

test("an item taken back is brought back if only the answer was lost", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await dashboard.set("answers", {
    "smart_groceries/list/add_item": { result: "added", similar: [] },
  });
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect(waiting(page)).toBeVisible();
  await page.evaluate(() => void (window as any).notification.action.action());
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  expect(await dashboard.asked()).toEqual([APPLES]);

  // The list had saved it after all.
  await dashboard.set(
    "view",
    view([
      { summary: "apples", section: "produce", completed: true },
      { summary: "milk", section: "dairy" },
    ]),
  );
  await page.evaluate(() => (window as any).reconnect());

  await expect
    .poll(async () => (await dashboard.asked()).at(-1))
    .toMatchObject(["smart_groceries/list/add_item", { item: "apples", add_too: true }]);
});

test("the rest is sent also if it cannot be told why an item was refused", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await page.getByRole("checkbox", { name: "milk" }).tap();
  await expect.poll(() => dashboard.asked()).toHaveLength(2);
  await dashboard.set("asked", []);

  await dashboard.fail("todo.update_item", {
    translation_domain: "todo",
    translation_key: "refused",
  });
  await page.evaluate(() => {
    const { card, hass } = window as any;
    card.hass = {
      ...hass,
      loadBackendTranslation: () => Promise.reject(new Error("Connection lost")),
    };
    (window as any).reconnect();
  });

  await expect.poll(() => dashboard.asked()).toHaveLength(2);
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();
  await expect(page.getByRole("checkbox", { name: "milk" })).not.toBeChecked();
});

test("an item taken back is not brought back after someone else checked it off", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(list);
  await dashboard.fail("todo.update_item", lost);
  await page.evaluate(() => ((window as any).hass.connection.connected = false));
  await page.getByRole("checkbox", { name: "apples" }).tap();
  await expect(waiting(page)).toBeVisible();
  await page.evaluate(() => void (window as any).notification.action.action());
  await expect(page.getByRole("checkbox", { name: "apples" })).not.toBeChecked();

  // It was never sent, so it was not this card that checked it off.
  await dashboard.set("view", view([{ summary: "milk", section: "dairy" }]));
  await page.evaluate(() => (window as any).reconnect());

  await expect(page.getByRole("checkbox", { name: "apples" })).toHaveCount(0);
  expect(await dashboard.asked()).toEqual([APPLES]);
});
