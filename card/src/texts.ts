import de from "./translations/de.json";
import en from "./translations/en.json";
import es from "./translations/es.json";
import fr from "./translations/fr.json";
import it from "./translations/it.json";
import nl from "./translations/nl.json";
import pl from "./translations/pl.json";
import sv from "./translations/sv.json";

export type Texts = typeof en;

/** The languages the card is in. The files are built into it. */
const LANGUAGES: Record<string, Texts> = { de, en, es, fr, it, nl, pl, sv };

/** The card's texts in a language such as "sv" or "en-GB". English if not translated. */
export const textsIn = (language = "en"): Texts =>
  LANGUAGES[language.split("-")[0]] ?? en;

/** A text with what is in braces filled in, such as "{item}" with the item. */
export const fill = (text: string, values: Record<string, string>) =>
  // All at once, so that braces in what someone wrote on the list are left alone.
  text.replace(/\{(\w+)\}/g, (braces, name) => values[name] ?? braces);
