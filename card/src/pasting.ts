import type { ReactiveControllerHost } from "lit";
import type { ItemRef, Meal } from "./list-view";

/** How many lines the integration takes at once, ADDED_AT_ONCE there. */
export const LINES_AT_ONCE = 50;

export interface PastedLine {
  /** Its own, also if another line has the same text. */
  id: number;
  text: string;
  /** Whether the user wants it. What is there already is not added anyway. */
  ticked: boolean;
  /** What is left to buy of the same product already. */
  similar: ItemRef[];
  /** Whether that includes the same amount, so that the line would not be added. */
  alreadyThere: boolean;
  /** The id of the first line that says the same, or its own. */
  sameAs: number;
}

/** What the integration answers about each line before it is added. */
interface Checked {
  result: "added" | "already_there" | "similar";
  similar: ItemRef[];
  /** The place of the first line that says the same, or its own. */
  same_as: number;
}

/** How many were done, from the first, and what went wrong with the next one if any. */
interface Added<Failure> {
  done: number;
  error: Failure | null;
  /** What takes them back, which is only passed on. None if it is not possible. */
  undo?: object[] | null;
}

/**
 * Bullets and checkboxes at the start of a line, in any number, as copied from notes and
 * messages. A dash or an asterisk only counts with a space or nothing after it. Some
 * checkboxes are followed by an invisible character that says if they are colourful.
 */
const MARKERS = /^(?:\s|[-–—*+](?=\s|$)|[•◦‣⁃▪▫●○·]|[☐☑☒✓✔✅□■⬜⬛][\uFE0E\uFE0F]?|\[[ xX]?\](?=\s|$))+/u;

const LINE_BREAK = /\r\n|[\n\r\u2028\u2029]/;

/**
 * The items in a pasted text with several lines, one per line. None if it has a single
 * line, which is pasted as usual. Lines that end with a colon are headings in a recipe.
 */
export function itemsInLines(text: string): string[] {
  const lines = text.split(LINE_BREAK).filter((line) => line.trim());
  if (lines.length < 2) return [];
  return lines
    .map((line) => line.replace(MARKERS, "").trim())
    .filter((line) => line && !line.endsWith(":"));
}

/** Lines pasted in the field for adding, or a meal's, which are shown before they are added. */
export class Pasting<Failure> {
  lines: PastedLine[] = [];

  /** Whether there were more lines than can be added at once. */
  tooMany = false;

  /** Whether the lines are those left after some could not be added. */
  failed = false;

  adding = false;

  /** The name of the meal the lines are, unless there are others among them. */
  meal?: string;

  private _checking = false;

  /** Counts checks, so that only an answer to the last one is used. */
  private _checks = 0;

  private _lastId = 0;

  constructor(
    private readonly _host: ReactiveControllerHost,
    private readonly _ask: <T>(what: "check_items" | "add_items", items: string[]) => Promise<T>,
    private readonly _explain: (error: Failure) => Promise<void>,
  ) {}

  /** Show the items in a pasted text, after those already shown. Returns if it had any. */
  paste(text: string): boolean {
    const items = itemsInLines(text);
    if (!items.length) return false;
    this._show(items);
    return true;
  }

  /** Show the items of a meal, after those already shown. */
  showMeal({ name, items }: Meal): void {
    const alone = !this.lines.length;
    this._show(items);
    if (alone) this.meal = name;
  }

  private _show(items: string[]): void {
    const all = [
      ...this.lines,
      ...items.map((item) => {
        const id = ++this._lastId;
        return { id, text: item, ticked: true, similar: [], alreadyThere: false, sameAs: id };
      }),
    ];
    this.lines = all.slice(0, LINES_AT_ONCE);
    this.tooMany = all.length > LINES_AT_ONCE;
    // The new ones have not been tried.
    this.failed = false;
    this.meal = undefined;
    this._check();
  }

  /** What to save as a meal: each once, also what is not added this time. */
  get itemsOfMeal(): string[] {
    return this.lines.filter((line) => !this.isRepeated(line)).map(({ text }) => text);
  }

  savedAs(name: string): void {
    if (!this.lines.length) return;
    this.meal = name;
    this._host.requestUpdate();
  }

  /** Tick a line, or untick it. It stays, so that it is easy to change back. */
  toggle(line: PastedLine): void {
    this.lines = this.lines.map((other) =>
      other.id === line.id ? { ...other, ticked: !other.ticked } : other,
    );
    this._host.requestUpdate();
  }

  cancel(): void {
    this.lines = [];
    this.meal = undefined;
    this.tooMany = this.failed = this._checking = false;
    this._checks++;
    this._host.requestUpdate();
  }

  /** Whether an earlier line says the same, so that only that one is added. */
  isRepeated(line: PastedLine): boolean {
    return this.lines.find(({ sameAs }) => sameAs === line.sameAs) !== line;
  }

  /** Whether it can be added, since it is not on the list or among the lines already. */
  isNew(line: PastedLine): boolean {
    return !line.alreadyThere && !this.isRepeated(line);
  }

  /** The ticked lines that are not on the list already, each once. */
  get toAdd(): PastedLine[] {
    return this.lines.filter((line) => line.ticked && this.isNew(line));
  }

  /** Not before it is known what is on the list, so that the user has seen it. */
  get canAdd(): boolean {
    return !this._checking && !this.adding && this.toAdd.length > 0;
  }

  /**
   * Add the lines. Those that could not be added stay, so that they can be tried again.
   * Returns what was done if all were added.
   */
  async add(): Promise<Added<Failure> | undefined> {
    if (!this.canAdd) return undefined;
    const { lines, toAdd: sent } = this;
    this.adding = true;
    this._host.requestUpdate();
    try {
      const added = await this._ask<Added<Failure>>(
        "add_items",
        sent.map(({ text }) => text),
      );
      const { done, error } = added;
      // Nothing can be pasted or unticked meanwhile, but the card can show another list.
      if (this.lines === lines) {
        this.lines = error ? sent.slice(done) : [];
        this.failed = !!error;
        this.tooMany = false;
        this.meal = undefined;
        if (this.lines.length) this._check();
      }
      if (!error) return added;
      await this._explain(error);
    } catch (error) {
      // All stay. Those that were added after all are not added twice.
      await this._explain(error as Failure);
    } finally {
      this.adding = false;
      this._host.requestUpdate();
    }
    return undefined;
  }

  /** Ask what is on the list already. The lines are shown meanwhile. */
  private async _check(): Promise<void> {
    const check = ++this._checks;
    const { lines } = this;
    this._checking = true;
    this._host.requestUpdate();
    try {
      const { items } = await this._ask<{ items: Checked[] }>(
        "check_items",
        lines.map(({ text }) => text),
      );
      if (check !== this._checks) return;
      const checked = new Map(lines.map(({ id }, place) => [id, items[place]]));
      // Some can have been unticked meanwhile.
      this.lines = this.lines.map((line) => {
        const { result, similar, same_as } = checked.get(line.id)!;
        return {
          ...line,
          similar,
          alreadyThere: result === "already_there",
          sameAs: lines[same_as].id,
        };
      });
    } catch (error) {
      // They can be added anyway, since the integration does not add the same thing twice.
      if (check === this._checks) await this._explain(error as Failure);
    } finally {
      if (check === this._checks) {
        this._checking = false;
        this._host.requestUpdate();
      }
    }
  }
}
