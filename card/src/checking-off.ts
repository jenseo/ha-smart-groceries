import type { ReactiveControllerHost } from "lit";
import type { ListView } from "./list-view";

/**
 * How long an item waits for a connection. Later, it can be on the list again for the
 * next trip, so then it is left to buy again instead.
 */
const LONGEST_WAIT = 12 * 60 * 60 * 1000;

const storageKey = (entityId: string) => `smart-groceries-card:checking-off:1:${entityId}`;

/** When each item was checked off that a list may not have saved yet, by uid. */
type Remembered = Record<string, number>;

function remembered(entityId: string): Remembered {
  try {
    return JSON.parse(localStorage.getItem(storageKey(entityId)) ?? "{}");
  } catch {
    // Storage can be turned off.
    return {};
  }
}

function remember(entityId: string, checks: Remembered): void {
  try {
    if (Object.keys(checks).length) {
      localStorage.setItem(storageKey(entityId), JSON.stringify(checks));
    } else localStorage.removeItem(storageKey(entityId));
  } catch {
    // Then it is only sent if the page stays open.
  }
}

/** What came of checking an item off in the list. "lost" is the connection. */
export type Outcome = "saved" | "failed" | "lost";

/** An item that is checked off in the card, but not yet in what the integration tells. */
interface Check {
  since: number;
  state: "waiting" | "sending" | "saved";
  /** Whether the list has saved it. Never fails. */
  saved: Promise<boolean>;
}

/**
 * Items that were just checked off. They are shown as checked off at once, and go back
 * if the list does not save it. Without a connection they wait until it is back, also
 * if the page is loaded again meanwhile.
 */
export class CheckingOff {
  /** By uid, in the order they were checked off. */
  private _checks = new Map<string, Check>();

  private _entityId?: string;

  /** The items of which those that wait are being sent. */
  private _sending?: Map<string, Check>;

  constructor(
    private readonly _host: ReactiveControllerHost,
    /** Check an item off in the list. Explains what went wrong, if it does not work. */
    private readonly _save: (uid: string) => Promise<Outcome>,
  ) {}

  /** Take up what was remembered for a list, unless it is followed already. */
  follow(entityId: string): void {
    if (entityId === this._entityId) return;
    this._entityId = entityId;
    this._checks = new Map(
      Object.entries(remembered(entityId)).map(([uid, since]) => [
        uid,
        { since, state: "waiting", saved: Promise.resolve(false) },
      ]),
    );
    this._dropOld();
  }

  /** The list is not shown any more. What waits is still remembered. */
  stop(): void {
    this._entityId = undefined;
    this._checks = new Map();
  }

  add(uid: string): void {
    const since = Date.now();
    const check: Check = { since, state: "sending", saved: Promise.resolve(false) };
    this._checks.set(uid, check);
    // Before it is sent, since the page can be closed before there is an answer.
    remember(this._entityId!, { ...remembered(this._entityId!), [uid]: since });
    this._send(uid, check);
  }

  private _send(uid: string, check: Check): Promise<boolean> {
    const entityId = this._entityId!;
    check.state = "sending";
    this._host.requestUpdate();
    check.saved = this._save(uid).then((outcome) => {
      // Shown as checked off until the integration tells that it is.
      if (outcome !== "lost") this._forget(uid, check, entityId);
      if (outcome === "saved") check.state = "saved";
      else if (outcome === "lost") check.state = "waiting";
      else if (this._checks.get(uid) === check) this._checks.delete(uid);
      this._host.requestUpdate();
      return outcome === "saved";
    });
    return check.saved;
  }

  /**
   * Show an item as left to buy again. Returns whether it then has to be brought back in
   * the list too, which is known once the list has answered.
   */
  async takeBack(uid: string): Promise<boolean> {
    const check = this._checks.get(uid);
    if (!check) return true;
    this._drop(uid, check);
    this._host.requestUpdate();
    // Not if it has been checked off again meanwhile.
    return (await check.saved) && !this._checks.has(uid);
  }

  /**
   * What the integration told now counts, but for what it cannot know yet. What waits is
   * sent, unless the item is gone or already checked off, by someone else or because only
   * the answer was lost.
   */
  settle(view: ListView): void {
    if (!view.items) return;
    const left = new Set(view.items.filter((item) => !item.completed).map(({ uid }) => uid));
    for (const [uid, check] of this._checks) {
      if (check.state === "saved" || !left.has(uid)) this._drop(uid, check);
    }
    this._dropOld();
    this._sendWaiting();
  }

  private _dropOld(): void {
    const oldest = Date.now() - LONGEST_WAIT;
    for (const [uid, check] of this._checks) {
      if (check.state === "waiting" && check.since < oldest) this._drop(uid, check);
    }
  }

  private _drop(uid: string, check: Check): void {
    this._checks.delete(uid);
    this._forget(uid, check, this._entityId!);
  }

  /** Do not send it again. Unless it was checked off once more, which is another time. */
  private _forget(uid: string, { since }: Check, entityId: string): void {
    const { [uid]: known, ...others } = remembered(entityId);
    if (known === since) remember(entityId, others);
  }

  /** One at a time, since there can be many, and some lists are slow. */
  private async _sendWaiting(): Promise<void> {
    const checks = this._checks;
    if (this._sending === checks) return;
    this._sending = checks;
    for (const [uid, check] of checks) {
      if (check.state !== "waiting") continue;
      await this._send(uid, check);
      // The connection was lost again, so the rest waits for the next time, or another
      // list is shown.
      if ((check.state as Check["state"]) === "waiting" || checks !== this._checks) break;
    }
    if (this._sending === checks) this._sending = undefined;
  }

  isWaiting(uid: string): boolean {
    return this._checks.get(uid)?.state === "waiting";
  }

  get anyWaiting(): boolean {
    return [...this._checks.values()].some(({ state }) => state === "waiting");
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
