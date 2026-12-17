import type { Locator, Page } from "@playwright/test";
import { expect, test, view, type Item } from "./card";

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

/** A finger, with the events that a browser sends for it. */
class Finger {
  private _x = 0;
  private _y = 0;
  private _target?: Locator;

  constructor(
    private readonly _page: Page,
    private readonly _pointerType: "touch" | "mouse" = "touch",
  ) {}

  private async _send(type: string, changes: object = {}) {
    const event = {
      pointerId: 7,
      pointerType: this._pointerType,
      isPrimary: true,
      button: 0,
      clientX: this._x,
      clientY: this._y,
      bubbles: true,
      cancelable: true,
      composed: true,
      ...changes,
    };
    await this._target!.dispatchEvent(type, event);
  }

  async press(target: Locator) {
    const box = (await target.boundingBox())!;
    this._target = target;
    // On the text, between the checkbox and the menu.
    this._x = box.x + box.width / 2;
    this._y = box.y + box.height / 2;
    await this._send("pointerdown");
  }

  async hold() {
    await this._page.clock.runFor(600);
  }

  async moveBy(y: number) {
    await this.moveToHeight(this._y + y);
  }

  async moveTo(target: Locator) {
    const box = (await target.boundingBox())!;
    this._x = box.x + box.width / 2;
    this._y = box.y + box.height / 2;
    await this._send("pointermove");
  }

  async moveToHeight(y: number) {
    this._y = y;
    await this._send("pointermove");
  }

  async release() {
    await this._send("pointerup");
  }

  /** The browser takes over, such as for scrolling. */
  async cancel() {
    await this._send("pointercancel");
  }
}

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
  await expect(page.getByRole("heading")).toHaveCount(4);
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
  await expect(row(page, "bananas")).toHaveCSS("box-shadow", "none");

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
  ]);
  await finger.moveTo(section(page, "Bakery"));
  await finger.release();

  await expect.poll(() => dashboard.asked()).toEqual([movedTo("bakery")]);
  await expect(headings).toHaveText(["Fruit and vegetables", "Bakery", "Dairy"]);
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

  await expect.poll(() => dashboard.get("messages")).toEqual(["apples moved to Dairy"]);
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
  await finger.moveTo(row(page, "bananas"));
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
    await expect(page.getByRole("heading")).toHaveCount(2);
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
    await expect(page.getByRole("heading")).toHaveCount(4);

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
  await expect(page.getByRole("heading")).toHaveCount(4);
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

  test("the card scrolls when dragging near the top or bottom of the screen", async ({
    dashboard,
    page,
  }) => {
    await dashboard.show(long);
    const { height } = page.viewportSize()!;
    const finger = new Finger(page);
    await finger.press(row(page, "fruit 13"));
    await finger.hold();

    await finger.moveToHeight(height / 2);
    await page.clock.runFor(500);
    expect(await scrolled(page)).toBe(0);

    await finger.moveToHeight(height - 10);
    await page.clock.runFor(1000);
    const down = await scrolled(page);
    expect(down).toBeGreaterThan(200);
    // The row stays under the finger.
    const { y } = (await row(page, "fruit 13").boundingBox())!;
    expect(Math.abs(y + 24 - (height - 10))).toBeLessThan(30);

    await finger.moveToHeight(10);
    await page.clock.runFor(300);
    expect(await scrolled(page)).toBeLessThan(down);
  });

  // Some browsers keep the page in place themselves, and others do not.
  for (const [help, anchor] of [
    ["with help from the browser", "auto"],
    ["without help", "none"],
  ]) {
    test(`the page stays where it is when empty sections are shown and hidden, ${help}`, async ({
      dashboard,
      page,
    }) => {
      await page.addStyleTag({ content: `html { overflow-anchor: ${anchor}; }` });
      await dashboard.show(long);
      await page.evaluate(() => window.scrollTo(0, 1700));
      const neighbour = row(page, "cheese 18");
      const before = (await neighbour.boundingBox())!.y;
      const finger = new Finger(page);

      await finger.press(row(page, "cheese 16"));
      await finger.hold();
      expect((await neighbour.boundingBox())!.y).toBeCloseTo(before, 0);
      await finger.release();

      await expect(page.getByRole("heading")).toHaveCount(2);
      await expect
        .poll(async () => Math.round((await neighbour.boundingBox())!.y - before))
        .toBe(0);
    });
  }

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
      await expect(page.getByRole("heading")).toHaveCount(4);
      const lifted = page.locator("li.lifted");
      const before = (await lifted.boundingBox())!.y;
      for (let y = 480; y >= 200; y -= 20) await touch("touchMove", y);

      await expect.poll(async () => (await lifted.boundingBox())!.y).toBeCloseTo(before - 300, 0);
      expect(await scrolled(page)).toBe(0);
      await touch("touchEnd");
      await expect(page.getByRole("heading")).toHaveCount(2);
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
  await expect(page.getByRole("heading")).toHaveCount(4);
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
  await expect(page.getByRole("heading")).toHaveCount(4);

  await page.keyboard.press("Escape");
  await page.clock.runFor(1000);
  await page.mouse.up();
  expect(await dashboard.asked()).toEqual([]);

  // The next click counts.
  await page.clock.runFor(1000);
  await page.mouse.click(box.x + 3, box.y + 3);
  await expect.poll(() => dashboard.asked()).toHaveLength(1);
});
