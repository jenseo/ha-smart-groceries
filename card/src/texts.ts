const en = {
  name: "Smart Groceries",
  description: "Shows a shopping list by section, in the order you walk through a store.",
  list: "List",
  checked_off: "Checked off",
  clear: "Clear",
  clear_question: "Clear checked-off items?",
  clear_explanation: "They are removed from the list.",
  cancel: "Cancel",
  menu_for: (item: string) => `Menu for ${item}`,
  move_to: "Move to",
  moved: (item: string, section: string) => `${item} moved to ${section}`,
  undo: "Undo",
  drop_here: "Drop here",
  other: "Other",
  sort: "Sort",
  nothing_left: "Nothing left to buy.",
  not_available: "The list is not available right now.",
  no_stores: "Add a store to see the items by section.",
  add_store: "Add store",
  choose_list: "Choose a to-do list",
  no_connection: "There is no connection to Home Assistant.",
};

const sv: typeof en = {
  name: "Smart Groceries",
  description:
    "Visar en inköpslista efter avdelning, i den ordning du går genom butiken.",
  list: "Lista",
  checked_off: "Avbockat",
  clear: "Rensa",
  clear_question: "Rensa avbockade varor?",
  clear_explanation: "De tas bort från listan.",
  cancel: "Avbryt",
  menu_for: (item) => `Meny för ${item}`,
  move_to: "Flytta till",
  moved: (item, section) => `${item} flyttades till ${section}`,
  undo: "Ångra",
  drop_here: "Släpp här",
  other: "Övrigt",
  sort: "Sortera",
  nothing_left: "Inget kvar att handla.",
  not_available: "Listan är inte tillgänglig just nu.",
  no_stores: "Lägg till en butik för att se varorna efter avdelning.",
  add_store: "Lägg till butik",
  choose_list: "Välj en att göra-lista",
  no_connection: "Det finns ingen anslutning till Home Assistant.",
};

/** The card's texts in a language such as "sv" or "en-GB". English if not translated. */
export const textsIn = (language = "en") =>
  language.split("-")[0] === "sv" ? sv : en;
