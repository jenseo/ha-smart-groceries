import { isConnectionLost, type Connection } from "./home-assistant";

export interface Section {
  id: string;
  /** Chosen by the user. Those that every store has have none, since they are translated. */
  name?: string;
}

/** The id of "Other", for items whose section is not known. */
export const SECTION_OTHER = "other";

/** The id of "Not in this store", for what the store does not sell. */
export const SECTION_NOT_IN_STORE = "not_in_store";

/** Whether every store has the section, after its own ones, so that it stays there. */
export const isBuiltIn = ({ id }: Section) =>
  id === SECTION_OTHER || id === SECTION_NOT_IN_STORE;

export interface Store {
  id: string;
  name: string;
  /** In the order you walk through the store. "Other" and "Not in this store" are last. */
  sections: Section[];
}

/** Items saved under a name, to add all of them at once. */
export interface Meal {
  id: string;
  name: string;
  items: string[];
}

/** An item as the integration names it in an answer. */
export interface ItemRef {
  uid: string;
  summary: string;
  /** Only if it has one. */
  note?: string;
}

export interface Item {
  uid: string;
  summary: string;
  completed: boolean;
  /** Null when there are no stores. */
  section: string | null;
  /** The same for items of the same product. Only compared. Not known in older views. */
  product?: string;
  /** What the item's spelling is linked to, as written on the list if it is there. */
  same_as?: string | null;
  /** The item's description, if it has one. */
  note?: string;
}

/** A spelling the AI suggested, to ask the user whether it is the same product. */
export interface SpellingQuestion {
  item: string;
  same_as: string;
}

/** What the integration tells the card about a list. */
export interface ListView {
  stores: Store[];
  store: string | null;
  /** Whether there are products to ask the AI about. Not known in older views. */
  can_suggest?: boolean;
  /** Whether the store has been taught any section. Not known in older views. */
  has_corrections?: boolean;
  /** Whether an AI Task is chosen in the options. Not known in older views. */
  ai_chosen?: boolean;
  /** Not known in older views. */
  questions?: SpellingQuestion[];
  /** How many items are checked off, also when they are not sent. */
  checked_off: number;
  /**
   * In the order to show them. Null when the list is not available. Checked-off items
   * are only there if the card asked for them.
   */
  items: Item[] | null;
}

const SECONDS_BEFORE_TRYING_AGAIN = 5;

/** With the version of what is stored, so that a new card never reads an old form. */
const storageKey = (entityId: string) => `smart-groceries-card:1:${entityId}`;

/** What a list looked like last time, also before the page was loaded. */
export function rememberedView(entityId: string): ListView | undefined {
  try {
    const stored = localStorage.getItem(storageKey(entityId));
    return stored ? JSON.parse(stored) : undefined;
  } catch {
    // Storage can be turned off, or full.
    return undefined;
  }
}

/**
 * Remember what a list looks like, or forget it if the list is gone. Without the
 * checked-off items, since a card starts with them collapsed.
 */
export function rememberView(entityId: string, view: ListView): void {
  try {
    if (view.items) {
      const items = view.items.filter((item) => !item.completed);
      localStorage.setItem(storageKey(entityId), JSON.stringify({ ...view, items }));
    } else localStorage.removeItem(storageKey(entityId));
  } catch {
    // It is only shown until the integration answers.
  }
}

const collapsedKey = (entityId: string) => `smart-groceries-card:collapsed:1:${entityId}`;

/** The sections whose items are hidden in a list, by store id and then section id. */
export type CollapsedSections = Record<string, string[]>;

/** Which sections were collapsed in a list, in this browser. */
export function collapsedSections(entityId: string): CollapsedSections {
  try {
    return JSON.parse(localStorage.getItem(collapsedKey(entityId)) ?? "{}");
  } catch {
    return {};
  }
}

export function rememberCollapsed(entityId: string, collapsed: CollapsedSections): void {
  try {
    localStorage.setItem(collapsedKey(entityId), JSON.stringify(collapsed));
  } catch {
    // Only how the list is shown.
  }
}

/**
 * Follow a list, also after Home Assistant has restarted, with its checked-off items
 * or only how many there are. Undefined means that the integration does not answer.
 * Returns a function that stops following.
 *
 * Home Assistant's own way of following again is not used, since it gives up if the
 * integration has not started yet.
 */
export function followList(
  connection: Connection,
  entityId: string,
  checkedOff: boolean,
  onChange: (view: ListView | undefined) => void,
): () => void {
  let attempt = 0;
  let timer: number | undefined;
  let unsubscribe: (() => Promise<void>) | undefined;

  const start = async () => {
    const thisAttempt = ++attempt;
    clearTimeout(timer);
    // A subscription from before a restart is already gone.
    unsubscribe = undefined;
    try {
      const stop = await connection.subscribeMessage<ListView>(
        (view) => thisAttempt === attempt && onChange(view),
        {
          type: "smart_groceries/list/subscribe",
          entity_id: entityId,
          // Only when wanted, so that the card also works before Home Assistant has
          // been restarted after an update.
          ...(checkedOff ? { with_checked_off: true } : {}),
        },
        { resubscribe: false },
      );
      if (thisAttempt === attempt) unsubscribe = stop;
      else await stop();
    } catch (error) {
      // What was shown stays until the connection is back, which starts this again.
      if (thisAttempt === attempt && !isConnectionLost(error)) {
        onChange(undefined);
        timer = window.setTimeout(start, SECONDS_BEFORE_TRYING_AGAIN * 1000);
      }
    }
  };

  connection.addEventListener("ready", start);
  start();
  return () => {
    attempt++;
    clearTimeout(timer);
    connection.removeEventListener("ready", start);
    // Nothing to stop if the connection was lost.
    unsubscribe?.().catch(() => undefined);
  };
}
