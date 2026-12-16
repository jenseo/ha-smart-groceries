const en = {
  name: "Smart Groceries",
  description: "Shows a shopping list by section, in the order you walk through a store.",
  list: "List",
  checked_off: "Checked off",
  clear: "Clear",
  clear_question: "Clear checked-off items?",
  clear_explanation: "They are removed from the list.",
  cancel: "Cancel",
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
};

/** The card's texts in a language such as "sv" or "en-GB". English if not translated. */
export const textsIn = (language = "en") =>
  language.split("-")[0] === "sv" ? sv : en;
