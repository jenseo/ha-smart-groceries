import type { LitElement, ReactiveController } from "lit";

const HOLD_MILLISECONDS = 500;
/** A CSS property on the card for space above the sections while dragging. */
const SPACE_ABOVE = "--space-above-sections";
/** How far a finger can move and still be holding. More than that is scrolling. */
const STEADY_PIXELS = 8;
/** How far a lifted row is moved before it counts, about half of its height. */
const MEANT_PIXELS = 24;
/** How close to the top or bottom of the screen the card starts to scroll. */
const EDGE_PIXELS = 100;
const FASTEST_PIXELS_PER_MILLISECOND = 0.9;

interface Press<T> {
  dragged: T;
  row: HTMLElement;
  pointerId: number;
  pointerType: string;
  x: number;
  y: number;
}

interface Lift<T> extends Press<T> {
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
  /**
   * What is left to scroll of less than a pixel. Safari drops it from scrollTop, so slow
   * scrolling down would not move at all.
   */
  unscrolled: number;
}

/**
 * Lets something be dragged by pressing and holding its row: an item to another
 * section, or a section to another place among the others. With a mouse, pressing and
 * moving is enough.
 *
 * Sections are `section` elements with the id in `data-id`. The card shows empty ones
 * while `dragged` is set, and must keep the row in the page until then. It puts the
 * space in `--space-above-sections` above the first one.
 *
 * When reordering, the row is in the section that is dragged, which the card shows
 * where it would land. Where that is, is the section it would go before: the first whose middle is below the finger. Not the one under
 * the finger, since the card shows the others making room as it moves, which would
 * put another one there. Sections with `data-fixed`, such as "Other", stay
 * last.
 */
export class Dragging<T> implements ReactiveController {
  private _pressed?: Press<T>;
  private _holding?: number;
  private _lifted?: Lift<T>;
  private _frame?: number;
  private _over?: string;
  private _stopListening?: () => void;

  constructor(
    private readonly _card: LitElement,
    /** The section it is in. Dropping it there puts it back. */
    private readonly _ownSection: (dragged: T) => string | undefined,
    /** Called when it is let go of. Without a section if it was not dropped. */
    private readonly _onEnd: (dragged: T, section?: string) => void,
    private readonly _reordering = false,
  ) {
    _card.addController(this);
  }

  /** What is being dragged. */
  get dragged(): T | undefined {
    return this._lifted?.dragged;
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
  press(event: PointerEvent, dragged: T): void {
    // With the control key it is a right click on a Mac.
    if (this._pressed || event.button !== 0 || event.ctrlKey) return;
    this._pressed = {
      dragged,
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
      this._lifted.x = event.clientX;
      this._lifted.y = event.clientY;
      this._place();
    } else if (distance > STEADY_PIXELS && pressed.pointerType === "mouse") {
      // A mouse does not scroll the page, so moving it while pressed is dragging.
      clearTimeout(this._holding);
      this._lift(event, distance > MEANT_PIXELS);
    } else if (distance > STEADY_PIXELS) {
      this._end(false);
    }
  }

  /** Lift the row, with the pointer where it is now. */
  private async _lift(
    { clientX: x, clientY: y } = { clientX: this._pressed!.x, clientY: this._pressed!.y },
    hasMoved = false,
  ): Promise<void> {
    const pressed = this._pressed!;
    if (!pressed.row.isConnected) {
      this._end(false);
      return;
    }
    const lifted = {
      ...pressed,
      scroller: scrollerOf(pressed.row),
      x,
      y,
      grip: pressed.y - pressed.row.getBoundingClientRect().top,
      offset: 0,
      hasMoved,
      unscrolled: 0,
    };
    this._lifted = lifted;
    // Until it has moved, it belongs in its own section.
    this._over = this._ownSection(pressed.dragged);
    haptic(this._card, "medium");
    // Found again once the empty sections show, since a pop-up that the list fitted in
    // before can scroll only then. Otherwise the page behind it would scroll.
    const missing = await this._updateWithoutMoving(
      pressed.row,
      () => (lifted.scroller = scrollerOf(pressed.row)),
    );
    if (this._lifted !== lifted) return;
    // Near the top of the page it cannot scroll as far as the list folds. The rest is
    // made up with space above the sections, so that the row stays over its own.
    if (missing < 0) this._card.style.setProperty(SPACE_ABOVE, `${-missing}px`);
    this._place();
    this._frame = requestAnimationFrame((now) => this._scrollNearEdges(now, now));
  }

  /** Show the row under the finger, and find the section that is there. */
  private _place(): void {
    const { dragged, row, x, y, grip, offset, hasMoved, pointerType } = this._lifted!;
    const place = row.getBoundingClientRect().top - offset;
    this._lifted!.offset = y - grip - place;
    row.style.transform = `translateY(${this._lifted!.offset}px)`;
    const over = hasMoved ? this._landing(row, x, y, pointerType) : this._ownSection(dragged);
    if (over !== this._over) {
      this._over = over;
      this._card.requestUpdate();
      // A lighter one, so that a change of where it would land is felt without looking.
      if (hasMoved) haptic(this._card, "selection");
    }
  }

  /**
   * Where it would land. For a finger only up and down matters, since it easily slips
   * off the side of the card. A mouse that leaves the card means that it goes back.
   */
  private _landing(row: HTMLElement, x: number, y: number, pointerType: string) {
    const sections = this._reordering
      ? this._sections().filter((section) => !section.contains(row))
      : this._sections();
    const beside = (section: HTMLElement) => {
      const { left, right } = section.getBoundingClientRect();
      return pointerType === "mouse" && (x < left || x >= right);
    };
    if (this._reordering) {
      if (sections.some(beside)) return undefined;
      return sections.find((section) => {
        const { top, bottom } = section.getBoundingClientRect();
        return section.dataset.fixed !== undefined || (top + bottom) / 2 > y;
      })?.dataset.id;
    }
    return sections.find((section) => {
      const { top, bottom } = section.getBoundingClientRect();
      return top <= y && y < bottom && !beside(section);
    })?.dataset.id;
  }

  private _scrollNearEdges(now: number, before: number): void {
    const lifted = this._lifted!;
    const { scroller, y, hasMoved } = lifted;
    const { top, bottom } = visiblePartOf(scroller);
    const past = Math.min(y - top - EDGE_PIXELS, 0) || Math.max(y - bottom + EDGE_PIXELS, 0);
    if (hasMoved && past) {
      const speed = (past / EDGE_PIXELS) * FASTEST_PIXELS_PER_MILLISECOND;
      const limit = FASTEST_PIXELS_PER_MILLISECOND;
      lifted.unscrolled +=
        Math.max(-limit, Math.min(speed, limit)) * Math.max(now - before, 0);
      // The lifted row, shown further down as it scrolls, makes room below the card. It
      // stops where the card ends instead.
      const left = this._card.getBoundingClientRect().bottom - bottom;
      lifted.unscrolled = Math.min(lifted.unscrolled, Math.max(left, 0));
      const pixels = Math.trunc(lifted.unscrolled);
      scroller.scrollTop += pixels;
      lifted.unscrolled -= pixels;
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

    swallowClick(letGo);
    // A moved item lands in a section that should stay where it was dropped. Otherwise the
    // item itself goes back to where it is shown now, under the finger. A section that is
    // reordered is already shown where it lands.
    const moved = section !== undefined && section !== this._ownSection(lifted.dragged);
    const kept = moved && !this._reordering
      ? this._sections().find(({ dataset }) => dataset.id === section)!
      : lifted.row;
    this._onEnd(lifted.dragged, section);
    // Measured before the row is put back in its place, and the space above goes.
    this._updateWithoutMoving(kept, () => lifted.scroller, () =>
      this._card.style.removeProperty(SPACE_ABOVE),
    );
    lifted.row.style.transform = "";
  }

  /**
   * Update the card, and scroll so that something stays where it is on the screen.
   * Returns how far it still moved, such as up when the page cannot scroll further up.
   */
  private async _updateWithoutMoving(
    kept: Element,
    scroller: () => Element,
    change = () => {},
  ): Promise<number> {
    const before = kept.getBoundingClientRect().top;
    change();
    this._card.requestUpdate();
    await this._card.updateComplete;
    if (!kept.isConnected) return 0;
    scroller().scrollTop += kept.getBoundingClientRect().top - before;
    return kept.getBoundingClientRect().top - before;
  }

  private _sections(): HTMLElement[] {
    return [...this._card.renderRoot.querySelectorAll<HTMLElement>("section")];
  }

  /**
   * Also from what is around the card, such as a pop-up that follows a finger moving
   * down to close it.
   */
  private readonly _keepFromScrolling = (event: Event): void => {
    if (!this._lifted) return;
    event.stopPropagation();
    if (event.cancelable) event.preventDefault();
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

/**
 * Felt on a phone. Home Assistant passes it on to its apps, or vibrates if the user
 * wants that. The types are those of Home Assistant, from Apple's guidelines.
 */
function haptic(card: Element, type: "medium" | "selection"): void {
  card.dispatchEvent(new CustomEvent("haptic", { detail: type, bubbles: true, composed: true }));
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
