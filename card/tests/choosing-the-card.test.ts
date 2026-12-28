import { expect, test, view } from "./card";

test("the card is in the card picker, in the user's language", async ({ page }) => {
  const entry = () =>
    page.evaluate(() => {
      const [{ type, name, description, preview }] = (window as any).customCards;
      return { type, name, description, preview };
    });
  expect(await entry()).toEqual({
    type: "smart-groceries-card",
    name: "Smart Groceries",
    description:
      "Shows a shopping list by section, in the order you walk through a store.",
    preview: true,
  });

  // Home Assistant sets this after the card has been loaded.
  await page.evaluate(() => (document.documentElement.lang = "sv"));

  expect((await entry()).description).toContain("inköpslista");
});

test("the card's settings can link to its documentation", async ({ page }) => {
  expect(await page.evaluate(() => (window as any).customCards[0].documentationURL)).toBe(
    "https://github.com/jenseo/ha-smart-groceries",
  );
});

test("a new card starts with a to-do list", async ({ page }) => {
  const stub = (...entities: string[][]) =>
    page.evaluate(
      (lists) =>
        (customElements.get("smart-groceries-card") as any).getStubConfig({}, ...lists),
      entities,
    );

  expect(await stub(["light.hall", "todo.a"], ["todo.b"])).toMatchObject({
    entity: "todo.a",
  });
  expect(await stub(["light.hall"], ["todo.b"])).toMatchObject({ entity: "todo.b" });
});

test("only the list is chosen in the settings", async ({ page }) => {
  const { schema, label } = await page.evaluate(() => {
    const form = (customElements.get("smart-groceries-card") as any).getConfigForm();
    return { schema: form.schema, label: form.computeLabel(form.schema[0]) };
  });

  expect(schema).toEqual([
    { name: "entity", required: true, selector: { entity: { domain: "todo" } } },
  ]);
  expect(label).toBe("List");
});

test("a card without a to-do list explains what is missing", async ({ page }) => {
  const mistake = (entity?: string) =>
    page.evaluate((chosen) => {
      try {
        (document.createElement("smart-groceries-card") as any).setConfig({
          entity: chosen,
        });
      } catch (error) {
        return (error as Error).message;
      }
    }, entity);

  expect(await mistake()).toBe("Choose a to-do list");
  expect(await mistake("light.hall")).toBe("Choose a to-do list");
  expect(await mistake("todo.groceries")).toBeUndefined();

  await page.evaluate(() => (document.documentElement.lang = "sv"));
  expect(await mistake()).toBe("Välj en att göra-lista");
});

test("Home Assistant's components are loaded if no other card has done it", async ({
  dashboard,
}) => {
  await dashboard.show(view([]));

  await expect.poll(() => dashboard.get("loaded")).toBe("todo-list");
});

test("the card is in Swedish for those who use Swedish", async ({ dashboard, page }) => {
  await dashboard.show(
    view([{ summary: "mjölk", section: "dairy", completed: true }], {
      can_suggest: true,
    }),
    { language: "sv" },
  );

  await expect(page.getByText("Inget kvar att handla.")).toBeVisible();
  await expect(page.getByText("Avbockat (1)")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sortera med AI" })).toBeVisible();
});

for (const { language, name, item, texts } of [
  {
    language: "de",
    name: "German",
    item: "Milch",
    texts: ["Alles eingekauft.", "Abgehakt (1)", "Mit KI sortieren"],
  },
  {
    language: "nl",
    name: "Dutch",
    item: "melk",
    texts: ["Niets meer te kopen.", "Afgevinkt (1)", "Sorteren met AI"],
  },
  {
    language: "fr",
    name: "French",
    item: "lait",
    texts: ["Plus rien à acheter.", "Cochés (1)", "Trier avec l’IA"],
  },
  {
    language: "it",
    name: "Italian",
    item: "latte",
    texts: ["Non c’è più niente da comprare.", "Spuntati (1)", "Ordina con l’IA"],
  },
  {
    language: "es",
    name: "Spanish",
    item: "leche",
    texts: ["No queda nada por comprar.", "Marcados (1)", "Ordenar con IA"],
  },
  {
    language: "pl",
    name: "Polish",
    item: "mleko",
    texts: ["Nie ma już nic do kupienia.", "Odhaczone (1)", "Sortuj z AI"],
  },
]) {
  test(`the card is in ${name} for those who use ${name}`, async ({
    dashboard,
    page,
  }) => {
    const [nothingLeft, checkedOff, sort] = texts;
    await dashboard.show(
      view([{ summary: item, section: "dairy", completed: true }], {
        can_suggest: true,
      }),
      { language },
    );

    await expect(page.getByText(nothingLeft)).toBeVisible();
    await expect(page.getByText(checkedOff)).toBeVisible();
    await expect(page.getByRole("button", { name: sort })).toBeVisible();
  });
}

test("only Other is translated, since the user named the sections", async ({
  dashboard,
}) => {
  await dashboard.show(
    view([
      { summary: "mjölk", section: "dairy" },
      { summary: "ljus", section: "other" },
    ]),
    { language: "sv" },
  );

  await expect
    .poll(() => dashboard.sections())
    .toEqual([
      ["Dairy", ["mjölk"]],
      ["Övrigt", ["ljus"]],
    ]);
});
