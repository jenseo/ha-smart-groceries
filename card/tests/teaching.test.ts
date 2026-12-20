import { expect, test, view } from "./card";

const items = [
  { summary: "milk", section: "other" },
  { summary: "bread", section: "other" },
];
const newStore = { has_corrections: false };
const howToTeach =
  "Drag items to their section, or use Move to in their menu. Corner Shop remembers it.";
const withAiTask = {
  states: {
    "todo.groceries": { state: "2", attributes: { supported_features: 15 } },
    "ai_task.assistant": { state: "unknown", attributes: {} },
  },
};

test("a store that has not been taught anything explains how", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items, { ...newStore, ai_chosen: true }));

  await expect(page.locator("section[data-id=other]")).toContainText(howToTeach);

  await dashboard.send(
    view([{ summary: "milk", section: "dairy" }, items[1]], { ai_chosen: true }),
  );
  await expect(page.getByText(howToTeach)).toHaveCount(0);
});

test("it is explained in the user's language", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { ...newStore, ai_chosen: true }), { language: "sv" });

  await expect(
    page.getByText(
      "Dra varorna till sin avdelning, eller välj Flytta till i deras meny. Corner Shop kommer ihåg det.",
    ),
  ).toBeVisible();
});

test("the AI is pointed to when there is something to ask it", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items, { ...newStore, ai_chosen: true, can_suggest: true }));

  await expect(page.locator("section[data-id=other]")).toContainText(
    "Or press Suggest sections at the top.",
  );
});

test("an administrator is told that an AI can be chosen", async ({ dashboard, page }) => {
  await dashboard.show(view(items, newStore), withAiTask);

  await expect(page.locator("section[data-id=other]")).toContainText(
    "An AI can also suggest sections. Choose one under Configure in Smart Groceries.",
  );
  await expect(page.getByRole("link", { name: "Smart Groceries" })).toHaveAttribute(
    "href",
    "/config/integrations/integration/smart_groceries",
  );
});

test("an administrator without an AI is told where to read about it", async ({
  dashboard,
  page,
}) => {
  await dashboard.show(view(items, newStore));

  await expect(page.locator("section[data-id=other]")).toContainText(
    "An AI can also suggest sections. Read how.",
  );
  await expect(page.getByRole("link", { name: "Read how" })).toHaveAttribute(
    "href",
    "https://github.com/jenseo/ha-smart-groceries#suggesting-sections-with-ai-optional",
  );
});

test("others are not told about setting up an AI", async ({ dashboard, page }) => {
  await dashboard.show(view(items, newStore), {
    ...withAiTask,
    user: { is_admin: false },
  });

  await expect(page.getByText(howToTeach)).toBeVisible();
  await expect(page.getByText("An AI can also suggest sections")).toHaveCount(0);
});

test("an AI that is chosen is not offered again", async ({ dashboard, page }) => {
  await dashboard.show(view(items, { ...newStore, ai_chosen: true }), withAiTask);

  await expect(page.getByText(howToTeach)).toBeVisible();
  await expect(page.getByText("An AI can also suggest sections")).toHaveCount(0);
});
