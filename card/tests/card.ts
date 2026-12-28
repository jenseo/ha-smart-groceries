import { fileURLToPath } from "node:url";
import { test as base, type Page } from "@playwright/test";

const file = (path: string) => fileURLToPath(new URL(path, import.meta.url));

export interface Item {
  summary: string;
  section: string | null;
  completed?: boolean;
  /** The same for items of the same product. Their own text unless given. */
  product?: string;
  /** What the item's spelling is linked to. */
  same_as?: string | null;
  /** Only told if there is one. */
  note?: string;
}

const shop = {
  id: "shop",
  name: "Corner Shop",
  sections: [
    { id: "produce", name: "Fruit and vegetables" },
    { id: "bakery", name: "Bakery" },
    { id: "dairy", name: "Dairy" },
    { id: "other" },
    { id: "not_in_store" },
  ],
};
const market = {
  id: "market",
  name: "Market",
  sections: [{ id: "other" }, { id: "not_in_store" }],
};

/** What the integration tells the card, in the form that its own tests check. */
export const view = (items: Item[] | null, changes: object = {}) => ({
  stores: [shop, market],
  store: "shop",
  can_suggest: false,
  has_corrections: true,
  ai_chosen: false,
  checked_off: items?.filter((item) => item.completed).length ?? 0,
  items:
    items?.map((item) => ({
      uid: `uid-${item.summary}`,
      completed: false,
      product: item.summary,
      same_as: null,
      ...item,
    })) ?? null,
  ...changes,
});

export const withoutStores = { stores: [], store: null };

/** The page in the browser, with a pretend Home Assistant and the built card. */
export class Dashboard {
  constructor(readonly page: Page) {}

  /** Also to load the page again, which keeps what the browser has stored. */
  async open() {
    // At an address of its own, since a page without one cannot store anything.
    await this.page.route("http://home-assistant.test/", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: `<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">`,
      }),
    );
    await this.page.goto("http://home-assistant.test/");
    await this.page.addScriptTag({ path: file("pretend-home-assistant.js") });
    await this.page.addScriptTag({
      path: file(
        "../../custom_components/smart_groceries/www/smart-groceries-card.js",
      ),
      type: "module",
    });
    await this.page.waitForFunction(() => customElements.get("smart-groceries-card"));
  }

  async show(shown: object, hass: object = {}) {
    await this.send(shown);
    await this.page.evaluate((changes) => (window as any).showCard(changes), hass);
  }

  send(shown: object) {
    return this.page.evaluate((sent) => (window as any).send(sent), shown);
  }

  get(name: string) {
    return this.page.evaluate((key) => (window as any)[key], name);
  }

  set(name: string, value: unknown) {
    return this.page.evaluate(([key, to]) => ((window as any)[key as string] = to), [
      name,
      value,
    ] as const);
  }

  fail(name: string, error: object = { message: "It did not work" }) {
    return this.page.evaluate(([key, thrown]) => (window as any).failing.set(key, thrown), [
      name,
      error,
    ] as const);
  }

  /** Let what the card asks for wait for an answer, until it is released. */
  hold(name: string) {
    return this.page.evaluate((key) => (window as any).held.set(key, []), name);
  }

  release(name: string) {
    return this.page.evaluate((key) => (window as any).release(key), name);
  }

  recover(name: string) {
    return this.page.evaluate((key) => (window as any).failing.delete(key), name);
  }

  /** What the card asked for, apart from following the list. */
  async asked() {
    const asked: [string, object][] = await this.get("asked");
    return asked.filter(([name]) => name !== "smart_groceries/list/subscribe");
  }

  /** Which lists the card follows, and whether it asked for the checked-off items. */
  async subscriptions() {
    const asked: [string, object][] = await this.get("asked");
    return asked.filter(([name]) => name === "smart_groceries/list/subscribe");
  }

  /** The items that are shown under each heading that is shown. */
  sections() {
    return this.page.locator("smart-groceries-card section").evaluateAll((sections) =>
      sections.map((section) => [
        (section.querySelector("h2 .name") ?? section.querySelector("h2"))?.textContent?.trim(),
        [...section.querySelectorAll("li")]
          .filter((row) => getComputedStyle(row).display !== "none")
          .map((row) => row.querySelector("span")?.textContent),
      ]),
    );
  }

  /** The checked-off items under each heading that is shown in their group. */
  checkedOffSections() {
    return this.page
      .locator("smart-groceries-card details .checked-off-section")
      .evaluateAll((groups) =>
        groups.map((group) => [
          group.querySelector("h3")?.textContent?.trim(),
          [...group.querySelectorAll("li span")].map((span) => span.textContent),
        ]),
      );
  }
}

export const test = base.extend<{ dashboard: Dashboard }>({
  dashboard: [
    async ({ page }, use) => {
      const dashboard = new Dashboard(page);
      await dashboard.open();
      await use(dashboard);
    },
    { auto: true },
  ],
});
export { expect } from "@playwright/test";
