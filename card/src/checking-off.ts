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

/**
 * What came of checking an item off in the list. "unsent" is without a connection, and
 * "unanswered" if it was lost before the answer, so that it may have been saved.
 */
export type Outcome = "saved" | "failed" | "unsent" | "unanswered";

/** An item that is checked off in the card, but not yet in what the integration tells. */
interface Check {
  uid: string;
  entityId: string;
  since: number;
  state: "waiting" | "sending" | "saved";
  /** What came of it the last time it was sent. Never fails. */
  outcome: Promise<Outcome>;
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

  /** The checks that `_sendWaiting` goes through, so that it does so once at a time. */
  private _goingThrough?: Map<string, Check>;

  /** Wait to know whether an item that was taken back had been saved, by uid. */
  private _takenBack = new Map<string, (saved: boolean) => void>();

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
        { uid, entityId, since, state: "waiting", outcome: Promise.resolve("unsent") },
      ]),
    );
    this._dropOld();
  }

  /** The list is not shown any more. What waits is still remembered. */
  stop(): void {
    this._entityId = undefined;
    this._checks = new Map();
    this._tellTakenBack(() => false);
  }

  add(uid: string): void {
    const entityId = this._entityId!;
    const since = Date.now();
    // Before it is sent, since the page can be closed before there is an answer.
    remember(entityId, { ...remembered(entityId), [uid]: since });
    const check: Check = {
      uid,
      entityId,
      since,
      state: "waiting",
      outcome: Promise.resolve("unsent"),
    };
    this._checks.set(uid, check);
    this._send(check);
  }

  private _send(check: Check): Promise<Outcome> {
    check.state = "sending";
    this._host.requestUpdate();
    check.outcome = this._save(check.uid).then((outcome) => {
      if (outcome === "unsent" || outcome === "unanswered") check.state = "waiting";
      else {
        this._forget(check);
        // Shown as checked off until the integration tells that it is.
        if (outcome === "saved") check.state = "saved";
        else if (this._checks.get(check.uid) === check) this._checks.delete(check.uid);
      }
      this._host.requestUpdate();
      return outcome;
    });
    return check.outcome;
  }

  /**
   * Show an item as left to buy again. Returns whether it then has to be brought back in
   * the list too, which is known once the list has answered, or the connection is back.
   */
  async takeBack(uid: string): Promise<boolean> {
    const check = this._checks.get(uid);
    if (!check) return true;
    this._drop(check);
    this._host.requestUpdate();
    const outcome = await check.outcome;
    const saved =
      outcome === "unanswered"
        ? await new Promise<boolean>((tell) => this._takenBack.set(uid, tell))
        : outcome === "saved";
    // Not if it has been checked off again meanwhile.
    return saved && !this._checks.has(uid);
  }

  private _tellTakenBack(wasSaved: (uid: string) => boolean): void {
    for (const [uid, tell] of this._takenBack) tell(wasSaved(uid));
    this._takenBack.clear();
  }

  /**
   * What the integration told now counts, but for what it cannot know yet. What waits is
   * sent, unless the item is gone or already checked off, by someone else or because only
   * the answer was lost.
   */
  settle(view: ListView): void {
    if (!view.items) return;
    const left = new Set(view.items.filter((item) => !item.completed).map(({ uid }) => uid));
    this._tellTakenBack((uid) => !left.has(uid));
    for (const check of this._checks.values()) {
      if (check.state === "saved" || !left.has(check.uid)) this._drop(check);
    }
    this._dropOld();
    this._sendWaiting();
  }

  private _dropOld(): void {
    const oldest = Date.now() - LONGEST_WAIT;
    for (const check of this._checks.values()) {
      if (check.state === "waiting" && check.since < oldest) this._drop(check);
    }
  }

  private _drop(check: Check): void {
    this._checks.delete(check.uid);
    this._forget(check);
  }

  /** Do not send it again. Unless it was checked off once more, which is another time. */
  private _forget({ uid, entityId, since }: Check): void {
    const { [uid]: known, ...others } = remembered(entityId);
    if (known === since) remember(entityId, others);
  }

  /** One at a time, since there can be many, and some lists are slow. */
  private async _sendWaiting(): Promise<void> {
    const checks = this._checks;
    if (this._goingThrough === checks) return;
    this._goingThrough = checks;
    for (const check of checks.values()) {
      if (check.state !== "waiting") continue;
      const outcome = await this._send(check);
      // The connection was lost again, so the rest waits for the next time, or another
      // list is shown.
      if (outcome === "unsent" || outcome === "unanswered" || checks !== this._checks) break;
    }
    if (this._goingThrough === checks) this._goingThrough = undefined;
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
