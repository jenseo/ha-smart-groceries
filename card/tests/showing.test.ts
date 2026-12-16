import { expect, test, view } from "./card";

test("items are shown under their sections, and empty sections are hidden", async ({
  dashboard,
}) => {
  await dashboard.show(
    view([
      { summary: "Apples", section: "produce" },
      { summary: "bananas", section: "produce" },
      { summary: "milk 2 l", section: "dairy" },
      { summary: "candles", section: "other" },
    ]),
  );

  await expect
    .poll(() => dashboard.sections())
    .toEqual([
      ["Fruit and vegetables", ["Apples", "bananas"]],
      ["Dairy", ["milk 2 l"]],
      ["Other", ["candles"]],
    ]);
});
