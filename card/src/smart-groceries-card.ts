import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { classMap } from "lit/directives/class-map.js";
import { live } from "lit/directives/live.js";
import { repeat } from "lit/directives/repeat.js";
import {
  mdiChevronDown,
  mdiDeleteSweep,
  mdiDotsVertical,
  mdiDragVertical,
  mdiSort,
  mdiStoreOutline,
} from "@mdi/js";
import { Dragging } from "./dragging";
import {
  CAN_DELETE_ITEMS,
  CAN_UPDATE_ITEMS,
  type HomeAssistant,
  type HomeAssistantError,
  type Notification,
} from "./home-assistant";
import {
  followList,
  type Item,
  type ListView,
  type Section,
  type Store,
} from "./list-view";
import { textsIn } from "./texts";

interface CardConfig {
  type: string;
  entity: string;
}

interface Undo {
  entity_id: string;
  store: string;
  /** Section ids by spelling, as the integration told when the item was moved. */
  before: Record<string, string | null>;
}

const isTodoList = (entity?: string) => !!entity?.startsWith("todo.");

/**
 * Home Assistant only loads a component when something on the page needs it. Its own
 * to-do card needs nearly the same ones, so making one loads them.
 */
async function loadComponents(entity: string): Promise<void> {
  const helpers = await window.loadCardHelpers();
  helpers.createCardElement({ type: "todo-list", entity });
}

@customElement("smart-groceries-card")
export class SmartGroceriesCard extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;

  @state() private _config?: CardConfig;

  /** Undefined until the integration has answered. */
  @state() private _view?: ListView | "not_available";

  /** What the integration told last. Not shown until an item that is dragged is dropped. */
  private _latestView?: ListView | "not_available";

  @state() private _switching = false;

  /** Whether the checked-off items are unfolded. Only then are they built, as they can be many. */
  @state() private _checkedOffOpen = false;

  /** The item whose menu was opened last. Only that menu has the sections, since each costs. */
  @state() private _menuOpenFor?: string;

  /** Items that are being checked off or brought back, by uid. */
  @state() private _toggling: ReadonlySet<string> = new Set();

  private _stopFollowing?: () => void;

  private readonly _dragging = new Dragging(this, (item, section) => {
    const view = this._view as ListView;
    const store = view.stores.find(({ id }) => id === view.store)!;
    this._showLatestView();
    if (section && section !== item.section) this._move(item, section, store);
  });

  static getStubConfig(
    _hass: HomeAssistant,
    entities: string[],
    otherEntities: string[],
  ): Partial<CardConfig> {
    return { entity: [...entities, ...otherEntities].find(isTodoList) ?? "" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "entity", required: true, selector: { entity: { domain: "todo" } } },
      ],
      computeLabel: () => textsIn(document.documentElement.lang).list,
    };
  }

  setConfig(config: CardConfig): void {
    if (!isTodoList(config.entity)) {
      // Home Assistant has not told the card which language to use yet.
      throw new Error(textsIn(document.documentElement.lang).choose_list);
    }
    if (config.entity !== this._config?.entity) this._stopFollowingList();
    this._config = config;
  }

  getCardSize(): number {
    return 5;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback(): void {
    super.connectedCallback();
    // Follow the list again if the card was removed and put back.
    this.requestUpdate();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._stopFollowingList();
  }

  protected updated(): void {
    if (!this._stopFollowing && this.isConnected && this.hass && this._config) {
      loadComponents(this._config.entity);
      this._stopFollowing = followList(
        this.hass.connection,
        this._config.entity,
        (view) => {
          this._latestView = view ?? "not_available";
          this._showLatestView();
        },
      );
    }
  }

  private _stopFollowingList(): void {
    this._stopFollowing?.();
    this._stopFollowing = undefined;
    this._dragging.cancel();
    this._view = this._latestView = undefined;
  }

  private _showLatestView(): void {
    if (!this._dragging.item) this._view = this._latestView;
  }

  protected render() {
    const view = this._view;
    if (!view) return html`<ha-card></ha-card>`;
    if (view === "not_available" || !view.items) {
      return html`<ha-card>
        <ha-alert alert-type="warning">${this._texts.not_available}</ha-alert>
      </ha-card>`;
    }
    const left = view.items.filter((item) => !item.completed);
    const checkedOff = view.items.filter((item) => item.completed);
    const store = view.stores.find(({ id }) => id === view.store);
    return html`<ha-card>
      ${store ? this._renderHeader(view, store) : this._renderNoStores()}
      ${left.length ? nothing : html`<p>${this._texts.nothing_left}</p>`}
      ${store ? this._renderSections(store, left) : this._renderItems(left)}
      ${checkedOff.length ? this._renderCheckedOff(checkedOff, store) : nothing}
    </ha-card>`;
  }

  private _renderHeader(view: ListView, store: Store) {
    return html`<header>
      ${
        view.stores.length > 1
          ? html`<ha-dropdown
              @wa-select=${(event: CustomEvent<{ item: { value: string } }>) =>
                this._useStore(event.detail.item.value)}
            >
              <ha-button slot="trigger" appearance="plain" variant="neutral">
                <ha-svg-icon slot="start" .path=${mdiStoreOutline}></ha-svg-icon>
                ${store.name}
                <ha-svg-icon slot="end" .path=${mdiChevronDown}></ha-svg-icon>
              </ha-button>
              ${view.stores.map(
                ({ id, name }) => html`
                  <ha-dropdown-item .value=${id} .selected=${id === store.id}>
                    ${name}
                  </ha-dropdown-item>
                `,
              )}
            </ha-dropdown>`
          : html`<div class="store">
              <ha-svg-icon .path=${mdiStoreOutline}></ha-svg-icon>
              ${store.name}
            </div>`
      }
      ${
        view.needs_sorting
          ? html`<ha-button
              appearance="filled"
              .disabled=${this._switching}
              @click=${() => this._useStore(store.id)}
            >
              <ha-svg-icon slot="start" .path=${mdiSort}></ha-svg-icon>
              ${this._texts.sort}
            </ha-button>`
          : nothing
      }
    </header>`;
  }

  private _renderNoStores() {
    // Only administrators can open the setup screens.
    return this.hass?.user?.is_admin
      ? html`<div class="no-stores">
          ${this._texts.no_stores}
          <ha-button
            appearance="plain"
            href="/config/integrations/integration/smart_groceries"
          >
            ${this._texts.add_store}
          </ha-button>
        </div>`
      : nothing;
  }

  private _renderSections(store: Store, left: Item[]) {
    const dragged = this._dragging.item;
    return store.sections.map((section) => {
      const items = left.filter((item) => item.section === section.id);
      // While dragging, only the headings are drop targets, so that all fit on the screen.
      const shown = dragged ? items.filter(({ uid }) => uid === dragged.uid) : items;
      const classes = { target: !!dragged, over: this._dragging.over === section.id };
      return items.length || dragged
        ? html`<section class=${classMap(classes)} data-id=${section.id}>
            <h2>${this._nameOf(section)}</h2>
            ${shown.length ? this._renderItems(shown, store, true) : nothing}
          </section>`
        : nothing;
    });
  }

  private _renderCheckedOff(items: Item[], store?: Store) {
    return html`<details
      @toggle=${(event: Event) =>
        (this._checkedOffOpen = (event.currentTarget as HTMLDetailsElement).open)}
    >
      <summary>
        ${this._texts.checked_off} (${items.length})
        <ha-svg-icon .path=${mdiChevronDown}></ha-svg-icon>
      </summary>
      ${this._checkedOffOpen ? this._renderItems(items, store) : nothing}
      ${
        this._supports(CAN_DELETE_ITEMS)
          ? html`<ha-button
              class="clear"
              appearance="plain"
              variant="danger"
              @click=${this._clear}
            >
              <ha-svg-icon slot="start" .path=${mdiDeleteSweep}></ha-svg-icon>
              ${this._texts.clear}
            </ha-button>`
          : nothing
      }
    </details>`;
  }

  private _renderItems(items: Item[], store?: Store, canBeDragged = false) {
    const disabled = !this._supports(CAN_UPDATE_ITEMS);
    return html`<ul>
      ${repeat(
        items,
        (item) => item.uid,
        (item) => html`
          <li
            class=${classMap({
              draggable: canBeDragged,
              lifted: this._dragging.item?.uid === item.uid,
              // Letting go would put it back where it was.
              "going-back":
                this._dragging.item?.uid === item.uid && !this._dragging.over,
            })}
            data-uid=${item.uid}
            @pointerdown=${(event: PointerEvent) => {
              const onMenu = (event.target as Element).closest(".menu");
              if (canBeDragged && !onMenu) this._dragging.press(event, item);
            }}
          >
            <div
              class="check"
              @click=${(event: Event) => {
                // The checkbox takes care of taps on itself.
                if (event.target === event.currentTarget && !disabled) {
                  this._toggle(item);
                }
              }}
            >
              <ha-checkbox
                .checked=${live(item.completed !== this._toggling.has(item.uid))}
                .disabled=${disabled}
                .accessibleLabel=${item.summary}
                @change=${() => this._toggle(item)}
              ></ha-checkbox>
            </div>
            <span>${item.summary}</span>
            ${
              store && this._dragging.item?.uid === item.uid
                ? this._renderDragLabel(store)
                : nothing
            }
            ${
              canBeDragged
                ? html`<ha-svg-icon
                    class="drag-hint"
                    aria-hidden="true"
                    .path=${mdiDragVertical}
                  ></ha-svg-icon>`
                : nothing
            }
            ${store ? this._renderMenu(item, store) : nothing}
          </li>
        `,
      )}
    </ul>`;
  }

  /** Above the item that is dragged: where it would land, or that it goes back. */
  private _renderDragLabel(store: Store) {
    const section = store.sections.find(({ id }) => id === this._dragging.over);
    return html`<div class="drag-label">
      ${section ? this._texts.drop_in(this._nameOf(section), store.name) : this._texts.back}
    </div>`;
  }

  private _renderMenu(item: Item, store: Store) {
    return html`<ha-dropdown
      class="menu"
      placement="bottom-end"
      @wa-show=${() => (this._menuOpenFor = item.uid)}
      @wa-select=${(event: CustomEvent<{ item: { value: string } }>) =>
        this._moveFromMenu(item, event.detail.item.value, store)}
    >
      <ha-icon-button
        slot="trigger"
        .label=${this._texts.menu_for(item.summary)}
        .path=${mdiDotsVertical}
      ></ha-icon-button>
      <ha-dropdown-item>
        ${this._texts.move_to}
        ${this._renderMoveTo(item, store)}
      </ha-dropdown-item>
    </ha-dropdown>`;
  }

  /**
   * The sections an item can be moved to. Until its menu opens, only its own one, since
   * Home Assistant only gives "Move to" its arrow if it has a submenu from the start.
   */
  private _renderMoveTo(item: Item, store: Store) {
    const own = store.sections.find(({ id }) => id === item.section) ?? store.sections[0];
    const sections = this._menuOpenFor === item.uid ? store.sections : [own];
    return sections.map(
      (section) => html`
        <ha-dropdown-item
          slot="submenu"
          .value=${section.id}
          .selected=${section.id === item.section}
          aria-current=${section.id === item.section}
        >
          ${this._nameOf(section)}
        </ha-dropdown-item>
      `,
    );
  }

  /** Check an item off, or bring it back. */
  private async _toggle(item: Item): Promise<void> {
    if (this._toggling.has(item.uid)) return;
    this._toggling = new Set(this._toggling).add(item.uid);
    try {
      await this._callTodo("update_item", {
        item: item.uid,
        status: item.completed ? "needs_action" : "completed",
      });
    } finally {
      const toggling = new Set(this._toggling);
      toggling.delete(item.uid);
      this._toggling = toggling;
    }
  }

  /** Sort the list for a store, which then is the one that is shown. */
  private async _useStore(store: string): Promise<void> {
    this._switching = true;
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/use_store",
        entity_id: this._config!.entity,
        store,
      });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    } finally {
      this._switching = false;
    }
  }

  private async _moveFromMenu(item: Item, section: string, store: Store) {
    await this._keepFocus(item, this._move(item, section, store));
  }

  /** Put an item's product in another section of a store, from now on. */
  private async _move(item: Item, section: string, store: Store): Promise<void> {
    const request = { entity_id: this._config!.entity, store: store.id };
    this._showInSection(item, section, store);
    try {
      const { before } = await this.hass!.callWS<Pick<Undo, "before">>({
        type: "smart_groceries/list/move_item",
        ...request,
        item: item.summary,
        section,
      });
      const name = this._nameOf(store.sections.find(({ id }) => id === section)!);
      this._notify({
        // The next one replaces this, so that Undo is always about the last move.
        id: "smart-groceries-moved",
        message: this._texts.moved(item.summary, name, store.name),
        duration: 8000,
        action: {
          text: this._texts.undo,
          action: () => this._keepFocus(item, this._undoMove({ ...request, before })),
        },
      });
    } catch (error) {
      this._showLatestView();
      await this._explain(error as HomeAssistantError);
    }
  }

  /** Until the integration has answered, so that the item does not jump back first. */
  private _showInSection(item: Item, section: string, store: Store): void {
    const view = this._view;
    if (!view || view === "not_available" || view.store !== store.id) return;
    this._view = {
      ...view,
      items:
        view.items?.map((other) =>
          other.uid === item.uid ? { ...other, section } : other,
        ) ?? null,
    };
  }

  private async _undoMove(request: Undo): Promise<void> {
    try {
      await this.hass!.callWS({ type: "smart_groceries/list/undo_move", ...request });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    }
  }

  /**
   * Keep the focus at an item that gets a new place, for those who use a keyboard. If
   * the list is slow, they can have gone on to something else before it is done.
   */
  private async _keepFocus(item: Item, change: Promise<void>): Promise<void> {
    await this._focusMenu(item);
    await change;
    await this.updateComplete;
    if (document.activeElement === document.body) await this._focusMenu(item);
  }

  private async _focusMenu(item: Item): Promise<void> {
    await this.updateComplete;
    this.renderRoot
      .querySelector<HTMLElement>(`li[data-uid="${CSS.escape(item.uid)}"] .menu > *`)
      ?.focus({ preventScroll: true });
  }

  private async _explain(error: HomeAssistantError): Promise<void> {
    let message: string | undefined;
    if (error.translation_domain && error.translation_key) {
      const localize = await this.hass!.loadBackendTranslation(
        "exceptions",
        error.translation_domain,
      );
      message = localize(
        `component.${error.translation_domain}.exceptions.${error.translation_key}.message`,
        error.translation_placeholders,
      );
    }
    this._notify({ message: message || error.message || this._texts.no_connection });
  }

  private _notify(detail: Notification): void {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail, bubbles: true, composed: true }),
    );
  }

  private async _clear(): Promise<void> {
    const helpers = await window.loadCardHelpers();
    const confirmed = await helpers.showConfirmationDialog(this, {
      title: this._texts.clear_question,
      text: this._texts.clear_explanation,
      confirmText: this._texts.clear,
      dismissText: this._texts.cancel,
      destructive: true,
    });
    if (confirmed) await this._callTodo("remove_completed_items");
  }

  private async _callTodo(action: string, data: object = {}): Promise<void> {
    try {
      await this.hass!.callService("todo", action, data, {
        entity_id: this._config!.entity,
      });
    } catch {
      // Home Assistant has already shown what went wrong.
    }
  }

  private _supports(feature: number): boolean {
    const list = this.hass?.states[this._config!.entity];
    return !!((list?.attributes.supported_features ?? 0) & feature);
  }

  private _nameOf(section: Section): string {
    return section.name ?? this._texts.other;
  }

  private get _texts() {
    return textsIn(this.hass?.language);
  }

  static styles = css`
    ha-card {
      padding-block: var(--ha-space-2, 8px);
    }

    header,
    .store,
    .no-stores {
      align-items: center;
      display: flex;
      gap: var(--ha-space-2, 8px);
    }

    header,
    .no-stores {
      flex-wrap: wrap;
      justify-content: space-between;
      padding-inline: var(--ha-space-2, 8px);
    }

    .store,
    .no-stores {
      min-height: 40px;
      padding-inline: var(--ha-space-4, 16px);
    }

    header .store {
      padding-inline: var(--ha-space-2, 8px);
    }

    ha-alert {
      display: block;
      padding-inline: var(--ha-space-2, 8px);
    }

    p {
      color: var(--secondary-text-color);
      margin: 0;
      padding: var(--ha-space-4, 16px);
    }

    h2,
    summary {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-m, 14px);
      font-weight: var(--ha-font-weight-medium, 500);
    }

    h2 {
      margin: 0;
      padding: var(--ha-space-3, 12px) var(--ha-space-4, 16px) 0;
    }

    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }

    li {
      align-items: center;
      display: flex;
      font-size: var(--ha-font-size-l, 16px);
      padding-inline-end: var(--ha-space-1, 4px);
    }

    .draggable {
      -webkit-touch-callout: none;
      -webkit-user-select: none;
      user-select: none;
    }

    .drag-hint {
      color: var(--secondary-text-color);
      display: none;
      flex: none;
      height: 24px;
      width: 24px;
    }

    /* Only with a mouse, since a hover would stay behind after a tap. */
    @media (hover: hover) {
      li:not(.lifted):hover {
        background: color-mix(in srgb, var(--primary-text-color, currentColor) 8%, transparent);
        border-radius: var(--ha-border-radius-sm, 4px);
      }

      .draggable {
        cursor: grab;
      }

      .draggable:hover .drag-hint {
        display: block;
      }
    }

    /*
     * It floats, so that it leaves no gap in its own section, and is narrower than the
     * sections, so that the one it is over shows beside it.
     */
    .lifted {
      background: var(--card-background-color);
      border-radius: var(--ha-border-radius-md, 8px);
      box-shadow: var(--ha-box-shadow-l, 0 4px 16px);
      box-sizing: border-box;
      cursor: grabbing;
      inset-inline: var(--ha-space-4, 16px);
      position: absolute;
      z-index: 1;
    }

    .target {
      border-radius: var(--ha-border-radius-sm, 4px);
      position: relative;
    }

    /* Tall enough to aim at with a finger. */
    .target h2 {
      padding-block: var(--ha-space-3, 12px);
    }

    .over {
      background: color-mix(in srgb, var(--primary-color, currentColor) 12%, transparent);
      outline: 2px solid var(--primary-color, currentColor);
    }

    /* Only what is in it, so that what is under it does not show through. */
    .going-back > :not(.drag-label) {
      opacity: 0.5;
    }

    /* Above the item, where a finger on it does not cover it. */
    .drag-label {
      background: var(--primary-color);
      border-radius: var(--ha-border-radius-sm, 4px);
      bottom: calc(100% + var(--ha-space-1, 4px));
      color: var(--text-primary-color, #fff);
      font-size: var(--ha-font-size-s, 12px);
      inset-inline-start: var(--ha-space-4, 16px);
      max-width: calc(100% - 2 * var(--ha-space-4, 16px));
      overflow: hidden;
      padding: var(--ha-space-1, 4px) var(--ha-space-2, 8px);
      pointer-events: none;
      position: absolute;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    li span {
      flex: 1;
      overflow-wrap: anywhere;
      padding-block: var(--ha-space-2, 8px);
    }

    .menu {
      color: var(--secondary-text-color);
      flex: none;
    }

    .check {
      align-items: center;
      align-self: stretch;
      cursor: pointer;
      display: flex;
      flex: none;
      justify-content: center;
      min-height: 48px;
      width: 56px;
    }

    summary {
      align-items: center;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      list-style: none;
      min-height: 48px;
      padding-inline: var(--ha-space-4, 16px);
    }

    summary::-webkit-details-marker {
      display: none;
    }

    details[open] summary ha-svg-icon {
      transform: rotate(180deg);
    }

    details li span {
      color: var(--secondary-text-color);
      text-decoration: line-through;
    }

    .clear {
      margin-inline: var(--ha-space-2, 8px);
    }
  `;
}

window.customCards ??= [];
window.customCards.push({
  type: "smart-groceries-card",
  name: textsIn().name,
  // Home Assistant sets the language of the page after the card has been loaded.
  get description() {
    return textsIn(document.documentElement.lang).description;
  },
  preview: true,
});
