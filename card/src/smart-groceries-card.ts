import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { classMap } from "lit/directives/class-map.js";
import { live } from "lit/directives/live.js";
import { repeat } from "lit/directives/repeat.js";
import {
  mdiChevronDown,
  mdiCloudOffOutline,
  mdiCreation,
  mdiDeleteSweep,
  mdiDotsVertical,
  mdiDragHorizontalVariant,
  mdiDragVertical,
  mdiFormatListBulleted,
  mdiHistory,
  mdiPencil,
  mdiPlus,
  mdiReorderHorizontal,
  mdiSilverwareForkKnife,
} from "@mdi/js";
import { CheckingOff, type Outcome } from "./checking-off";
import { Dragging } from "./dragging";
import {
  CAN_CREATE_ITEMS,
  CAN_DELETE_ITEMS,
  CAN_SET_NOTES,
  CAN_UPDATE_ITEMS,
  isConnectionLost,
  type HomeAssistant,
  type HomeAssistantError,
  type Notification,
} from "./home-assistant";
import { mostAlike } from "./likeness";
import {
  followList,
  collapsedSections,
  isBuiltIn,
  rememberCollapsed,
  rememberView,
  rememberedView,
  type CollapsedSections,
  SECTION_NOT_IN_STORE,
  SECTION_OTHER,
  type Item,
  type ItemRef,
  type ListView,
  type Meal,
  type Section,
  type SpellingQuestion,
  type Store,
} from "./list-view";
import { logo, logoInColour } from "./logo";
import "./meals-view";
import { LINES_AT_ONCE, Pasting, type PastedLine } from "./pasting";
import { fill, textsIn } from "./texts";
import { webAddressesToFollow } from "./web-addresses";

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

/** What the integration answers when an item is added. */
interface AddAnswer {
  result: "added" | "replaced" | "already_there" | "similar";
  /** What was left to buy of the same product already. */
  similar: ItemRef[];
}

/** An item that has the same product with another amount or note on the list. */
interface Question {
  text: string;
  similar: ItemRef[];
  /** The checked-off item that is brought back, if it is one. */
  uncheck?: ItemRef;
}

/** The user chose this when asked about the same product with another amount or note. */
type Choice = { add_too: true } | { replace: string };

/** The message with Undo after an item is checked off, by the id that replaces it. */
const CHECKED_OFF_MESSAGE = "smart-groceries-checked-off";

/** How long typing pauses before checked-off items are looked up. */
const TYPING_PAUSE = 150;

/** How long in the background before the card shows the list again, and not the meals. */
const LONG_AWAY = 10 * 60 * 1000;

/** Where stores are added and edited. Only administrators can open it. */
const SETUP_SCREENS = "/config/integrations/integration/smart_groceries";
const ABOUT_AI =
  "https://github.com/jenseo/ha-smart-groceries#suggesting-sections-with-ai-optional";

/** Go to the setup screens without loading the page again, as Home Assistant does. */
function openSetupScreens(): void {
  history.pushState(null, "", SETUP_SCREENS);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
}

/** Items by the id of their section, in one pass, since there can be hundreds. */
function itemsBySection(items: Item[]): Map<string | null, Item[]> {
  const bySection = new Map<string | null, Item[]>();
  for (const item of items) {
    const inSection = bySection.get(item.section);
    if (inSection) inSection.push(item);
    else bySection.set(item.section, [item]);
  }
  return bySection;
}

/**
 * Two items of different products, if there are, so that each row can tell whether
 * there is another product to link it to without looking at all items.
 */
function twoProducts(items: Item[]): Item[] {
  const first = items.find((item) => item.product !== undefined);
  const second =
    first && items.find((item) => item.product !== undefined && item.product !== first.product);
  return second ? [first, second] : [];
}

/** The sections with one moved to before another. */
function movedBefore(sections: Section[], moved: Section, before: string): Section[] {
  const others = sections.filter(({ id }) => id !== moved.id);
  const place = others.findIndex(({ id }) => id === before);
  return [...others.slice(0, place), moved, ...others.slice(place)];
}

/** An item's text with its note, for names that cannot be styled. */
const withNote = (text: string, note?: string) => (note ? `${text} (${note})` : text);

/** Between groups in a submenu. */
const divider = html`<div slot="submenu" role="separator" class="divider"></div>`;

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

  /** What the list looked like last time until the integration has answered, if known. */
  @state() private _view?: ListView | "not_available";

  /** What the integration told last. Not shown until an item that is dragged is dropped. */
  private _latestView?: ListView | "not_available";

  /** The store that the list is sorted for or switched to. The list waits meanwhile. */
  @state() private _switching?: string;

  /** While the AI is asked, the list waits, so that nothing changes under it. */
  @state() private _suggesting = false;

  /** Whether the card shows the store's sections to reorder and add to, without items. */
  @state() private _editingSections = false;

  @state() private _tab: "list" | "meals" = "list";

  /** When the page went to the background, if it is there. */
  private _awaySince?: number;

  /**
   * The app is often left open, and the list is what someone wants in the store. Not
   * after a short while, such as to copy a recipe.
   */
  private readonly _visibilityChanged = () => {
    if (document.visibilityState === "hidden") this._awaySince = Date.now();
    else if (this._awaySince !== undefined) {
      if (Date.now() - this._awaySince >= LONG_AWAY) this._tab = "list";
      this._awaySince = undefined;
    }
  };

  /** The Meals view stays once it has been opened, with what is typed in it. */
  private _mealsOpened = false;

  private get _waiting(): boolean {
    return this._suggesting || this._switching !== undefined;
  }

  /** Whether the checked-off items are unfolded. Only then are they built, as they can be many. */
  @state() private _checkedOffOpen = false;

  /** The sections whose items are hidden, per store, for the list in `_collapsedFor`. */
  @state() private _collapsed: CollapsedSections = {};

  private _collapsedFor?: string;

  /**
   * The stores where "Not in this store" is open. Not remembered in the browser, so that
   * it is collapsed each time the card is loaded.
   */
  @state() private _notInStoreOpen: ReadonlySet<string> = new Set();

  /** The item whose menu was opened last. Only that menu has the sections, since each costs. */
  @state() private _menuOpenFor?: string;

  @state() private _question?: Question;

  /** Meals that match what is typed. Choosing one shows its items. */
  @state() private _offeredMeals: Meal[] = [];

  /** Checked-off items that match what is typed, which one tap brings back. */
  @state() private _offered: ItemRef[] = [];

  /**
   * The offered meal or item that Enter takes, chosen with the arrow keys. The meals come
   * first. None is -1.
   */
  @state() private _chosen = -1;

  /** Waits for typing to pause before checked-off items are looked up. */
  private _typingTimer?: ReturnType<typeof setTimeout>;

  /** Counts lookups, so that only an answer to the last one is shown. */
  private _lookups = 0;

  private readonly _checkingOff = new CheckingOff(this, (uid) => this._saveCheckedOff(uid));

  /** What is pasted at the list, or a meal that is chosen while typing there. */
  private readonly _pasting = this._newPasting();

  /** The items of the meals chosen in the Meals view, which are shown there. */
  private readonly _choosing = this._newPasting();

  private _newPasting() {
    return new Pasting<HomeAssistantError>(
      this,
      (what, data) => {
        const store = what === "add_items" ? this._shownStore?.id : undefined;
        return this.hass!.callWS({
          type: `smart_groceries/list/${what}`,
          entity_id: this._config!.entity,
          ...(store ? { store } : {}),
          ...data,
        });
      },
      (error) => this._explain(error),
    );
  }

  /** Checked-off items that are being brought back, by uid. */
  @state() private _bringingBack: ReadonlySet<string> = new Set();

  /** See `twoProducts`. Found once each time the card is drawn. */
  private _twoProducts: Item[] = [];

  private _stopFollowing?: () => void;

  /** Whether the list is followed with its checked-off items. */
  private _followingCheckedOff = false;

  private readonly _dragging = new Dragging<Item>(
    this,
    (item) => item.section ?? undefined,
    (item, section) => {
      const store = this._shownStore!;
      this._showLatestView();
      if (section && section !== item.section) this._move(item, section, store);
    },
  );

  /**
   * Headings in Edit sections, which go before another section, or last before "Other".
   * Where it is now is before the section after it.
   */
  private readonly _draggingSection = new Dragging<Section>(
    this,
    (section) => this._sectionAfter(section),
    (section, before) => {
      const store = this._shownStore!;
      this._showLatestView();
      if (before && before !== this._sectionAfter(section)) {
        this._moveSection(section, before, store);
      }
    },
    true,
  );

  private _sectionAfter(section: Section): string {
    const { sections } = this._shownStore!;
    return sections[sections.findIndex(({ id }) => id === section.id) + 1].id;
  }

  private get _shownStore(): Store | undefined {
    const view = this._view;
    if (!view || view === "not_available") return undefined;
    return view.stores.find(({ id }) => id === view.store);
  }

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
    if (config.entity !== this._config?.entity) {
      this._stopFollowingList();
      this._pasting.cancel();
      this._choosing.cancel();
      this._tab = "list";
    }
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
    document.addEventListener("visibilitychange", this._visibilityChanged);
    // Follow the list again if the card was removed and put back.
    this.requestUpdate();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    document.removeEventListener("visibilitychange", this._visibilityChanged);
    this._tab = "list";
    this._stopFollowingList();
  }

  /** Where each heading in Edit sections was before the card is drawn again, by id. */
  private _headingTops = new Map<string, number>();

  protected willUpdate(): void {
    this._headingTops = new Map(
      this._editedSections().map((section) => [
        section.dataset.id!,
        section.getBoundingClientRect().top,
      ]),
    );
    if (!this._view && this._config) {
      this._view = this._latestView = rememberedView(this._config.entity);
    }
    if (this._config && this.isConnected) this._checkingOff.follow(this._config.entity);
    if (this._config && this._collapsedFor !== this._config.entity) {
      this._collapsedFor = this._config.entity;
      this._collapsed = collapsedSections(this._config.entity);
      this._notInStoreOpen = new Set();
    }
    // Not back unasked when a store is added again.
    if (this._editingSections && !this._shownStore) this._editingSections = false;
  }

  protected updated(): void {
    this._glideHeadings();
    // The checked-off items are only sent while their group is open. Until they come, or
    // go, the list stays as it is.
    const switching =
      !!this._stopFollowing && this._followingCheckedOff !== this._checkedOffOpen;
    if (switching) this._stopFollowing!();
    else if (this._stopFollowing) return;
    this._stopFollowing = undefined;
    if (!this.isConnected || !this.hass || !this._config) return;
    const { entity } = this._config;
    if (!switching) loadComponents(entity);
    this._followingCheckedOff = this._checkedOffOpen;
    this._stopFollowing = followList(
      this.hass.connection,
      entity,
      this._checkedOffOpen,
      (view) => {
        // Not answering, such as while Home Assistant restarts, does not mean it is gone.
        if (view) {
          rememberView(entity, view);
          this._checkingOff.settle(view);
        }
        this._latestView = view ?? "not_available";
        this._showLatestView();
      },
    );
  }

  private _editedSections(): HTMLElement[] {
    return [...this.renderRoot.querySelectorAll<HTMLElement>(".edit-sections section")];
  }

  /**
   * Let headings in Edit sections glide to a new place rather than jump, such as when
   * they make room for one that is dragged. Not the one that is dragged, which follows
   * the finger.
   */
  private _glideHeadings(): void {
    if (!this._headingTops.size || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    for (const section of this._editedSections()) {
      const before = this._headingTops.get(section.dataset.id!);
      if (before === undefined || section.querySelector(".lifted")) continue;
      const distance = before - section.getBoundingClientRect().top;
      if (Math.abs(distance) < 1) continue;
      section.animate(
        [{ transform: `translateY(${distance}px)` }, { transform: "translateY(0)" }],
        { duration: 150, easing: "ease-out" },
      );
    }
  }

  private _stopFollowingList(): void {
    this._stopFollowing?.();
    this._stopFollowing = undefined;
    this._dragging.cancel();
    this._draggingSection.cancel();
    this._editingSections = false;
    this._view = this._latestView = undefined;
    this._checkingOff.stop();
  }

  private _showLatestView(): void {
    if (!this._dragging.dragged && !this._draggingSection.dragged) {
      this._view = this._latestView;
    }
  }

  protected render() {
    if (!this._view) return html`<ha-card></ha-card>`;
    if (this._view === "not_available" || !this._view.items) {
      return html`<ha-card>
        <ha-alert alert-type="warning">${this._texts.not_available}</ha-alert>
      </ha-card>`;
    }
    const canAdd = this._supports(CAN_CREATE_ITEMS);
    const shownTab = canAdd && !this._editingSections ? this._tab : "list";
    const choosing = this._choosing.lines.length > 0;
    return html`<ha-card @pointerdown=${this._closeOfferedOutside}>
      ${this._renderHeader(this._view, this._shownStore, shownTab, canAdd)}
      ${shownTab === "list" ? this._renderList(this._view) : nothing}
      ${
        this._mealsOpened
          ? html`<smart-groceries-meals
              ?hidden=${shownTab !== "meals" || choosing}
              .active=${shownTab === "meals"}
              .hass=${this.hass}
              .entity=${this._config!.entity}
              .texts=${this._texts}
              .explain=${this._explainError}
              @meals-chosen=${(event: CustomEvent<Meal[]>) =>
                this._choosing.showMeals(event.detail)}
            ></smart-groceries-meals>`
          : nothing
      }
      ${shownTab === "meals" && choosing ? this._renderPasted(this._choosing) : nothing}
    </ha-card>`;
  }

  private readonly _explainError = (error: HomeAssistantError) => this._explain(error);

  private _renderList(shown: ListView) {
    const view = this._checkingOff.shown(shown);
    const items = view.items!;
    const left = items.filter((item) => !item.completed);
    const checkedOff = this._checkedOffOpen
      ? items.filter((item) => item.completed)
      : [];
    const store = this._shownStore;
    this._twoProducts = twoProducts(items);
    return html`${store ? nothing : this._renderNoStores()}
      <div
        class=${classMap({ waiting: this._waiting })}
        ?inert=${this._waiting}
        aria-busy=${this._waiting}
      >
        ${
          store && this._editingSections
            ? this._renderEditSections(store)
            : html`
              ${this._supports(CAN_CREATE_ITEMS) ? this._renderAdd() : nothing}
              ${this._renderSpellingQuestion(view, store)}
              ${left.length ? nothing : this._renderNothingLeft()}
              ${store ? this._renderSections(view, store, left) : this._renderItems(left)}
              ${view.checked_off ? this._renderCheckedOff(view.checked_off, checkedOff, store) : nothing}
            `
        }
      </div>`;
  }

  /**
   * The store, or the name of the view if it is the meals, which are for all stores. Then
   * the tabs, unless something else is going on, and the button for asking the AI last,
   * on a row of its own, since they do not fit beside each other on a phone.
   */
  private _renderHeader(
    view: ListView,
    store: Store | undefined,
    tab: "list" | "meals",
    canAdd: boolean,
  ) {
    if (!store && !canAdd) return nothing;
    return html`<header>
      ${
        tab === "meals"
          ? html`<h2 class="view-name">${this._texts.meals}</h2>`
          : store
            ? this._renderStoreMenu(view, store)
            : nothing
      }
      ${
        this._editingSections
          ? html`<ha-button
              appearance="filled"
              @click=${() => (this._editingSections = false)}
            >
              ${this._texts.done}
            </ha-button>`
          : this._switching !== undefined && store
            ? this._renderSwitching(view, store)
            : canAdd
              ? this._renderTabs(tab)
              : nothing
      }
      ${store && tab === "list" && !this._editingSections ? this._renderSuggest(view, store) : nothing}
    </header>`;
  }

  private _renderTabs(shown: "list" | "meals") {
    const render = (tab: "list" | "meals", name: string, icon: string) => html`<button
      role="tab"
      aria-label=${name}
      aria-selected=${tab === shown ? "true" : "false"}
      title=${name}
      @click=${() => {
        this._closeOffered();
        this._mealsOpened ||= tab === "meals";
        this._tab = tab;
      }}
    >
      <ha-svg-icon .path=${icon}></ha-svg-icon>
    </button>`;
    return html`<div class="tabs" role="tablist" ?inert=${this._waiting}>
      ${render("list", this._texts.list, mdiFormatListBulleted)}
      ${render("meals", this._texts.meals, mdiSilverwareForkKnife)}
    </div>`;
  }

  /**
   * Everyone gets the menu, also with one store, for Edit sections. The integration
   * stops those who may not change the list. Only administrators can open the setup
   * screens, to edit the stores or add one.
   */
  private _renderStoreMenu(view: ListView, store: Store) {
    const canAddStore = !!this.hass?.user?.is_admin;
    return html`<ha-dropdown
        @wa-select=${(
          event: CustomEvent<{ item: HTMLElement & { value: string } }>,
        ) => {
          const chosen = event.detail.item;
          if (chosen.dataset.action === "setup") openSetupScreens();
          else if (chosen.dataset.action === "edit-sections") {
            this._editingSections = true;
          } else this._useStore(chosen.value);
        }}
      >
        <ha-button
          slot="trigger"
          appearance="plain"
          variant="neutral"
          .disabled=${this._waiting}
        >
          <svg slot="start" class="logo" viewBox="0 0 24 24" aria-hidden="true">
            ${logoInColour}
          </svg>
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
        <ha-dropdown-item data-action="edit-sections">
          <ha-svg-icon slot="icon" .path=${mdiReorderHorizontal}></ha-svg-icon>
          ${this._texts.edit_sections}
        </ha-dropdown-item>
        ${
          canAddStore
            ? html`<ha-dropdown-item data-action="setup">
                  <ha-svg-icon slot="icon" .path=${mdiPencil}></ha-svg-icon>
                  ${this._texts.edit_stores}
                </ha-dropdown-item>
                <ha-dropdown-item data-action="setup">
                  <ha-svg-icon slot="icon" .path=${mdiPlus}></ha-svg-icon>
                  ${this._texts.add_store}
                </ha-dropdown-item>`
            : nothing
        }
      </ha-dropdown>`;
  }

  /** What the list waits for, in place of the tabs, so that the list does not move. */
  private _renderSwitching(view: ListView, store: Store) {
    const to = view.stores.find(({ id }) => id === this._switching);
    return this._renderWaiting(
      this._switching === store.id || !to
        ? this._texts.sorting
        : fill(this._texts.switching_to, { store: to.name }),
    );
  }

  /**
   * The button for asking the AI, while there is something new to ask it about, or that
   * it is asked now. Its answers sort the list. The label says that the AI is asked,
   * since that can cost something.
   */
  private _renderSuggest(view: ListView, store: Store) {
    if (this._suggesting) {
      return html`<div class="with-ai">${this._renderWaiting(this._texts.sorting_with_ai)}</div>`;
    }
    return view.can_suggest
      ? html`<div class="with-ai"><ha-button
          appearance="filled"
          .disabled=${this._waiting}
          @click=${() => this._suggest(store.id)}
        >
          <ha-svg-icon slot="start" .path=${mdiCreation}></ha-svg-icon>
          ${this._texts.sort_with_ai}
        </ha-button></div>`
      : nothing;
  }

  private _renderWaiting(text: string) {
    return html`<div class="waiting-for" role="status">
      <ha-spinner size="small"></ha-spinner>
      ${text}
    </div>`;
  }

  private _renderNoStores() {
    // Only administrators can open the setup screens.
    return this.hass?.user?.is_admin
      ? html`<div class="no-stores">
          ${this._texts.no_stores}
          <ha-button
            appearance="plain"
            href=${SETUP_SCREENS}
          >
            ${this._texts.add_store}
          </ha-button>
        </div>`
      : nothing;
  }

  /** The only place where the card says its name, since the list needs no room here. */
  private _renderNothingLeft() {
    return html`<div class="nothing-left">
      <ha-svg-icon .path=${logo}></ha-svg-icon>
      <p>${this._texts.nothing_left}</p>
      <small>${this._texts.name}</small>
    </div>`;
  }

  private _renderAdd() {
    return html`<div class="add" ?inert=${this._pasting.adding}>
        <ha-input
          .placeholder=${this._texts.add_item}
          enterkeyhint="done"
          @input=${this._typed}
          @keydown=${this._keyInField}
          @paste=${this._pasted}
        >
          <ha-icon-button
            slot="end"
            .label=${this._texts.add_item}
            .path=${mdiPlus}
            @click=${this._addFromField}
          ></ha-icon-button>
        </ha-input>
        ${this._offeredCount ? this._renderOffered() : nothing}
      </div>
      ${this._question ? this._renderQuestion(this._question) : nothing}
      ${this._pasting.lines.length ? this._renderPasted(this._pasting) : nothing}`;
  }

  /** The lines that were pasted, or those of a meal, to untick some before the rest are added. */
  private _renderPasted(pasting: Pasting<HomeAssistantError>) {
    const { lines, toAdd, canAdd, adding, tooMany, failed, meal } = pasting;
    const title = failed
      ? this._texts.not_added
      : meal === undefined
        ? this._texts.add_pasted
        : fill(this._texts.add_meal, { meal });
    const alone = pasting === this._choosing;
    return html`<div
      class=${classMap({ question: true, pasted: true, alone })}
      role="group"
      aria-label=${title}
    >
      <div>${title}</div>
      ${
        tooMany
          ? html`<small>
              ${fill(this._texts.only_first_lines, { count: String(LINES_AT_ONCE) })}
            </small>`
          : nothing
      }
      <ul ?inert=${adding}>
        ${lines.map((line) => this._renderPastedLine(pasting, line))}
      </ul>
      <div class="answers">
        ${
          adding
            ? this._renderWaiting(this._texts.adding)
            : html`<ha-button appearance="plain" @click=${() => pasting.cancel()}>
                  ${this._texts.cancel}
                </ha-button>
                <ha-button
                  appearance="filled"
                  .disabled=${!canAdd}
                  @click=${() => this._addLines(pasting)}
                >
                  ${fill(this._texts.add_count, { count: String(toAdd.length) })}
                </ha-button>`
        }
      </div>
    </div>`;
  }

  /**
   * What is not added is dimmed. What is there already can only be ticked to buy more
   * of it, if it has an amount.
   */
  private _renderPastedLine(pasting: Pasting<HomeAssistantError>, line: PastedLine) {
    const repeated = pasting.isRepeated(line);
    const disabled = !pasting.canTick(line);
    const ticked = pasting.isTicked(line);
    const mark = line.alreadyThere
      ? ticked
        ? fill(this._texts.becomes_on_list, { item: line.more!.item })
        : this._texts.on_the_list
      : repeated
        ? this._texts.same_as_above
        : line.similar.length
          ? fill(this._texts.on_the_list_as, {
              items: line.similar.map(({ summary, note }) => withNote(summary, note)).join(", "),
            })
          : undefined;
    return html`<li
      class=${classMap({ skipped: !ticked, disabled })}
      @click=${(event: Event) => {
        // The checkbox takes care of taps on itself.
        if (!disabled && !(event.target as Element).closest("ha-checkbox")) {
          pasting.toggle(line);
        }
      }}
    >
      <ha-checkbox
        .checked=${live(ticked)}
        .disabled=${disabled}
        .accessibleLabel=${line.text}
        @change=${() => pasting.toggle(line)}
      ></ha-checkbox>
      <span>${line.text}${mark ? html` <small>${mark}</small>` : nothing}</span>
    </li>`;
  }

  private get _offeredCount(): number {
    return this._offeredMeals.length + this._offered.length;
  }

  /** What matches what is typed: meals, and checked-off items to bring back as written. */
  private _renderOffered() {
    const meals = this._offeredMeals;
    return html`<div class="offered">
      ${
        meals.length
          ? html`<div role="group" aria-label=${this._texts.meals}>
              ${meals.map((meal, index) =>
                this._renderOffer(
                  index,
                  mdiSilverwareForkKnife,
                  html`${meal.name} <span class="count">(${meal.items.length})</span>`,
                ),
              )}
            </div>`
          : nothing
      }
      ${
        this._offered.length
          ? html`<div role="group" aria-label=${this._texts.checked_off_before}>
              ${this._offered.map((item, index) =>
                this._renderOffer(
                  meals.length + index,
                  mdiHistory,
                  html`${item.summary} ${this._renderNote(item)}`,
                ),
              )}
            </div>`
          : nothing
      }
    </div>`;
  }

  private _renderOffer(index: number, icon: string, text: unknown) {
    return html`<ha-button
      appearance="plain"
      variant="neutral"
      class=${classMap({ chosen: index === this._chosen })}
      aria-current=${index === this._chosen ? "true" : nothing}
      @click=${() => this._takeOffered(index)}
    >
      <ha-svg-icon slot="start" .path=${icon}></ha-svg-icon>
      ${text}
    </ha-button>`;
  }

  /** As plain text, so that it costs little in long lists. */
  private _renderNote({ note }: ItemRef) {
    return note ? html`<small class="note">${note}</small>` : nothing;
  }

  /** Replace, beside each item of the same product, Add too, or Cancel. */
  private _renderQuestion(asked: Question) {
    const { text, similar, uncheck } = asked;
    const canReplace = this._supports(CAN_UPDATE_ITEMS);
    const question = fill(this._texts.add_question, { item: withNote(text, uncheck?.note) });
    return html`<div class="question" role="group" aria-label=${question}>
      <div>${question}</div>
      <ul>
        ${similar.map(
          (item) => html`<li>
            <span>${item.summary} ${this._renderNote(item)}</span>
            ${
              canReplace
                ? html`<ha-button
                    appearance="plain"
                    aria-label=${fill(this._texts.replace_item, {
                      item: withNote(item.summary, item.note),
                    })}
                    @click=${() => this._answer(asked, { replace: item.uid })}
                  >
                    ${this._texts.replace}
                  </ha-button>`
                : nothing
            }
          </li>`,
        )}
      </ul>
      <div class="answers">
        <ha-button appearance="plain" @click=${() => (this._question = undefined)}>
          ${this._texts.cancel}
        </ha-button>
        <ha-button
          appearance="filled"
          @click=${() => this._answer(asked, { add_too: true })}
        >
          ${this._texts.add_too}
        </ha-button>
      </div>
    </div>`;
  }

  /**
   * Whether a spelling the AI suggested is the same product, one at a time. Not while
   * the card asks about adding, which the user is waiting for.
   */
  private _renderSpellingQuestion(view: ListView, store?: Store) {
    const asked: SpellingQuestion | undefined = view.questions?.[0];
    if (!asked || this._question) return nothing;
    const question = fill(this._texts.is_same, { item: asked.item, other: asked.same_as });
    return html`<div class="question" role="group" aria-label=${question}>
      <div>${question}</div>
      <div class="answers">
        <ha-button appearance="plain" @click=${() => this._unlink(asked.item, store)}>
          ${this._texts.not_same}
        </ha-button>
        <ha-button
          appearance="filled"
          @click=${() => this._link(asked.item, asked.same_as, store)}
        >
          ${this._texts.same}
        </ha-button>
      </div>
    </div>`;
  }

  private _renderSections(view: ListView, store: Store, left: Item[]) {
    const dragged = this._dragging.dragged;
    const bySection = itemsBySection(left);
    return store.sections.map((section) => {
      const items = bySection.get(section.id) ?? [];
      const collapsed = this._isCollapsed(store, section);
      const classes = { target: !!dragged, over: this._dragging.over === section.id, collapsed };
      return items.length || dragged
        ? html`<section class=${classMap(classes)} data-id=${section.id}>
            <h2>
              <button
                class="toggle"
                aria-expanded=${collapsed ? "false" : "true"}
                @click=${() => this._toggleSection(store, section)}
              >
                <span class="name">${this._nameOf(section)}</span>${
                  collapsed && items.length
                    ? html`<span class="count">&nbsp;(${items.length})</span>`
                    : nothing
                }
                <ha-svg-icon .path=${mdiChevronDown}></ha-svg-icon>
              </button>
            </h2>
            ${
              section.id === SECTION_OTHER && !dragged && view.has_corrections === false
                ? this._renderHowToTeach(view, store)
                : nothing
            }
            ${items.length && !collapsed ? this._renderItems(items, store, true) : nothing}
          </section>`
        : nothing;
    });
  }

  private _isCollapsed(store: Store, { id }: Section): boolean {
    return id === SECTION_NOT_IN_STORE
      ? !this._notInStoreOpen.has(store.id)
      : !!this._collapsed[store.id]?.includes(id);
  }

  private _toggleSection(store: Store, section: Section) {
    if (section.id === SECTION_NOT_IN_STORE) {
      const open = new Set(this._notInStoreOpen);
      if (!open.delete(store.id)) open.add(store.id);
      this._notInStoreOpen = open;
      return;
    }
    const before = this._collapsed[store.id] ?? [];
    const after = before.includes(section.id)
      ? before.filter((id) => id !== section.id)
      : [...before, section.id];
    this._collapsed = { ...this._collapsed, [store.id]: after };
    rememberCollapsed(this._config!.entity, this._collapsed);
  }

  /**
   * The headings of all sections, also empty ones, as while an item is dragged. Each but
   * those that every store has can be pressed and held to drag it to another place.
   */
  private _renderEditSections(store: Store) {
    const dragged = this._draggingSection.dragged;
    const before = this._draggingSection.over;
    // While dragged, in the order it would land in, so that the others make room.
    const shown = dragged && before ? movedBefore(store.sections, dragged, before) : store.sections;
    // By id, so that the row that is dragged stays the same element when it moves.
    const sections = repeat(
      shown,
      (section) => section.id,
      (section) => {
        const canBeDragged = !isBuiltIn(section);
        const isDragged = dragged?.id === section.id;
        return html`<section
          class=${classMap({ target: true, landing: isDragged && !!before })}
          data-id=${section.id}
          ?data-fixed=${!canBeDragged}
        >
          <div
            class=${classMap({
              "edited-section": true,
              draggable: canBeDragged,
              lifted: isDragged,
              "going-back": isDragged && !before,
            })}
            @pointerdown=${(event: PointerEvent) => {
              if (canBeDragged) this._draggingSection.press(event, section);
            }}
          >
            <h2>${this._nameOf(section)}</h2>
            ${
              canBeDragged
                ? html`<ha-svg-icon
                    class="handle"
                    aria-hidden="true"
                    .path=${mdiDragHorizontalVariant}
                  ></ha-svg-icon>`
                : nothing
            }
          </div>
        </section>`;
      },
    );
    return html`<div class="edit-sections">${sections}</div>
      <div class="add">
        <ha-input
          class="new-section"
          .placeholder=${this._texts.new_section_title}
          enterkeyhint="done"
          @keydown=${(event: KeyboardEvent) => {
            if (event.key === "Enter" && !event.isComposing) this._addSectionFromField(store);
          }}
        >
          <ha-icon-button
            slot="end"
            .label=${this._texts.add_section}
            .path=${mdiPlus}
            @click=${() => this._addSectionFromField(store)}
          ></ha-icon-button>
        </ha-input>
      </div>`;
  }

  /** Add the section typed in Edit sections, which is back in the field if it fails. */
  private async _addSectionFromField(store: Store): Promise<void> {
    const field = this.renderRoot.querySelector<HTMLElement & { value: string }>(
      ".new-section",
    )!;
    const name = field.value.trim();
    if (!name) return;
    field.value = "";
    const undo = await this._sendNewSection(name, store);
    if (!undo) {
      // Unless something new has been typed meanwhile.
      if (!field.value) field.value = name;
      return;
    }
    this._notify({
      id: "smart-groceries-section-added",
      message: fill(this._texts.section_added, { section: name, store: store.name }),
      duration: 8000,
      action: { text: this._texts.undo, action: undo },
    });
  }

  /** Until the store is taught a first section, where the items it does not know are. */
  private _renderHowToTeach(view: ListView, store: Store) {
    const texts = this._texts;
    let ai: unknown = nothing;
    if (view.can_suggest) ai = texts.press_sort_with_ai;
    // Only administrators can choose an AI.
    else if (!view.ai_chosen && this.hass?.user?.is_admin) {
      ai = this._hasAiTask()
        ? html`${texts.ai_too} ${texts.choose_ai_in}
            <a href=${SETUP_SCREENS}>${texts.name}</a>.`
        : html`${texts.ai_too}
            <a href=${ABOUT_AI} target="_blank" rel="noreferrer">${texts.read_how}</a>.`;
    }
    return html`<p class="how-to-teach">
      ${fill(texts.how_to_teach, { store: store.name })} ${ai}
    </p>`;
  }

  private _hasAiTask(): boolean {
    return Object.keys(this.hass?.states ?? {}).some((id) => id.startsWith("ai_task."));
  }

  private _renderCheckedOff(count: number, items: Item[], store?: Store) {
    // Hidden rather than left out while an item is dragged, so that only the sections are
    // left to choose from, and the items are there at once again afterwards.
    return html`<details
      ?hidden=${!!this._dragging.dragged && this._checkedOffOpen}
      .open=${this._checkedOffOpen}
      @toggle=${(event: Event) =>
        (this._checkedOffOpen = (event.currentTarget as HTMLDetailsElement).open)}
    >
      <summary>
        <span
          >${this._texts.checked_off}${
            this._checkedOffOpen ? nothing : html`<span class="count">&nbsp;(${count})</span>`
          }</span
        >
        ${this._checkingOff.anyWaiting ? this._renderWaitsForConnection() : nothing}
        <ha-svg-icon class="arrow" .path=${mdiChevronDown}></ha-svg-icon>
      </summary>
      ${
        !items.length
          ? nothing
          : store
            ? this._renderCheckedOffSections(store, items)
            : this._renderItems(items)
      }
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

  /**
   * Under headings in the store's order, so that the group works as a list to plan
   * from. Not `section` elements, since those are where items can be dragged to.
   */
  private _renderCheckedOffSections(store: Store, items: Item[]) {
    const bySection = itemsBySection(items);
    return store.sections.map((section) => {
      const inSection = bySection.get(section.id);
      return inSection
        ? html`<div class="checked-off-section">
            <h3>${this._nameOf(section)}</h3>
            ${this._renderItems(inSection, store)}
          </div>`
        : nothing;
    });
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
              lifted: this._dragging.dragged?.uid === item.uid,
              "menu-open": this._menuOpenFor === item.uid,
              // Letting go would put it back where it was.
              "going-back":
                this._dragging.dragged?.uid === item.uid && !this._dragging.over,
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
                .checked=${live(item.completed && !this._bringingBack.has(item.uid))}
                .disabled=${disabled}
                .accessibleLabel=${withNote(item.summary, item.note)}
                @change=${() => this._toggle(item)}
              ></ha-checkbox>
            </div>
            ${this._renderText(item)}
            ${this._checkingOff.isWaiting(item.uid) ? this._renderWaitsForConnection() : nothing}
            ${
              store && this._dragging.dragged?.uid === item.uid && !this._dragging.over
                ? this._renderStaysIn(item, store)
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
            ${this._renderMenu(item, store)}
          </li>
        `,
      )}
    </ul>`;
  }

  /** For what was checked off without a connection, and is not in the list yet. */
  private _renderWaitsForConnection() {
    const label = this._texts.waiting_for_connection;
    return html`<ha-svg-icon
      class="waits"
      role="img"
      aria-label=${label}
      title=${label}
      .path=${mdiCloudOffOutline}
    ></ha-svg-icon>`;
  }

  /** An item's name, with its note under it. Most have none, and get no more elements. */
  private _renderText(item: Item) {
    const name = html`<span>${item.summary}</span>`;
    return item.note ? html`<div class="text">${name}${this._renderNote(item)}</div>` : name;
  }

  /** Above the item that is dragged, when letting go would leave it where it is. */
  private _renderStaysIn(item: Item, store: Store) {
    const section = store.sections.find(({ id }) => id === item.section) ?? {
      id: SECTION_OTHER,
    };
    return html`<div class="drag-label">
      ${fill(this._texts.stays_in, { section: this._nameOf(section) })}
    </div>`;
  }

  /**
   * Only with what the list supports. All but Move to is only built when the menu opens,
   * since every row has a menu. Same as gets its arrow all the same, since it comes with
   * its submenu.
   */
  private _renderMenu(item: Item, store?: Store) {
    const canRename = this._supports(CAN_UPDATE_ITEMS);
    const canDelete = this._supports(CAN_DELETE_ITEMS);
    const canLink = this._hasOtherProduct(item);
    if (!store && !canRename && !canDelete && !canLink) return nothing;
    const open = this._menuOpenFor === item.uid;
    return html`<ha-dropdown
      class="menu"
      placement="bottom-end"
      @wa-show=${() => (this._menuOpenFor = item.uid)}
      @wa-select=${(event: CustomEvent<{ item: HTMLElement & { value: string } }>) =>
        this._selectFromMenu(item, event.detail.item, store)}
    >
      <ha-icon-button
        slot="trigger"
        .label=${fill(this._texts.menu_for, { item: withNote(item.summary, item.note) })}
        .path=${mdiDotsVertical}
      ></ha-icon-button>
      ${
        store
          ? html`<ha-dropdown-item>
              ${this._texts.move_to}
              ${this._renderMoveTo(item, store)}
            </ha-dropdown-item>`
          : nothing
      }
      ${
        open && canLink
          ? html`<ha-dropdown-item>
              ${this._texts.same_as}
              ${this._renderSameAs(item)}
            </ha-dropdown-item>`
          : nothing
      }
      ${
        open && item.same_as
          ? html`<ha-dropdown-item data-action="unlink">
              ${fill(this._texts.not_same_as, { other: item.same_as })}
            </ha-dropdown-item>`
          : nothing
      }
      ${
        open && canRename
          ? html`<ha-dropdown-item data-action="rename">
              ${this._texts.rename}
            </ha-dropdown-item>`
          : nothing
      }
      ${
        open && canRename && this._supports(CAN_SET_NOTES)
          ? html`<ha-dropdown-item data-action="edit-note">
              ${item.note ? this._texts.edit_note : this._texts.add_note}
            </ha-dropdown-item>`
          : nothing
      }
      ${
        open && canDelete
          ? html`<ha-dropdown-item data-action="delete" variant="danger">
              ${this._texts.delete}
            </ha-dropdown-item>`
          : nothing
      }
    </ha-dropdown>`;
  }

  /**
   * The sections an item can be moved to. Until its menu opens, only its own one, since
   * Home Assistant only gives "Move to" its arrow if it has a submenu from the start.
   */
  private _renderMoveTo(item: Item, store: Store) {
    const own = store.sections.find(({ id }) => id === item.section) ?? store.sections[0];
    const open = this._menuOpenFor === item.uid;
    const sections = open ? store.sections : [own];
    return html`${sections.map(
      (section) => html`${
        open && section.id === SECTION_NOT_IN_STORE
          ? divider
          : nothing
      }
        <ha-dropdown-item
          slot="submenu"
          .value=${section.id}
          .selected=${section.id === item.section}
          aria-current=${section.id === item.section}
        >
          ${this._nameOf(section)}
        </ha-dropdown-item>
      `,
    )}${
      open
        ? html`${divider}
          <ha-dropdown-item slot="submenu" data-action="new-section">
            ${this._texts.new_section_menu}
          </ha-dropdown-item>`
        : nothing
    }`;
  }

  /**
   * The other products, with those that look like the item's first. All are there, since
   * the same product can have names that do not look alike.
   */
  private _renderSameAs(item: Item) {
    const others = this._otherProducts(item);
    const alike = mostAlike(item.product!, others, ({ product }) => product!);
    const rest = others.filter((other) => !alike.includes(other));
    const render = (other: Item) => html`<ha-dropdown-item
      slot="submenu"
      data-action="link"
      .value=${other.summary}
    >
      ${other.summary}
    </ha-dropdown-item>`;
    return html`${alike.map(render)}${
      alike.length && rest.length ? divider : nothing
    }${rest.map(render)}`;
  }

  /**
   * The other products an item can be linked to, each once, as its first item is
   * written. Only built when its menu opens, since every row has a menu.
   */
  private _otherProducts(item: Item): Item[] {
    const seen = new Set([item.product]);
    const others: Item[] = [];
    for (const other of (this._view as ListView).items ?? []) {
      if (other.product === undefined || seen.has(other.product)) continue;
      seen.add(other.product);
      others.push(other);
    }
    const { compare } = new Intl.Collator(this.hass?.language);
    return others.sort((a, b) => compare(a.summary, b.summary));
  }

  /** Whether the list has a product other than the item's, without looking at all items. */
  private _hasOtherProduct(item: Item): boolean {
    return (
      item.product !== undefined &&
      this._twoProducts.some(({ product }) => product !== item.product)
    );
  }

  /**
   * Check an item off, or bring it back. Bringing it back works like adding it, so that
   * a product that is left to buy already is not there twice.
   */
  private async _toggle(item: Item): Promise<void> {
    if (!item.completed) {
      this._checkingOff.add(item.uid);
      this._notifyCheckedOff(item);
      return;
    }
    if (!this._bringingBack.has(item.uid)) await this._bringBack(item);
  }

  private async _bringBack(item: Item, choice?: Choice): Promise<void> {
    if (!(await this._checkingOff.takeBack(item.uid))) return;
    this._bringingBack = new Set(this._bringingBack).add(item.uid);
    try {
      await this._add(item.summary, choice, item);
    } finally {
      const bringingBack = new Set(this._bringingBack);
      bringingBack.delete(item.uid);
      this._bringingBack = bringingBack;
    }
  }

  private async _saveCheckedOff(uid: string): Promise<Outcome> {
    const { connected } = this.hass!.connection;
    try {
      await this.hass!.callService(
        "todo",
        "update_item",
        { item: uid, status: "completed" },
        { entity_id: this._config!.entity },
        // Said here instead, in place of the message with Undo.
        false,
      );
      return "saved";
    } catch (error) {
      if (isConnectionLost(error)) return connected ? "unanswered" : "unsent";
      // Not waited for, since what else waits should be sent also if this takes long.
      this._explain(error as HomeAssistantError, CHECKED_OFF_MESSAGE).catch(() => undefined);
      return "failed";
    }
  }

  /**
   * Say what was checked off, with Undo, since a wrong tap sends it to a group that can
   * hold hundreds. Undo brings it back as unchecking it would, but beside any other
   * amount or note of the product left to buy, as it was. The item checked off is then
   * already gone, as a duplicate. An older checked-off item of the product that was removed is
   * not missed, since the product is left to buy again.
   */
  private _notifyCheckedOff(item: Item): void {
    this._notify({
      // The next one replaces this, so that Undo is always about the last item.
      id: CHECKED_OFF_MESSAGE,
      message: fill(this._texts.checked_off_item, { item: item.summary }),
      // Short, since it comes after every item checked off in the store.
      duration: 5000,
      action: {
        text: this._texts.undo,
        action: () =>
          this._keepFocus(item, this._bringBack(item, { add_too: true })),
      },
    });
  }

  /** Sort the list for a store, which then is the one that is shown. */
  private async _useStore(store: string): Promise<void> {
    // The AI's answers would sort the list back for the store it was asked for.
    if (this._waiting) return;
    this._switching = store;
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/use_store",
        entity_id: this._config!.entity,
        store,
      });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    } finally {
      this._switching = undefined;
    }
  }

  /** Ask the AI about products the store does not know, and sort the list. */
  private async _suggest(store: string): Promise<void> {
    if (this._waiting) return;
    this._suggesting = true;
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/suggest_sections",
        entity_id: this._config!.entity,
        store,
      });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    } finally {
      this._suggesting = false;
    }
  }

  private async _selectFromMenu(
    item: Item,
    chosen: HTMLElement & { value: string },
    store?: Store,
  ): Promise<void> {
    const action = chosen.dataset.action;
    if (action === "rename") await this._rename(item);
    else if (action === "edit-note") await this._editNote(item);
    else if (action === "link") {
      await this._keepFocus(item, this._link(item.summary, chosen.value, store, item));
    } else if (action === "unlink") {
      await this._keepFocus(item, this._unlink(item.summary, store, item.same_as!));
    } else if (action === "delete") await this._callTodo("remove_item", { item: item.uid });
    else if (action === "new-section" && store) {
      await this._keepFocus(item, this._addSection(item, store));
    } else if (store) await this._keepFocus(item, this._move(item, chosen.value, store));
  }

  private get _field(): HTMLElement & { value: string } {
    return this.renderRoot.querySelector<HTMLElement & { value: string }>("ha-input")!;
  }

  /**
   * Look up meals and checked-off items once typing pauses. The integration does it, since the
   * card only has the checked-off items while they are shown. Late answers are left out.
   */
  private _typed(): void {
    this._closeOffered();
    const text = this._field.value.trim();
    if (!text) return;
    const lookup = this._lookups;
    this._typingTimer = setTimeout(async () => {
      try {
        const { meals, items } = await this.hass!.callWS<{
          meals?: Meal[];
          items: ItemRef[];
        }>({
          type: "smart_groceries/list/find_checked_off",
          entity_id: this._config!.entity,
          text,
        });
        if (lookup === this._lookups) {
          this._offeredMeals = meals ?? [];
          this._offered = items;
          this._chosen = -1;
        }
      } catch {
        // Only a shortcut, so typing goes on as if nothing was offered.
      }
    }, TYPING_PAUSE);
  }

  /**
   * Enter adds what is typed, or takes what is offered and chosen with the arrow keys. Down goes
   * round from the last to the first, and Up from the first back to what is typed.
   */
  private _keyInField(event: KeyboardEvent): void {
    if (event.isComposing) return;
    const count = this._offeredCount;
    if (event.key === "Enter") {
      if (this._chosen >= 0) this._takeOffered(this._chosen);
      else this._addFromField();
    } else if (event.key === "Escape") this._closeOffered();
    else if (count && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      // Not to the start or end of the text.
      event.preventDefault();
      this._chosen =
        event.key === "ArrowDown"
          ? (this._chosen + 1) % count
          : (this._chosen < 0 ? count : this._chosen) - 1;
    }
  }

  /** Several lines are shown before they are added. All else is pasted as usual. */
  private _pasted(event: ClipboardEvent): void {
    if (!this._pasting.paste(event.clipboardData?.getData("text/plain") ?? "")) return;
    event.preventDefault();
    this._closeOffered();
  }

  /** Until more is typed, also if an answer is on its way. */
  private _closeOffered(): void {
    clearTimeout(this._typingTimer);
    this._lookups++;
    this._offeredMeals = [];
    this._offered = [];
    this._chosen = -1;
  }

  /** It lies over the list, so touching anything else closes it. */
  private _closeOfferedOutside(event: PointerEvent): void {
    const adding = this.renderRoot.querySelector(".add");
    if (this._offeredCount && !event.composedPath().includes(adding!)) {
      this._closeOffered();
    }
  }

  private _clearField(): void {
    this._field.value = "";
    this._closeOffered();
  }

  /** Show the items of an offered meal, or bring back an offered item. */
  private _takeOffered(index: number): void {
    const meal = this._offeredMeals[index];
    if (meal) {
      this._clearField();
      this._pasting.showMeals([meal]);
    } else this._addOffered(this._offered[index - this._offeredMeals.length]);
  }

  /** Add the ticked lines, and say so with Undo, since a meal is many items at once. */
  private async _addLines(pasting: Pasting<HomeAssistantError>): Promise<void> {
    const entity_id = this._config!.entity;
    const added = await pasting.add();
    // Those that could not be added stay where they are, to be tried again.
    if (added && pasting === this._choosing && !pasting.lines.length) {
      this._tab = "list";
      this.renderRoot.querySelector("smart-groceries-meals")?.untick();
    }
    const undo = added?.undo;
    const count = undo ? undo.length : added?.done;
    if (!count) return;
    this._notify({
      message: fill(this._texts.added_count, { count: String(count) }),
      duration: 8000,
      ...(undo
        ? { action: { text: this._texts.undo, action: () => this._undoLines(entity_id, undo) } }
        : {}),
    });
  }

  private async _undoLines(entity_id: string, undo: object[]): Promise<void> {
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/undo_add_items",
        entity_id,
        undo,
      });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    }
  }

  /** Bring back a checked-off item as it was written, as unchecking it would. */
  private async _addOffered(item: ItemRef): Promise<void> {
    const field = this._field;
    const text = field.value;
    this._clearField();
    if (!(await this._add(item.summary, undefined, item)) && !field.value) {
      field.value = text;
    }
  }

  private async _addFromField(): Promise<void> {
    const field = this._field;
    const text = field.value.trim();
    if (!text) return;
    this._clearField();
    // Back in the field if it was not added, unless something new has been typed.
    if (!(await this._add(text)) && !field.value) field.value = text;
  }

  private async _answer({ text, uncheck }: Question, choice: Choice): Promise<void> {
    this._question = undefined;
    await this._add(text, choice, uncheck);
  }

  /**
   * Add an item, sorted for the store that is shown, unless it is there already.
   * Returns whether the integration answered. A checked-off item to bring back keeps
   * its note, which is told since the item can be gone.
   */
  private async _add(text: string, choice?: Choice, uncheck?: ItemRef): Promise<boolean> {
    const view = this._view;
    if (!view || view === "not_available") return false;
    try {
      const { result, similar } = await this.hass!.callWS<AddAnswer>({
        type: "smart_groceries/list/add_item",
        entity_id: this._config!.entity,
        ...(view.store ? { store: view.store } : {}),
        item: text,
        ...choice,
        ...(uncheck ? { uncheck: uncheck.uid } : {}),
        ...(uncheck?.note ? { note: uncheck.note } : {}),
      });
      if (result === "similar") this._question = { text, similar, uncheck };
      if (result === "already_there") {
        this._notify({ message: fill(this._texts.already_there, { item: text }) });
      }
      return true;
    } catch (error) {
      await this._explain(error as HomeAssistantError);
      return false;
    }
  }

  private async _rename(item: Item): Promise<void> {
    const helpers = await window.loadCardHelpers();
    const name = await helpers.showPromptDialog(this, {
      title: this._texts.rename,
      inputLabel: this._texts.name_label,
      defaultValue: item.summary,
      confirmText: this._texts.rename,
      dismissText: this._texts.cancel,
    });
    const text = name?.trim();
    if (text && text !== item.summary) {
      await this._callTodo("update_item", { item: item.uid, rename: text });
    }
  }

  /** Change, add or remove an item's note. Its web addresses can be followed from here. */
  private async _editNote(item: Item): Promise<void> {
    const before = item.note ?? "";
    const helpers = await window.loadCardHelpers();
    const typed = await helpers.showPromptDialog(this, {
      title: before ? this._texts.edit_note : this._texts.add_note,
      inputLabel: this._texts.note_label,
      defaultValue: before,
      multiline: true,
      textBelowInput: webAddressesToFollow(before),
      confirmText: this._texts.save,
      dismissText: this._texts.cancel,
    });
    const note = typed?.trim();
    if (note !== undefined && note !== before) {
      await this._callTodo("update_item", { item: item.uid, description: note || null });
    }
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
      this._notifyMoved(item, name, store, () =>
        this._undo({ type: "smart_groceries/list/undo_move", ...request, before }),
      );
    } catch (error) {
      this._showLatestView();
      await this._explain(error as HomeAssistantError);
    }
  }

  /** Add a section last in a store, before "Other", and move an item there. */
  private async _addSection(item: Item, store: Store): Promise<void> {
    const helpers = await window.loadCardHelpers();
    const typed = await helpers.showPromptDialog(this, {
      title: this._texts.new_section_title,
      inputLabel: this._texts.name_label,
      confirmText: this._texts.add,
      dismissText: this._texts.cancel,
    });
    const name = typed?.trim();
    if (!name) return;
    const undo = await this._sendNewSection(name, store, item);
    if (undo) this._notifyMoved(item, name, store, undo);
  }

  /**
   * Add a section last in a store, before "Other", with an item to move there if any.
   * Returns what undoes it, or nothing if it failed, which is explained.
   */
  private async _sendNewSection(
    name: string,
    store: Store,
    item?: Item,
  ): Promise<(() => Promise<void>) | undefined> {
    const request = { entity_id: this._config!.entity, store: store.id };
    try {
      const { section, before } = await this.hass!.callWS<
        Pick<Undo, "before"> & { section: string }
      >({
        type: "smart_groceries/list/add_section",
        ...request,
        ...(item ? { item: item.summary } : {}),
        name,
      });
      return () =>
        this._undo({
          type: "smart_groceries/list/undo_add_section",
          ...request,
          section,
          before,
        });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
      return undefined;
    }
  }

  /** Put a section before another one. Shown at once, and back as it was if it fails. */
  private async _moveSection(section: Section, before: string, store: Store): Promise<void> {
    this._showStore({ ...store, sections: movedBefore(store.sections, section, before) });
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/move_section",
        entity_id: this._config!.entity,
        store: store.id,
        section: section.id,
        before,
      });
    } catch (error) {
      this._showLatestView();
      await this._explain(error as HomeAssistantError);
    }
  }

  /** Until the integration has answered, so that a section does not jump back first. */
  private _showStore(store: Store): void {
    const view = this._view as ListView;
    this._view = {
      ...view,
      stores: view.stores.map((other) => (other.id === store.id ? store : other)),
    };
  }

  /**
   * Make an item's spelling mean the product of another item, in all stores. Undo
   * keeps the focus at the item it was linked from, if it was from its menu.
   */
  private async _link(
    text: string,
    sameAs: string,
    store?: Store,
    item?: Item,
  ): Promise<void> {
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/link_item",
        ...this._linkRequest(text, store),
        same_as: sameAs,
      });
      this._notify({
        id: "smart-groceries-linked",
        message: fill(this._texts.linked, { item: text, other: sameAs }),
        duration: 8000,
        action: {
          text: this._texts.undo,
          action: () => {
            const undo = this._unlink(text, store);
            return item ? this._keepFocus(item, undo) : undo;
          },
        },
      });
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    }
  }

  /** Make an item's spelling a product of its own again. Says so if told what it was. */
  private async _unlink(text: string, store?: Store, sameAs?: string): Promise<void> {
    try {
      await this.hass!.callWS({
        type: "smart_groceries/list/unlink_item",
        ...this._linkRequest(text, store),
      });
      if (sameAs) {
        const message = fill(this._texts.unlinked, { item: text, other: sameAs });
        this._notify({ message });
      }
    } catch (error) {
      await this._explain(error as HomeAssistantError);
    }
  }

  /** With the store that is shown, so that the list is sorted for it if none is current. */
  private _linkRequest(text: string, store?: Store) {
    return {
      entity_id: this._config!.entity,
      ...(store ? { store: store.id } : {}),
      item: text,
    };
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

  /** Say where an item goes from now on, with Undo, which keeps the focus at it. */
  private _notifyMoved(item: Item, section: string, store: Store, undo: () => Promise<void>) {
    this._notify({
      // The next one replaces this, so that Undo is always about the last move.
      id: "smart-groceries-moved",
      message: fill(this._texts.moved, { item: item.summary, section, store: store.name }),
      duration: 8000,
      action: { text: this._texts.undo, action: () => this._keepFocus(item, undo()) },
    });
  }

  private async _undo({
    type,
    ...request
  }: Undo & { type: string; section?: string }): Promise<void> {
    try {
      await this.hass!.callWS({ type, ...request });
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

  /** Say what went wrong, in place of an earlier message if its id is given. */
  private async _explain(error: HomeAssistantError, id?: string): Promise<void> {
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
    this._notify({
      ...(id ? { id } : {}),
      message: message || error.message || this._texts.no_connection,
    });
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

  /** Returns whether it worked. */
  private async _callTodo(action: string, data: object = {}): Promise<boolean> {
    try {
      await this.hass!.callService("todo", action, data, {
        entity_id: this._config!.entity,
      });
      return true;
    } catch {
      // Home Assistant has already shown what went wrong.
      return false;
    }
  }

  private _supports(feature: number): boolean {
    const list = this.hass?.states[this._config!.entity];
    return !!((list?.attributes.supported_features ?? 0) & feature);
  }

  private _nameOf(section: Section): string {
    if (section.name !== undefined) return section.name;
    return section.id === SECTION_NOT_IN_STORE ? this._texts.not_in_store : this._texts.other;
  }

  private get _texts() {
    return textsIn(this.hass?.language);
  }

  static styles = css`
    ha-card {
      padding-block: var(--ha-space-2, 8px);
    }

    header,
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

    .no-stores {
      min-height: 40px;
      padding-inline: var(--ha-space-4, 16px);
    }

    .view-name {
      color: var(--primary-text-color);
      font-size: var(--ha-font-size-l, 16px);
      padding: 0 var(--ha-space-2, 8px);
    }

    .with-ai {
      flex-basis: 100%;
    }

    .tabs {
      background: var(--secondary-background-color);
      border-radius: 20px;
      display: flex;
      flex: none;
      margin-inline-start: auto;
      padding: 2px;
    }

    .tabs button {
      align-items: center;
      background: none;
      border: none;
      border-radius: 18px;
      color: var(--secondary-text-color);
      cursor: pointer;
      display: flex;
      height: 36px;
      justify-content: center;
      padding: 0;
      width: 48px;
    }

    .tabs ha-svg-icon {
      --mdc-icon-size: 20px;
    }

    .tabs [aria-selected="true"] {
      background: var(--ha-card-background, var(--card-background-color, white));
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);
      color: var(--primary-color);
    }

    .waiting-for {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      gap: var(--ha-space-2, 8px);
      min-height: 40px;
      padding-inline: var(--ha-space-2, 8px);
    }

    .waiting {
      opacity: 0.5;
      transition: opacity 0.2s;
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

    .logo {
      display: block;
      flex: none;
      height: 24px;
      /* As far from the name as the arrow looks, which has space of its own around it. */
      margin-inline-end: 10px;
      width: 24px;
    }

    .nothing-left {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      flex-direction: column;
      padding: var(--ha-space-6, 24px) var(--ha-space-4, 16px);
      text-align: center;
    }

    .nothing-left ha-svg-icon {
      --mdc-icon-size: 56px;
      color: var(--primary-color);
    }

    .nothing-left p {
      color: var(--primary-text-color);
      padding: var(--ha-space-2, 8px) 0 var(--ha-space-1, 4px);
    }

    .nothing-left small {
      font-size: var(--ha-font-size-s, 12px);
    }

    .how-to-teach {
      font-size: var(--ha-font-size-m, 14px);
      padding-block: var(--ha-space-1, 4px) var(--ha-space-2, 8px);
    }

    .how-to-teach a {
      color: var(--primary-color);
    }

    h2,
    h3,
    summary {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-m, 14px);
      font-weight: var(--ha-font-weight-medium, 500);
    }

    h2,
    h3 {
      margin: 0;
      padding: var(--ha-space-3, 12px) var(--ha-space-4, 16px) 0;
    }

    section > h2 {
      padding: 0;
    }

    /*
     * Thinner, so that it looks a little paler than the others, which have the theme's
     * secondary colour too. A paler colour would be hard to read.
     */
    section[data-id="not_in_store"] h2 {
      font-weight: var(--ha-font-weight-normal, 400);
    }

    /* The whole heading, so that it is easy to hit with a thumb. */
    .toggle {
      align-items: center;
      background: none;
      border: none;
      color: inherit;
      cursor: pointer;
      display: flex;
      font: inherit;
      /* As tall as a thumb needs, with the text in the middle. */
      min-height: 48px;
      padding: 0 var(--ha-space-4, 16px);
      text-align: start;
      width: 100%;
    }

    .toggle {
      position: relative;
    }

    /* After a collapsed section, as between items, so that collapsed ones are kept apart. */
    section.collapsed:not(.target) + section .toggle::before {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      content: "";
      inset-inline: var(--ha-space-4, 16px);
      position: absolute;
      top: 0;
    }

    .toggle .name {
      overflow-wrap: anywhere;
    }

    /* Lighter than the name, so that it reads as an aside, and a little apart from it. */
    .count {
      font-weight: var(--ha-font-weight-normal, 400);
      padding-inline-start: 2px;
    }

    .toggle ha-svg-icon {
      flex: none;
      margin-inline-start: auto;
      transform: rotate(180deg);
    }

    .toggle[aria-expanded="false"] ha-svg-icon {
      transform: none;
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
      position: relative;
    }

    /* A faint line between rows, from the text on, so that each row is clearly its own. */
    li + li:not(.lifted)::before {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      content: "";
      inset-inline: 56px var(--ha-space-4, 16px);
      position: absolute;
      top: 0;
    }

    /*
     * The browser skips rows that are off screen, so that long lists are cheap to lay out
     * and update. A skipped row is as tall as it was last shown, or as an ordinary row.
     */
    li[data-uid] {
      contain-intrinsic-block-size: auto 56px;
      content-visibility: auto;
    }

    /* Nothing in them may be cut off, such as the label above an item that is dragged. */
    li.lifted,
    li.menu-open {
      content-visibility: visible;
    }

    /* Between groups in Move to and Same as. */
    .divider {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      margin-block: var(--ha-space-1, 4px);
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
      /* The lines around what is hovered go, so that its highlight is whole. */
      li:hover::before,
      li:hover + li::before,
      .toggle:hover::before,
      section:has(> h2 .toggle:hover) + section .toggle::before {
        opacity: 0;
      }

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

      .edited-section.draggable:not(.lifted):hover,
      section:not(.target) .toggle:hover,
      summary:hover {
        background: color-mix(in srgb, var(--primary-text-color, currentColor) 8%, transparent);
        border-radius: var(--ha-border-radius-sm, 4px);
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

    /* Apart from the header, and from each other, so that each is clearly its own row. */
    .edit-sections {
      margin-top: var(--ha-space-4, 16px);
    }

    .edit-sections section + section {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }

    /* A drag icon at the end, shown also on touch screens, since that is what it is for. */
    .edited-section {
      align-items: center;
      display: flex;
    }

    .edited-section h2 {
      flex: 1;
    }

    .handle {
      color: var(--secondary-text-color);
      flex: none;
      height: 24px;
      padding-inline-end: var(--ha-space-4, 16px);
      width: 24px;
    }

    /*
     * Its section stays where it would land, outlined, while the heading follows the
     * finger. It keeps its space in the section, so that the spot is as tall as it.
     */
    .edited-section.lifted {
      inset-inline: auto;
      position: relative;
    }

    /*
     * While dragging, only the headings are drop targets, so that all fit on the screen.
     * The other rows are hidden rather than removed, so that they come back as they were.
     */
    .target li:not(.lifted) {
      display: none;
    }

    /* Tall enough to aim at with a finger. */
    .target h2 {
      padding-block: var(--ha-space-3, 12px);
    }

    /* Its button has the space instead, so that all of it can be tapped. */
    .target > h2 {
      padding-block: 0;
    }

    /* So that the row that is dragged can be shown over its heading. */
    section.target {
      position: relative;
    }

    section.target:first-of-type {
      margin-top: var(--space-above-sections, 0px);
    }

    /* Over its own heading, so that it starts out over its own section. */
    li.lifted {
      top: var(--ha-space-2, 8px);
    }

    /*
     * Large to aim at while dragging. All alike, so that nothing moves when another one
     * is aimed at, and the finger stays where it came in.
     */
    .target .toggle {
      min-height: 72px;
    }

    /* What they would mean is not what dragging is about. */
    .target .toggle ha-svg-icon,
    .over .count {
      display: none;
    }

    /*
     * The name of the section it would land in sits on its outline, above the item, so
     * that the item never covers it. Its row keeps its space, so it is as large to aim at.
     */
    .over > h2 {
      position: relative;
      z-index: 2;
    }

    .over .toggle .name {
      background: var(--primary-color, currentColor);
      border-radius: var(--ha-border-radius-sm, 4px);
      color: var(--text-primary-color, #fff);
      font-size: var(--ha-font-size-s, 12px);
      inset-inline-start: var(--ha-space-4, 16px);
      max-width: calc(100% - 2 * var(--ha-space-4, 16px));
      overflow: hidden;
      padding: var(--ha-space-1, 4px) var(--ha-space-2, 8px);
      position: absolute;
      text-overflow: ellipsis;
      top: 0;
      transform: translateY(-50%);
      white-space: nowrap;
    }

    .over,
    .landing {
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

    .text {
      flex: 1;
      min-width: 0;
      padding-block: var(--ha-space-2, 8px);
    }

    .text span {
      display: block;
      padding-block: 0;
    }

    /* At most two lines, so that a long note does not push the list away. */
    .text .note {
      -webkit-box-orient: vertical;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      line-clamp: 2;
      overflow: hidden;
      overflow-wrap: anywhere;
      white-space: pre-line;
    }

    .menu {
      color: var(--secondary-text-color);
      flex: none;
    }

    /* From where the headings start, so that the left edges line up. */
    .check {
      align-items: center;
      align-self: stretch;
      box-sizing: border-box;
      cursor: pointer;
      display: flex;
      flex: none;
      min-height: 56px;
      padding-inline-start: var(--ha-space-4, 16px);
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

    .waits {
      --mdc-icon-size: 20px;
      color: var(--secondary-text-color);
      flex: none;
      height: 20px;
      width: 20px;
    }

    /* Beside the arrow. */
    summary .waits {
      margin-inline: auto var(--ha-space-2, 8px);
    }

    details[open] summary .arrow {
      transform: rotate(180deg);
    }

    details li span {
      color: var(--secondary-text-color);
      text-decoration: line-through;
    }

    /*
     * Apart from the items left to buy, also while closed, so that its headings are not
     * taken for theirs.
     * Tinted with the text colour, which works in light and dark themes alike.
     */
    details {
      background: color-mix(in srgb, var(--primary-text-color, #000) 4%, transparent);
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      margin-top: var(--ha-space-2, 8px);
    }

    details[open] {
      padding-bottom: var(--ha-space-2, 8px);
    }

    /* To the bottom of the card, over its padding, rather than stopping short of it. */
    details:last-child {
      border-radius: 0 0 var(--ha-card-border-radius, 12px)
        var(--ha-card-border-radius, 12px);
      margin-bottom: calc(-1 * var(--ha-space-2, 8px));
    }

    /* Smaller than the headings of the sections above. */
    .checked-off-section h3 {
      font-size: var(--ha-font-size-s, 12px);
    }

    .clear {
      margin-inline: var(--ha-space-2, 8px);
    }

    .add {
      display: flex;
      position: relative;
      padding: var(--ha-space-2, 8px) var(--ha-space-4, 16px);
    }

    ha-input {
      flex-grow: 1;
    }

    /* Over the list, so that it does not move while typing. */
    .offered {
      position: absolute;
      /* Right under the field: above the padding below it, and the space that
         Home Assistant's field keeps below itself. */
      top: calc(100% - 2 * var(--ha-space-2, 8px));
      inset-inline: var(--ha-space-4, 16px);
      z-index: 2;
      display: flex;
      flex-direction: column;
      padding-block: var(--ha-space-1, 4px);
      background: var(--secondary-background-color);
      border-radius: 0 0 var(--ha-border-radius-md, 8px) var(--ha-border-radius-md, 8px);
      box-shadow: var(
        --ha-box-shadow-m,
        0 4px 8px rgba(0, 0, 0, 0.16),
        0 2px 4px rgba(0, 0, 0, 0.12)
      );
    }

    .offered > div {
      display: flex;
      flex-direction: column;
    }

    .offered ha-button::part(base) {
      justify-content: flex-start;
    }

    .offered .chosen {
      background-color: color-mix(in srgb, var(--primary-color) 16%, transparent);
      border-radius: var(--ha-border-radius-sm, 4px);
    }

    .note {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-s, 12px);
      font-weight: var(--ha-font-weight-normal, 400);
    }

    /* Beside the text, and cut off if it is long, so that each stays on one line. */
    .offered .note {
      display: inline-block;
      margin-inline-start: var(--ha-space-1, 4px);
      max-width: 16ch;
      overflow: hidden;
      text-overflow: ellipsis;
      vertical-align: bottom;
      white-space: nowrap;
    }

    .question {
      border: 1px solid var(--divider-color);
      border-radius: var(--ha-border-radius-md, 8px);
      margin: 0 var(--ha-space-4, 16px) var(--ha-space-2, 8px);
      padding: var(--ha-space-2, 8px) var(--ha-space-3, 12px);
    }

    .question li span {
      color: var(--secondary-text-color);
    }

    .pasted li {
      cursor: pointer;
      gap: var(--ha-space-3, 12px);
      min-height: 48px;
      padding-inline-end: 0;
    }

    .pasted li.disabled {
      cursor: default;
    }

    .pasted li + li:not(.lifted)::before {
      inset-inline: 0;
    }

    .pasted li span {
      color: var(--primary-text-color);
      flex-grow: 1;
      min-width: 0;
      overflow-wrap: anywhere;
    }

    .pasted li.skipped span {
      color: var(--secondary-text-color);
    }

    .pasted small {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-s, 12px);
    }

    .pasted li small {
      display: block;
    }

    /* In the Meals view, where there is nothing else to keep them apart from. */
    .pasted.alone {
      border: none;
      margin: 0;
      padding-inline: var(--ha-space-4, 16px);
    }

    /* Within reach also below many lines. */
    .pasted .answers {
      background: var(--ha-card-background, var(--card-background-color, white));
      bottom: 0;
      padding-block: var(--ha-space-2, 8px);
      position: sticky;
    }

    .answers {
      display: flex;
      gap: var(--ha-space-2, 8px);
      justify-content: flex-end;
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
  documentationURL: "https://github.com/jenseo/ha-smart-groceries",
});
