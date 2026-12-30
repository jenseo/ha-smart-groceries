import type { ReactiveControllerHost } from "lit";
import type { ListView } from "./list-view";

/** An item that is checked off in the card, but not yet in what the integration tells. */
interface Check {
  state: "sending" | "saved";
  /** Whether the list has saved it. Never fails. */
  saved: Promise<boolean>;
}

/**
 * Items that were just checked off. They are shown as checked off at once, and go back
 * if the list does not save it.
 */
export class CheckingOff {
  /** By uid, in the order they were checked off. */
  private _checks = new Map<string, Check>();

  constructor(
    private readonly _host: ReactiveControllerHost,
    /** Check an item off in the list. Explains what went wrong, if it does not work. */
    private readonly _save: (uid: string) => Promise<boolean>,
  ) {}

  /** Forget everything, before another list is shown. */
  clear(): void {
    this._checks.clear();
  }

  add(uid: string): void {
    const check: Check = { state: "sending", saved: this._save(uid) };
    this._checks.set(uid, check);
    this._host.requestUpdate();
    check.saved.then((saved) => {
      // Shown as checked off until the integration tells that it is.
      if (saved) check.state = "saved";
      else if (this._checks.get(uid) === check) this._checks.delete(uid);
      this._host.requestUpdate();
    });
  }

  /**
   * Show an item as left to buy again. Returns whether it then has to be brought back in
   * the list too, which is known once the list has answered.
   */
  async takeBack(uid: string): Promise<boolean> {
    const check = this._checks.get(uid);
    if (!check) return true;
    this._checks.delete(uid);
    this._host.requestUpdate();
    // Not if it has been checked off again meanwhile.
    return (await check.saved) && !this._checks.has(uid);
  }

  /** What the integration told now counts, but for what it cannot know yet. */
  settle(view: ListView): void {
    const left = new Set(view.items?.filter((item) => !item.completed).map(({ uid }) => uid));
    for (const [uid, { state }] of this._checks) {
      if (state === "saved" || !left.has(uid)) this._checks.delete(uid);
    }
  }

  /** The list with these items checked off. */
  shown(view: ListView): ListView {
    if (!this._checks.size || !view.items) return view;
    let added = 0;
    const items = view.items.map((item) => {
      if (item.completed || !this._checks.has(item.uid)) return item;
      added++;
      return { ...item, completed: true };
    });
    return { ...view, items, checked_off: view.checked_off + added };
  }
}
