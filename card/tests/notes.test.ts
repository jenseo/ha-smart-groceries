import type { Page } from "@playwright/test";
import { expect, test, view } from "./card";

const milk = { summary: "Milk", section: "dairy", note: "lactose-free" };

test("an item's note is shown under its name", async ({ dashboard, page }) => {
  await dashboard.show(view([milk, { summary: "Yoghurt", section: "dairy" }]));

  const name = (await page.getByText("Milk", { exact: true }).boundingBox())!;
  const note = (await page.getByText("lactose-free", { exact: true }).boundingBox())!;
  expect(note.y).toBeGreaterThanOrEqual(name.y + name.height);
  expect(note.x).toBe(name.x);
});

test("an item without a note looks the same beside one with a note", async ({
  dashboard,
  page,
}) => {
  const row = page.getByRole("listitem").filter({ hasText: "Yoghurt" });
  await dashboard.show(view([{ summary: "Yoghurt", section: "dairy" }]));
  const alone = (await row.boundingBox())!;

  await dashboard.send(view([milk, { summary: "Yoghurt", section: "dairy" }]));
  await expect(page.getByText("lactose-free")).toBeVisible();

  expect((await row.boundingBox())!.height).toBe(alone.height);
});

test("a long note is cut off after two lines", async ({ dashboard, page }) => {
  const long = "the one in the blue carton ".repeat(20).trim();
  await dashboard.show(
    view([
      { ...milk, note: "one\ntwo" },
      { summary: "Yoghurt", section: "dairy", note: long },
    ]),
  );

  const twoLines = (await page.getByText("one two").boundingBox())!;
  const note = (await page.getByText(long).boundingBox())!;
  expect(note.height).toBe(twoLines.height);
});

test("a long address in a note does not make the card wider", async ({ dashboard, page }) => {
  const note = `https://shop.example/${"milk".repeat(100)}`;
  await dashboard.show(view([{ ...milk, note }]));

  await expect(page.getByText(note)).toBeVisible();
  const card = (await page.locator("smart-groceries-card").boundingBox())!;
  const menu = (await page.getByRole("button", { name: "Menu for Milk" }).boundingBox())!;
  expect(menu.x + menu.width).toBeLessThanOrEqual(card.x + card.width);
});

test("a note is plain text", async ({ dashboard, page }) => {
  await dashboard.show(view([{ ...milk, note: "**big** <b>one</b> https://shop.example" }]));

  await expect(page.getByText("**big** <b>one</b> https://shop.example")).toBeVisible();
  await expect(page.getByRole("link")).toHaveCount(0);
});

test("checked-off items show their notes, which are not crossed out", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view([{ ...milk, completed: true }]));
  await page.getByText("Checked off (1)").tap();

  // A line through an element also goes through what is in it.
  const crossedOut = (text: string) =>
    page.getByText(text, { exact: true }).evaluate((element) => {
      for (let at: Element | null = element; at; at = at.parentElement) {
        if (getComputedStyle(at).textDecorationLine === "line-through") return true;
      }
      return false;
    });
  expect(await crossedOut("Milk")).toBe(true);
  expect(await crossedOut("lactose-free")).toBe(false);
});

test("items that differ only by their note have names of their own", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(
    view([
      { ...milk, uid: "uid-1" } as typeof milk,
      { summary: "Milk", section: "dairy" },
    ]),
  );

  for (const name of ["Milk (lactose-free)", "Milk"]) {
    await expect(page.getByRole("checkbox", { name, exact: true })).toHaveCount(1);
    await expect(
      page.getByRole("button", { name: `Menu for ${name}`, exact: true }),
    ).toHaveCount(1);
  }
});

/** What Home Assistant tells about a list. 15 is all but due dates and descriptions. */
const list = (supported_features: number) => ({
  states: { "todo.groceries": { state: "1", attributes: { supported_features } } },
});
const withNotes = list(15 + 64);

const openNote = async (page: Page, entry = "Edit note") => {
  await page.getByRole("button", { name: "Menu for Milk" }).tap();
  await page.getByRole("menuitem", { name: entry }).tap();
};

test("the menu has Edit note on lists that support it", async ({ dashboard, page }) => {
  await dashboard.show(view([milk]), withNotes);

  await page.getByRole("button", { name: "Menu for Milk" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText([
    /^\s*Move to/,
    "Rename",
    "Edit note",
    "Delete",
  ]);
});

test("the menu has Add note instead for an item without one", async ({ dashboard, page }) => {
  await dashboard.show(view([{ ...milk, note: undefined }]), withNotes);

  await page.getByRole("button", { name: "Menu for Milk" }).tap();

  await expect(page.getByRole("menuitem")).toHaveText([
    /^\s*Move to/,
    "Rename",
    "Add note",
    "Delete",
  ]);
});

for (const [what, features] of [
  ["whose items cannot be given a note", 15],
  ["whose items cannot be changed", 64 + 2],
] as const) {
  test(`the menu has nothing about notes on lists ${what}`, async ({ dashboard, page }) => {
    await dashboard.show(view([milk]), list(features));

    await page.getByRole("button", { name: "Menu for Milk" }).tap();

    await expect(page.getByRole("menuitem", { name: "Delete" })).toBeVisible();
    await expect(page.getByRole("menuitem", { name: "note" })).toHaveCount(0);
  });
}

for (const [what, before, typed, description] of [
  ["changed", "lactose-free", " for Saturday\nin the blue carton ", "for Saturday\nin the blue carton"],
  ["added", undefined, "lactose-free", "lactose-free"],
  ["removed by saving it empty", "lactose-free", " ", null],
] as const) {
  test(`a note can be ${what}`, async ({ dashboard, page }) => {
    await dashboard.set("typed", typed);
    await dashboard.show(view([{ ...milk, note: before }]), withNotes);

    const entry = before ? "Edit note" : "Add note";
    await openNote(page, entry);

    await expect
      .poll(() => dashboard.asked())
      .toEqual([
        [
          "todo.update_item",
          { entity_id: "todo.groceries", item: "uid-Milk", description },
        ],
      ]);
    // With room for several lines, since a field for one line would join them.
    expect(await dashboard.get("dialog")).toMatchObject({
      title: entry,
      defaultValue: before ?? "",
      multiline: true,
    });
  });
}

for (const [what, typed] of [
  ["the user cancels", null],
  ["it is saved as it was", "lactose-free"],
] as const) {
  test(`a note is left alone when ${what}`, async ({ dashboard, page }) => {
    await dashboard.set("typed", typed);
    await dashboard.show(view([milk]), withNotes);

    await openNote(page);

    await expect.poll(() => dashboard.get("dialog")).toBeTruthy();
    expect(await dashboard.asked()).toEqual([]);
  });
}

test("web addresses in a note can be followed where it is edited", async ({ dashboard, page }) => {
  const note =
    "See https://shop.example/milk?size=2, or [this](https://shop.example/oat).\n" +
    "Not javascript:alert(1) or https://shop.example/milk?size=2 again.\n" +
    "https://shop.example/milk_(whole)";
  await dashboard.set("typed", null);
  await dashboard.show(view([{ ...milk, note }]), withNotes);

  await openNote(page);

  const links = page.getByRole("dialog").getByRole("link");
  await expect(links).toHaveText([
    "https://shop.example/milk?size=2",
    "https://shop.example/oat",
    "https://shop.example/milk_(whole)",
  ]);
  await expect(links.first()).toHaveAttribute("href", "https://shop.example/milk?size=2");
  await expect(links.first()).toHaveAttribute("target", "_blank");
});

for (const [note, addresses] of [
  ["[https://a.example](https://a.example)", ["https://a.example"]],
  ["[a](https://a.example/x),[b](https://b.example)", ["https://a.example/x", "https://b.example"]],
  ["(see https://a.example/x_(y)/z)", ["https://a.example/x_(y)/z"]],
  ["“https://a.example/x”", ["https://a.example/x"]],
  ["https://a.example/?q=[x]", ["https://a.example/?q=[x]"]],
  ["https://... https://a.example!", ["https://a.example"]],
] as const) {
  test(`the web addresses are found in ${note}`, async ({ dashboard, page }) => {
    await dashboard.set("typed", null);
    await dashboard.show(view([{ ...milk, note }]), withNotes);

    await openNote(page);

    await expect(page.getByRole("dialog").getByRole("link")).toHaveText([...addresses]);
  });
}
