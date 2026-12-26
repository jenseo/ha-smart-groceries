import type { Locator, Page } from "@playwright/test";

/** A finger, with the events that a browser sends for it. */
export class Finger {
  private _x = 0;
  private _y = 0;
  private _target?: Locator;

  constructor(
    private readonly _page: Page,
    private readonly _pointerType: "touch" | "mouse" = "touch",
  ) {}

  private async _send(type: string, changes: object = {}) {
    const event = {
      pointerId: 7,
      pointerType: this._pointerType,
      isPrimary: true,
      button: 0,
      clientX: this._x,
      clientY: this._y,
      bubbles: true,
      cancelable: true,
      composed: true,
      ...changes,
    };
    await this._target!.dispatchEvent(type, event);
  }

  async press(target: Locator) {
    const box = (await target.boundingBox())!;
    this._target = target;
    // On the text, between the checkbox and the menu.
    this._x = box.x + box.width / 2;
    this._y = box.y + box.height / 2;
    await this._send("pointerdown");
  }

  async hold() {
    await this._page.clock.runFor(600);
  }

  async moveBy(y: number) {
    await this.moveToHeight(this._y + y);
  }

  async moveTo(target: Locator) {
    const box = (await target.boundingBox())!;
    this._x = box.x + box.width / 2;
    this._y = box.y + box.height / 2;
    await this._send("pointermove");
  }

  async moveToHeight(y: number) {
    this._y = y;
    await this._send("pointermove");
  }

  async moveToSide(x: number) {
    this._x = x;
    await this._send("pointermove");
  }

  async release() {
    await this._send("pointerup");
  }

  /** The browser takes over, such as for scrolling. */
  async cancel() {
    await this._send("pointercancel");
  }
}
