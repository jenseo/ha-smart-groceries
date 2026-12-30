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
