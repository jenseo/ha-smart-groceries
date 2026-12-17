import type { LitElement, ReactiveController } from "lit";
import type { Item } from "./list-view";

const HOLD_MILLISECONDS = 500;
/** How far a finger can move and still be holding. More than that is scrolling. */
const STEADY_PIXELS = 8;
/** How far a lifted row is moved before it counts, about half of its height. */
const MEANT_PIXELS = 24;
/** How close to the top or bottom of the screen the card starts to scroll. */
const EDGE_PIXELS = 100;
const FASTEST_PIXELS_PER_MILLISECOND = 0.9;

interface Press {
  item: Item;
  row: HTMLElement;
  pointerId: number;
  pointerType: string;
  x: number;
  y: number;
}

interface Lift extends Press {
  scroller: Element;
  /** From the top of the row to the finger. */
  grip: number;
  /** How far the row is shown from its place in the list. */
  offset: number;
  /**
   * Until then the row belongs where it was. Showing the empty sections can put another
   * section under a finger that is still, and an edge can be near without meaning to.
   */
  hasMoved: boolean;
}

/**
 * Lets items be dragged to another section by pressing and holding their row. With a
 * mouse, pressing and moving is enough.
 *
 * Sections are `section` elements with the id in `data-id`. The card shows empty ones
 * while `item` is set, and must keep the row in the page until then.
 */
export class Dragging implements ReactiveController {
  private _pressed?: Press;
  private _holding?: number;
  private _lifted?: Lift;
  private _frame?: number;
  private _over?: string;
  private _stopListening?: () => void;

  constructor(
    private readonly _card: LitElement,
    /** Called when the item is let go of. Without a section if it was not dropped. */
    private readonly _onEnd: (item: Item, section?: string) => void,
  ) {
    _card.addController(this);
  }

  /** The one that is being dragged. */
  get item(): Item | undefined {
    return this._lifted?.item;
  }

  /** The id of the section it would be dropped in. */
  get over(): string | undefined {
    return this._over;
  }

  hostConnected(): void {
    // Safari ignores this if it is added after the finger is already down.
    this._card.addEventListener("touchmove", this._keepFromScrolling, {
      passive: false,
    });
  }

  hostDisconnected(): void {
    this._card.removeEventListener("touchmove", this._keepFromScrolling);
    this.cancel();
  }

  /** Start waiting for a hold, when a pointer is pressed on a row. */
  press(event: PointerEvent, item: Item): void {
    // With the control key it is a right click on a Mac.
    if (this._pressed || event.button !== 0 || event.ctrlKey) return;
    this._pressed = {
      item,
      row: event.currentTarget as HTMLElement,
      pointerId: event.pointerId,
      pointerType: event.pointerType,
      x: event.clientX,
      y: event.clientY,
    };
    this._holding = window.setTimeout(() => this._lift(), HOLD_MILLISECONDS);
    this._listen();
  }

  cancel(): void {
    this._end(false);
  }

  private _listen(): void {
    const listening = new AbortController();
    const { signal } = listening;
    const byThisPointer = (handle: (event: PointerEvent) => void) => (event: Event) => {
      if ((event as PointerEvent).pointerId === this._pressed?.pointerId) {
        handle(event as PointerEvent);
      }
    };
    const listen = (type: string, handle: (event: Event) => void) =>
      window.addEventListener(type, handle, { capture: true, signal });

    listen("pointermove", byThisPointer((event) => this._move(event)));
    listen("pointerup", byThisPointer(() => this._end(true, true)));
    listen("pointercancel", byThisPointer(() => this._end(false, true)));
    listen("scroll", () => {
      if (!this._lifted) this._end(false);
    });
    listen("keydown", (event) => {
      if (this._lifted && (event as KeyboardEvent).key === "Escape") {
        event.stopPropagation();
        this._end(false);
      }
    });
    // Phones open a menu for a long press, which would stop the drag.
    listen("contextmenu", (event) => event.preventDefault());
    this._stopListening = () => listening.abort();
  }

  private _move(event: PointerEvent): void {
    const pressed = this._pressed!;
    const distance = Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y);
    if (this._lifted) {
      this._lifted.hasMoved ||= distance > MEANT_PIXELS;
      this._lifted.y = event.clientY;
      this._place();
    } else if (distance > STEADY_PIXELS && pressed.pointerType === "mouse") {
      // A mouse does not scroll the page, so moving it while pressed is dragging.
      clearTimeout(this._holding);
      this._lift(event.clientY, distance > MEANT_PIXELS);
    } else if (distance > STEADY_PIXELS) {
      this._end(false);
    }
  }

  /** Lift the row, with the pointer where it is now. */
  private async _lift(y = this._pressed!.y, hasMoved = false): Promise<void> {
    const pressed = this._pressed!;
    if (!pressed.row.isConnected) {
      this._end(false);
      return;
    }
    const lifted = {
      ...pressed,
      scroller: scrollerOf(pressed.row),
      y,
      grip: pressed.y - pressed.row.getBoundingClientRect().top,
      offset: 0,
      hasMoved,
    };
    this._lifted = lifted;
    this._card.dispatchEvent(
      // The Home Assistant apps make the phone vibrate.
      new CustomEvent("haptic", { detail: "medium", bubbles: true, composed: true }),
    );
    await this._updateWithoutMoving(pressed.row, lifted.scroller);
    if (this._lifted !== lifted) return;
    this._place();
    this._frame = requestAnimationFrame((now) => this._scrollNearEdges(now, now));
  }

  /** Show the row under the finger, and find the section that is there. */
  private _place(): void {
    const { item, row, y, grip, offset, hasMoved } = this._lifted!;
    const place = row.getBoundingClientRect().top - offset;
    this._lifted!.offset = y - grip - place;
    row.style.transform = `translateY(${this._lifted!.offset}px)`;
    // Only up and down matters, since a finger easily slips off the side of the card.
    const under = this._sections().find((section) => {
      const { top, bottom } = section.getBoundingClientRect();
      return top <= y && y < bottom;
    });
    const over = hasMoved ? under?.dataset.id : (item.section ?? undefined);
    if (over !== this._over) {
      this._over = over;
      this._card.requestUpdate();
    }
  }

  private _scrollNearEdges(now: number, before: number): void {
    const { scroller, y, hasMoved } = this._lifted!;
    const { top, bottom } = visiblePartOf(scroller);
    const past = Math.min(y - top - EDGE_PIXELS, 0) || Math.max(y - bottom + EDGE_PIXELS, 0);
    if (hasMoved && past) {
      const speed = (past / EDGE_PIXELS) * FASTEST_PIXELS_PER_MILLISECOND;
      const limit = FASTEST_PIXELS_PER_MILLISECOND;
      scroller.scrollTop +=
        Math.max(-limit, Math.min(speed, limit)) * Math.max(now - before, 0);
      this._place();
    }
    this._frame = requestAnimationFrame((next) => this._scrollNearEdges(next, now));
  }

  private _end(dropped: boolean, letGo = false): void {
    clearTimeout(this._holding);
    cancelAnimationFrame(this._frame ?? 0);
    this._stopListening?.();
    const lifted = this._lifted;
    const section = dropped ? this._over : undefined;
    this._pressed = this._lifted = this._over = undefined;
    if (!lifted) return;

    lifted.row.style.transform = "";
    swallowClick(letGo);
    const kept =
      this._sections().find(({ dataset }) => dataset.id === section) ??
      lifted.row.closest("section")!;
    this._onEnd(lifted.item, section);
    this._updateWithoutMoving(kept, lifted.scroller);
  }

  /** Update the card, and scroll so that something stays where it is on the screen. */
  private async _updateWithoutMoving(kept: Element, scroller: Element): Promise<void> {
    const before = kept.getBoundingClientRect().top;
    this._card.requestUpdate();
    await this._card.updateComplete;
    if (kept.isConnected) {
      scroller.scrollTop += kept.getBoundingClientRect().top - before;
    }
  }

  private _sections(): HTMLElement[] {
    return [...this._card.renderRoot.querySelectorAll<HTMLElement>("section")];
  }

  private readonly _keepFromScrolling = (event: Event): void => {
    if (this._lifted && event.cancelable) event.preventDefault();
  };
}

/**
 * Letting go of a row can count as a click on what is under it, like the checkbox. The
 * button can still be down, if the drag was stopped in another way.
 */
function swallowClick(letGo: boolean): void {
  const swallow = (event: Event) => {
    event.preventDefault();
    event.stopPropagation();
  };
  const stopSoon = () =>
    setTimeout(
      () => window.removeEventListener("click", swallow, { capture: true }),
      50,
    );
  window.addEventListener("click", swallow, { capture: true });
  if (letGo) stopSoon();
  else window.addEventListener("pointerup", stopSoon, { capture: true, once: true });
}

/** The closest element around another one that can scroll, also outside the card. */
function scrollerOf(element: Element): Element {
  const page = document.scrollingElement ?? document.documentElement;
  let parent = parentOf(element);
  while (parent && parent !== page && parent !== document.body) {
    const { overflowY } = getComputedStyle(parent);
    if (/auto|scroll/.test(overflowY) && parent.scrollHeight > parent.clientHeight) {
      return parent;
    }
    parent = parentOf(parent);
  }
  return page;
}

function parentOf(element: Element): Element | null {
  const parent = element.assignedSlot ?? element.parentNode;
  return parent instanceof ShadowRoot ? parent.host : (parent as Element | null);
}

function visiblePartOf(scroller: Element): { top: number; bottom: number } {
  if (scroller === document.scrollingElement) return { top: 0, bottom: innerHeight };
  const { top, bottom } = scroller.getBoundingClientRect();
  return { top: Math.max(top, 0), bottom: Math.min(bottom, innerHeight) };
}
