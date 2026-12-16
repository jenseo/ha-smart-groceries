import type { Connection } from "./home-assistant";

export interface Section {
  id: string;
  name: string;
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

/** Follow a list. Returns a function that stops following it. */
export function followList(
  connection: Connection,
  entityId: string,
  onChange: (view: ListView) => void,
): () => void {
  const unsubscribe = connection.subscribeMessage<ListView>(
    onChange,
    { type: "smart_groceries/list/subscribe", entity_id: entityId },
    { resubscribe: false },
  );
  return () => {
    unsubscribe.then((stop) => stop());
  };
}
