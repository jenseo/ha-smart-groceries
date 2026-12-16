import type { Connection } from "./home-assistant";

export interface Section {
  id: string;
  /** Chosen by the user. "Other" has none, since it is translated. */
  name?: string;
}

export interface Store {
  id: string;
  name: string;
  /** In the order you walk through the store. The last one is "Other". */
  sections: Section[];
}

export interface Item {
  uid: string;
  summary: string;
  completed: boolean;
  /** Null when there are no stores. */
  section: string | null;
}

/** What the integration tells the card about a list. */
export interface ListView {
  stores: Store[];
  store: string | null;
  needs_sorting: boolean;
  /** In the order to show them. Null when the list is not available. */
  items: Item[] | null;
}

const SECONDS_BEFORE_TRYING_AGAIN = 5;

/**
 * Follow a list, also after Home Assistant has restarted. Undefined means that the
 * integration does not answer. Returns a function that stops following.
 *
 * Home Assistant's own way of following again is not used, since it gives up if the
 * integration has not started yet.
 */
export function followList(
  connection: Connection,
  entityId: string,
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
        { type: "smart_groceries/list/subscribe", entity_id: entityId },
        { resubscribe: false },
      );
      if (thisAttempt === attempt) unsubscribe = stop;
      else await stop();
    } catch {
      if (thisAttempt === attempt) {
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
