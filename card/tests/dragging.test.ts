import type { Page } from "@playwright/test";
import { expect, test, view, type Item } from "./card";
import { Finger } from "./finger";

const items: Item[] = [
  { summary: "apples", section: "produce" },
  { summary: "bananas", section: "produce" },
  { summary: "milk", section: "dairy" },
  { summary: "bread", section: "bakery", completed: true },
];
const movedTo = (section: string, item = "apples") => [
  "smart_groceries/list/move_item",
  { entity_id: "todo.groceries", store: "shop", item, section },
];

const row = (page: Page, item: string) =>
  page.getByRole("listitem").filter({ hasText: item });
const section = (page: Page, name: string) =>
  page.locator("section").filter({ has: page.getByRole("heading", { name }) });

test.beforeEach(async ({ page }) => {
  await page.clock.install();
});

test("an item that is pressed and held can be dropped in another section", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();
  await finger.moveTo(section(page, "Dairy"));
  await finger.release();

  await expect.poll(() => dashboard.asked()).toEqual([movedTo("dairy")]);
});

test("with a mouse, an item is dragged at once, without holding", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const mouse = new Finger(page, "mouse");

  await mouse.press(row(page, "apples"));
  await mouse.moveBy(12);
  await expect(page.getByRole("heading")).toHaveCount(5);
  await mouse.moveTo(section(page, "Dairy"));
  await mouse.release();

  await expect.poll(() => dashboard.asked()).toEqual([movedTo("dairy")]);
});

test("with a mouse, a press that hardly moves is not a drag", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const mouse = new Finger(page, "mouse");

  await mouse.press(row(page, "apples"));
  await mouse.moveBy(4);
  await mouse.release();

  await expect(page.getByRole("heading")).toHaveCount(2);
  expect(await dashboard.asked()).toEqual([]);
});

test("the row is lifted with a shadow and follows the finger", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  const apples = row(page, "apples");
  await finger.press(apples);
  await expect(apples).toHaveCSS("box-shadow", "none");

  await finger.hold();
  await expect(apples).not.toHaveCSS("box-shadow", "none");

  const before = (await apples.boundingBox())!.y;
  await finger.moveBy(60);
  expect((await apples.boundingBox())!.y).toBeCloseTo(before + 60, 0);

  await finger.release();
  await expect(apples).toHaveCSS("box-shadow", "none");
  await expect(apples).toHaveCSS("transform", "none");
});

test("empty sections are only shown while dragging", async ({ dashboard, page }) => {
  await dashboard.set("answers", { "smart_groceries/list/move_item": { before: {} } });
  await dashboard.show(view(items));
  const headings = page.getByRole("heading");
  await expect(headings).toHaveText(["Fruit and vegetables", "Dairy"]);
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();
  await expect(headings).toHaveText([
    "Fruit and vegetables",
    "Bakery",
    "Dairy",
    "Other",
    "Not in this store",
  ]);
  await finger.moveTo(section(page, "Other"));
  await finger.moveTo(section(page, "Bakery"));
  await finger.release();

  await expect.poll(() => dashboard.asked()).toEqual([movedTo("bakery")]);
  await expect(headings).toHaveText(["Fruit and vegetables", "Bakery", "Dairy"]);
});

test("while dragging, sections only show their heading, and the item that is dragged", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();

  await expect
    .poll(() => dashboard.sections())
    .toEqual([
      ["Fruit and vegetables", ["apples"]],
      ["Bakery", []],
      ["Dairy", []],
      ["Other", []],
      ["Not in this store", []],
    ]);
  await expect(page.getByText("Drop here")).toHaveCount(0);
  // The item floats, and leaves no gap in its own section.
  const height = async (name: string) => (await section(page, name).boundingBox())!.height;
  expect(await height("Fruit and vegetables")).toBeCloseTo(await height("Bakery"), 0);

  await finger.release();
  await expect
    .poll(() => dashboard.sections())
    .toEqual([
      ["Fruit and vegetables", ["apples", "bananas"]],
      ["Dairy", ["milk"]],
    ]);
});

test("the section the item would be dropped in is outlined and filled", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  await finger.press(row(page, "apples"));
  await finger.hold();
  const resting = await section(page, "Bakery").evaluate(
    (element) => getComputedStyle(element).backgroundColor,
  );

  await finger.moveTo(section(page, "Dairy"));

  await expect(section(page, "Dairy")).toHaveCSS("outline-style", "solid");
  await expect(section(page, "Bakery")).toHaveCSS("outline-style", "none");
  // Narrower than the section, so that the highlight shows beside it.
  const width = async (locator: import("@playwright/test").Locator) =>
    (await locator.boundingBox())!.width;
  expect(await width(row(page, "apples"))).toBeLessThan(
    (await width(section(page, "Dairy"))) - 16,
  );
  await expect(section(page, "Dairy")).not.toHaveCSS("background-color", resting);
  await expect(section(page, "Bakery")).toHaveCSS("background-color", resting);
});

test("a lifted item stays over its own section, also when the card cannot scroll", async ({
  dashboard,
  page,
}) => {
  // At the top of the page, where folding the list moves the headings up from under it.
  await dashboard.show(view(items));
  const finger = new Finger(page);
  const bananas = row(page, "bananas");
  const before = (await bananas.boundingBox())!;
  await finger.press(bananas);
  await finger.hold();

  await expect(page.getByRole("heading")).toHaveCount(5);
  const lifted = (await bananas.boundingBox())!;
  expect(lifted.y).toBeCloseTo(before.y, 0);
  const own = (await section(page, "Fruit and vegetables").boundingBox())!;
  const middle = lifted.y + lifted.height / 2;
  expect(middle).toBeGreaterThanOrEqual(own.y);
  expect(middle).toBeLessThan(own.y + own.height);

  // Moving a little, as a finger does, still leaves it there.
  await finger.moveBy(20);
  await expect(section(page, "Fruit and vegetables")).toHaveClass(/over/);
  await finger.release();
  expect(await dashboard.asked()).toEqual([]);
});

test("nothing moves when the section it would land in changes, and each is large", async ({
  dashboard,
  page,
}) => {
  // So that anything that moved would be in its new place at once, rather than glide.
  await page.emulateMedia({ reducedMotion: "reduce" });
  await dashboard.show(view(items));
  const finger = new Finger(page);
  await finger.press(row(page, "apples"));
  await finger.hold();
  const tops = () =>
    page.locator("section").evaluateAll((sections) =>
      sections.map((section) => Math.round(section.getBoundingClientRect().top)),
    );
  const before = await tops();

  await finger.moveTo(section(page, "Dairy"));
  await expect(section(page, "Dairy")).toHaveClass(/over/);

  // So that coming from above, it is at the top of the section, and from below at the
  // bottom, as where the finger is does not move.
  expect(await tops()).toEqual(before);
  expect((await section(page, "Dairy").boundingBox())!.height).toBeGreaterThanOrEqual(72);
});

test("the name of the section it would land in is shown above the item", async ({
  dashboard,
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addStyleTag({
    content: "smart-groceries-card { --primary-color: rgb(3, 169, 244); --text-primary-color: rgb(255, 255, 255); }",
  });
  await dashboard.show(view(items));
  const finger = new Finger(page);
  // From below, where the item is over the heading of the section it is moved to.
  await finger.press(row(page, "milk"));
  await finger.hold();

  await finger.moveTo(section(page, "Bakery"));
  await expect(section(page, "Bakery")).toHaveClass(/over/);

  const name = section(page, "Bakery").locator("h2 .name");
  const box = (await name.boundingBox())!;
  const shown = await page.locator("smart-groceries-card").evaluate(
    (card, [x, y]) => card.shadowRoot!.elementFromPoint(x, y)?.closest(".name")?.textContent,
    [box.x + box.width / 2, box.y + box.height / 2],
  );
  expect(shown).toBe("Bakery");
  // On the outline, above where the item lands, in the colour of the outline.
  const outline = (await section(page, "Bakery").boundingBox())!;
  expect(box.y).toBeLessThan(outline.y);
  await expect(name).toHaveCSS(
    "background-color",
    await section(page, "Bakery").evaluate((element) => getComputedStyle(element).outlineColor),
  );
});

test("a phone ticks each time the section it would land in changes", async ({
  dashboard,
  page,
}) => {
  // As Home Assistant listens for them, to pass them on to its apps or to vibrate.
  await page.evaluate(() => {
    (window as any).haptics = [];
    window.addEventListener("haptic", (event) =>
      (window as any).haptics.push((event as CustomEvent).detail),
    );
  });
  await dashboard.show(view(items));
  const finger = new Finger(page);
  await finger.press(row(page, "apples"));
  await finger.hold();
  // A firmer one when it is lifted.
  expect(await dashboard.get("haptics")).toEqual(["medium"]);

  await finger.moveTo(section(page, "Bakery"));
  await expect(section(page, "Bakery")).toHaveClass(/over/);
  await finger.moveBy(10);
  await finger.moveTo(page.getByText("Checked off (1)"));
  await expect(row(page, "apples").locator(".drag-label")).toHaveCount(1);

  expect(await dashboard.get("haptics")).toEqual(["medium", "selection", "selection"]);
});

test("unfolded checked-off items are hidden while an item is dragged", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await page.getByText("Checked off (1)").tap();
  await expect(page.getByText("bread")).toBeVisible();
  const following = await dashboard.subscriptions();
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();

  // Heading and all, so that only the sections are left to choose from.
  await expect(page.locator("details")).toBeHidden();
  await finger.moveTo(section(page, "Dairy"));
  await finger.release();

  await expect(page.locator("details")).toBeVisible();
  await expect(page.getByText("bread")).toBeVisible();
  // Still followed, so that they do not have to load again.
  expect(await dashboard.subscriptions()).toEqual(following);
});

test("only when it goes back, a label on the item says so", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  const apples = row(page, "apples");
  await finger.press(apples);
  await finger.hold();

  await finger.moveTo(section(page, "Dairy"));
  await expect(section(page, "Dairy")).toHaveClass(/over/);
  await expect(apples.locator(".drag-label")).toHaveCount(0);

  await finger.moveTo(page.getByText("Checked off (1)"));
  await expect(apples.getByText("Stays in Fruit and vegetables", { exact: true })).toBeVisible();
  // Above the item, where a finger on it does not cover it.
  const label = (await apples.getByText("Stays in Fruit and vegetables", { exact: true }).boundingBox())!;
  expect(label.y + label.height).toBeLessThanOrEqual((await apples.boundingBox())!.y + 1);
  await expect(apples.getByText("Stays in Fruit and vegetables", { exact: true })).toHaveCSS("opacity", "1");

  await finger.release();
  await expect(page.getByText("Stays in Fruit and vegetables", { exact: true })).toHaveCount(0);
});

test("the label is in the language of the person using it", async ({ dashboard, page }) => {
  await dashboard.show(view(items), { language: "sv" });
  const finger = new Finger(page);
  await finger.press(row(page, "apples"));
  await finger.hold();

  await finger.moveTo(page.getByText("Avbockat (1)"));

  await expect(page.getByText("Stannar i Fruit and vegetables", { exact: true })).toBeVisible();
});

test("letting go where there is no section puts the item back, and it fades to show that", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  const apples = row(page, "apples");
  await finger.press(apples);
  await finger.hold();
  await expect(apples).toHaveCSS("opacity", "1");

  const text = apples.getByText("apples");
  await finger.moveTo(page.getByText("Checked off (1)"));
  await expect(text).not.toHaveCSS("opacity", "1");
  // What is under it does not show through.
  await expect(apples).toHaveCSS("opacity", "1");
  await finger.moveTo(section(page, "Dairy"));
  await expect(text).toHaveCSS("opacity", "1");
  await finger.moveTo(page.getByText("Checked off (1)"));
  await finger.release();

  await expect(page.getByRole("heading")).toHaveCount(2);
  expect(await dashboard.asked()).toEqual([]);
});

test.describe("beside a narrow card", () => {
  test.beforeEach(async ({ page }) => {
    await page.addStyleTag({
      content: "smart-groceries-card { display: block; width: 250px; }",
    });
  });

  test("a mouse that leaves the card puts the item back", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const mouse = new Finger(page, "mouse");

    await mouse.press(row(page, "apples"));
    await mouse.moveTo(section(page, "Dairy"));
    await mouse.moveToSide(320);
    await mouse.release();

    await expect(page.getByRole("heading")).toHaveCount(2);
    expect(await dashboard.asked()).toEqual([]);
  });

  test("a finger that slips off the side still drops the item", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);

    await finger.press(row(page, "apples"));
    await finger.hold();
    await finger.moveTo(section(page, "Dairy"));
    await finger.moveToSide(320);
    await finger.release();

    await expect.poll(() => dashboard.asked()).toEqual([movedTo("dairy")]);
  });
});

test("an item is shown where it was dropped at once, and goes back if it fails", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  await dashboard.fail("smart_groceries/list/move_item");
  const finger = new Finger(page);

  await finger.press(row(page, "milk"));
  await finger.hold();
  await finger.moveTo(section(page, "Bakery"));
  await finger.moveTo(section(page, "Other"));
  await finger.release();

  await expect.poll(() => dashboard.get("messages")).toEqual(["It did not work"]);
  await expect
    .poll(() => dashboard.sections())
    .toEqual([
      ["Fruit and vegetables", ["apples", "bananas"]],
      ["Dairy", ["milk"]],
    ]);
});

test("dropping an item can be undone like a move in the menu", async ({
  dashboard,
  page,
}) => {
  await dashboard.set("answers", {
    "smart_groceries/list/move_item": { before: { apples: "produce" } },
  });
  await dashboard.show(view(items));
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();
  await finger.moveTo(section(page, "Dairy"));
  await finger.release();

  await expect.poll(() => dashboard.get("messages")).toEqual([
    "apples goes under Dairy at Corner Shop from now on",
  ]);
  await page.evaluate(() => (window as any).notification.action.action());
  await expect
    .poll(async () => (await dashboard.asked())[1])
    .toEqual([
      "smart_groceries/list/undo_move",
      { entity_id: "todo.groceries", store: "shop", before: { apples: "produce" } },
    ]);
});

test("dropping an item in its own section changes nothing", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);

  await finger.press(row(page, "apples"));
  await finger.hold();
  await finger.moveTo(section(page, "Dairy"));
  await finger.moveTo(section(page, "Fruit and vegetables"));
  await finger.release();

  await expect(page.getByRole("heading")).toHaveCount(2);
  expect(await dashboard.asked()).toEqual([]);
  expect(await dashboard.sections()).toEqual([
    ["Fruit and vegetables", ["apples", "bananas"]],
    ["Dairy", ["milk"]],
  ]);
});

test.describe("nothing is lifted", () => {
  test.afterEach(async ({ dashboard, page }) => {
    await page.clock.runFor(2000);
    // The list did not fold to all sections. Those of the checked-off group are below.
    await expect(page.getByRole("heading", { level: 2 })).toHaveCount(2);
    expect(await dashboard.asked()).toEqual([]);
  });

  test("by a short press", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);
    await finger.press(row(page, "apples"));
    await page.clock.runFor(300);
    await finger.release();
  });

  test("if the finger moves before it has been held", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);
    await finger.press(row(page, "apples"));
    await finger.moveBy(12);
  });

  test("if the browser starts to scroll", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);
    await finger.press(row(page, "apples"));
    await finger.cancel();
  });

  test("if the page is still scrolling", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);
    await finger.press(row(page, "apples"));
    await page.evaluate(() => document.dispatchEvent(new Event("scroll")));
  });

  test("by holding the menu button", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    const finger = new Finger(page);
    await finger.press(page.getByRole("button", { name: "Menu for apples" }));
  });

  test("by holding an item that is checked off", async ({ dashboard, page }) => {
    await dashboard.show(view(items));
    await page.getByText("Checked off (1)").tap();
    const finger = new Finger(page);
    await finger.press(row(page, "bread"));
  });
});

test("a drag that is interrupted changes nothing", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  for (const interrupt of [
    () => finger.cancel(),
    () => page.keyboard.press("Escape"),
  ]) {
    await finger.press(row(page, "apples"));
    await finger.hold();
    await finger.moveTo(section(page, "Dairy"));
    await expect(page.getByRole("heading")).toHaveCount(5);

    await interrupt();

    await expect(page.getByRole("heading")).toHaveCount(2);
  }
  expect(await dashboard.asked()).toEqual([]);
});

test("changes made elsewhere wait until the item is dropped", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const finger = new Finger(page);
  await finger.press(row(page, "apples"));
  await finger.hold();

  await dashboard.send(view([items[2]]));
  await finger.moveBy(10);
  await expect(row(page, "apples")).toBeVisible();
  await finger.release();

  await expect.poll(() => dashboard.sections()).toEqual([["Dairy", ["milk"]]]);
});

test("holding the checkbox does not check the item off", async ({ dashboard, page }) => {
  await dashboard.show(view(items));
  const box = (await row(page, "apples").boundingBox())!;

  // A real mouse, since the browser then also sends a click.
  await page.mouse.move(box.x + 3, box.y + 3);
  await page.mouse.down();
  await page.clock.runFor(600);
  await expect(page.getByRole("heading")).toHaveCount(5);
  await page.mouse.up();

  await expect(page.getByRole("heading")).toHaveCount(2);
  expect(await dashboard.asked()).toEqual([]);
});

test.describe("in a long list", () => {
  const long = view([
    ...Array.from({ length: 30 }, (_, index) => ({
      summary: `fruit ${index + 10}`,
      section: "produce",
    })),
    ...Array.from({ length: 30 }, (_, index) => ({
      summary: `cheese ${index + 10}`,
      section: "dairy",
    })),
  ]);
  const scrolled = (page: Page) => page.evaluate(() => window.scrollY);

  test("the item stays under the finger when the list folds, and where it was if it goes back", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(long);
    // Until the page has stopped scrolling, a press would count as scrolling. Rows that
    // come into view get their real height, which can scroll it a little more.
    await page.evaluate(
      () =>
        new Promise<void>((settled) => {
          let quietFrames = 0;
          const stillScrolling = () => (quietFrames = 0);
          window.addEventListener("scroll", stillScrolling);
          const frame = () => {
            if (++quietFrames < 3) return requestAnimationFrame(frame);
            window.removeEventListener("scroll", stillScrolling);
            settled();
          };
          window.scrollTo(0, 1700);
          requestAnimationFrame(frame);
        }),
    );
    const cheese = row(page, "cheese 16");
    const before = (await cheese.boundingBox())!.y;
    const finger = new Finger(page);

    await finger.press(cheese);
    await finger.hold();
    await expect(page.getByRole("heading")).toHaveCount(5);
    expect((await cheese.boundingBox())!.y).toBeCloseTo(before, 0);
    await finger.release();

    await expect(page.getByRole("heading")).toHaveCount(2);
    await expect
      .poll(async () => Math.round((await cheese.boundingBox())!.y - before))
      .toBe(0);
  });

  test.describe("with many sections", () => {
    const sections = Array.from({ length: 40 }, (_, index) => ({
      id: `aisle-${index}`,
      name: `Aisle ${index}`,
    }));
    const store = { id: "big", name: "Big Store", sections: [...sections, { id: "other" }] };
    // Most items are in the last aisle, so that the list can still scroll when it unfolds.
    const many = view(
      [
        ...Array.from({ length: 5 }, (_, index) => ({
          summary: `item ${index + 10}`,
          section: "aisle-0",
        })),
        ...Array.from({ length: 30 }, (_, index) => ({
          summary: `last ${index + 10}`,
          section: "aisle-39",
        })),
      ],
      { stores: [store], store: "big" },
    );

    test("the card scrolls when dragging near the top or bottom of the screen", async ({
      dashboard,
      page,
    }) => {
      await dashboard.show(many);
      const { height } = page.viewportSize()!;
      const finger = new Finger(page);
      await finger.press(row(page, "item 13"));
      await finger.hold();

      await finger.moveToHeight(height / 2);
      await page.clock.runFor(500);
      expect(await scrolled(page)).toBe(0);

      await finger.moveToHeight(height - 10);
      await page.clock.runFor(1000);
      const down = await scrolled(page);
      expect(down).toBeGreaterThan(200);
      // The row stays under the finger.
      const { y } = (await row(page, "item 13").boundingBox())!;
      expect(Math.abs(y + 24 - (height - 10))).toBeLessThan(30);

      await finger.moveToHeight(10);
      await page.clock.runFor(300);
      expect(await scrolled(page)).toBeLessThan(down);
    });

    test("the card stops scrolling at the end of the list", async ({ dashboard, page }) => {
      await dashboard.show(many);
      const { height } = page.viewportSize()!;
      const finger = new Finger(page);
      await finger.press(row(page, "item 13"));
      await finger.hold();

      // The lifted row is shown further down as it scrolls, which makes room for more.
      await finger.moveToHeight(height - 10);
      await page.clock.runFor(20_000);

      const card = (await page.locator("smart-groceries-card").boundingBox())!;
      expect(card.y + card.height).toBeGreaterThanOrEqual(height - 1);
    });

    test("in a pop-up that only overflows once the sections unfold, the pop-up scrolls", async ({
      dashboard,
      page,
    }) => {
      const few = view(
        Array.from({ length: 3 }, (_, index) => ({
          summary: `item ${index + 10}`,
          section: "aisle-0",
        })),
        { stores: [store], store: "big" },
      );
      await dashboard.show(few);
      // Like Bubble Card's pop-ups, in front of a dashboard that is longer than the screen.
      await page.evaluate(() => {
        const popUp = document.createElement("div");
        popUp.style.cssText = "position: fixed; inset: 50px 0 0; overflow-y: auto";
        popUp.append(document.querySelector("smart-groceries-card")!);
        const dashboard = document.createElement("div");
        dashboard.style.height = "5000px";
        document.body.replaceChildren(dashboard, popUp);
      });
      const { height } = page.viewportSize()!;
      const finger = new Finger(page);
      await finger.press(row(page, "item 10"));
      await finger.hold();

      await finger.moveToHeight(height - 10);
      await page.clock.runFor(1000);

      expect(await scrolled(page)).toBe(0);
      expect(
        await page.evaluate(() => document.querySelector("body > div:last-child")!.scrollTop),
      ).toBeGreaterThan(200);
    });

    test("the card also scrolls slowly, just inside the edge", async ({ dashboard, page }) => {
      await dashboard.show(many);
      const { height } = page.viewportSize()!;
      const finger = new Finger(page);
      await finger.press(row(page, "item 13"));
      await finger.hold();

      // Less than a pixel each frame, which Safari drops when it is added to scrollTop.
      await finger.moveToHeight(height - 95);
      await page.clock.runFor(2000);

      expect(await scrolled(page)).toBeGreaterThan(50);
    });

    test("the section it is dropped in stays where it is when the list unfolds", async ({
      dashboard,
      page,
    }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await dashboard.set("answers", { "smart_groceries/list/move_item": { before: {} } });
      await dashboard.show(many);
      // Scrolled down, so that the page can scroll as far as needed both when the list
      // folds and when it unfolds. At the very top, the space it cannot scroll is made
      // up above the sections while dragging, and is gone when it unfolds.
      await page.evaluate(() => window.scrollTo(0, 250));
      const finger = new Finger(page);
      await finger.press(row(page, "item 13"));
      await finger.hold();
      const target = page.locator("section[data-id=aisle-2]");
      await finger.moveTo(target);
      await expect(target).toHaveClass(/over/);
      const before = (await target.boundingBox())!.y;

      await finger.release();

      await expect
        .poll(() => dashboard.asked())
        .toEqual([
          [
            "smart_groceries/list/move_item",
            { entity_id: "todo.groceries", store: "big", item: "item 13", section: "aisle-2" },
          ],
        ]);
      await expect
        .poll(async () => Math.round((await target.boundingBox())!.y - before))
        .toBe(0);
    });
  });

  test.describe("with real touches", () => {
    // Only Chromium lets tests send them in a way that also scrolls the page.
    test.skip(({ browserName }) => browserName !== "chromium");

    const touches = async (page: Page) => {
      const session = await page.context().newCDPSession(page);
      return (type: string, y?: number) =>
        session.send("Input.dispatchTouchEvent", {
          type: type as "touchStart",
          touchPoints: y === undefined ? [] : [{ x: 150, y }],
        });
    };

    test("a swipe scrolls and lifts nothing", async ({ dashboard, page }) => {
      await dashboard.show(long);
      const touch = await touches(page);

      await touch("touchStart", 500);
      for (let y = 480; y >= 200; y -= 20) await touch("touchMove", y);
      await page.clock.runFor(1000);

      await expect.poll(() => scrolled(page)).toBeGreaterThan(100);
      await expect(page.getByRole("heading")).toHaveCount(2);
      await touch("touchEnd");
      expect(await dashboard.asked()).toEqual([]);
    });

    test("a drag moves the row and not the page", async ({ dashboard, page }) => {
      await dashboard.show(long);
      const touch = await touches(page);

      await touch("touchStart", 500);
      await page.clock.runFor(600);
      await expect(page.getByRole("heading")).toHaveCount(5);
      const lifted = page.locator("li.lifted");
      const before = (await lifted.boundingBox())!.y;
      for (let y = 480; y >= 200; y -= 20) await touch("touchMove", y);

      await expect.poll(async () => (await lifted.boundingBox())!.y).toBeCloseTo(before - 300, 0);
      expect(await scrolled(page)).toBe(0);
      await touch("touchEnd");
      await expect(page.getByRole("heading")).toHaveCount(2);
    });

    test("a pop-up that closes by sliding down does not slide with the item", async ({
      dashboard,
      page,
    }) => {
      await dashboard.show(long);
      // Like Bubble Card's pop-ups, which follow a finger moving down from anywhere.
      await page.evaluate(() => {
        (window as any).slid = 0;
        document.addEventListener("touchmove", () => (window as any).slid++);
      });
      const touch = await touches(page);

      await touch("touchStart", 300);
      await page.clock.runFor(600);
      await expect(page.locator("li.lifted")).toBeVisible();
      for (let y = 320; y <= 600; y += 20) await touch("touchMove", y);

      expect(await page.evaluate(() => (window as any).slid)).toBe(0);
      await touch("touchEnd");
    });
  });
});

test("holding and letting go without moving changes nothing", async ({
  dashboard,
  page,
}) => {
  // The page is too short to scroll, so the empty sections push the row away.
  await dashboard.show(view([items[2]]));
  const finger = new Finger(page);

  await finger.press(row(page, "milk"));
  await finger.hold();
  await expect(page.getByRole("heading")).toHaveCount(5);
  await finger.moveBy(-12);
  await finger.release();

  await expect(page.getByRole("heading")).toHaveCount(1);
  expect(await dashboard.asked()).toEqual([]);
});

test("letting go of the mouse long after Escape does not check the item off", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items));
  const box = (await row(page, "apples").boundingBox())!;
  await page.mouse.move(box.x + 3, box.y + 3);
  await page.mouse.down();
  await page.clock.runFor(600);
  await expect(page.getByRole("heading")).toHaveCount(5);

  await page.keyboard.press("Escape");
  await page.clock.runFor(1000);
  await page.mouse.up();
  expect(await dashboard.asked()).toEqual([]);

  // The next click counts.
  await page.clock.runFor(1000);
  // Nobody clicks in the same frame as letting go, before the browser has shown the row.
  await page.waitForTimeout(50);
  await page.mouse.click(box.x + 3, box.y + 3);
  await expect.poll(() => dashboard.asked()).toHaveLength(1);
});
