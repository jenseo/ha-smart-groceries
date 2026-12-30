/** The parts of Home Assistant that the card uses. */

export interface Connection {
  readonly connected: boolean;
  addEventListener(type: "ready", listener: () => void): void;
  removeEventListener(type: "ready", listener: () => void): void;
  subscribeMessage<T>(
    callback: (message: T) => void,
    message: { type: string; [key: string]: unknown },
    options?: { resubscribe?: boolean },
  ): Promise<() => Promise<void>>;
}

export interface HomeAssistant {
  language: string;
  user?: { is_admin: boolean };
  connection: Connection;
  states: Record<
    string,
    { state: string; attributes: { supported_features?: number } } | undefined
  >;
  loadBackendTranslation(
    category: string,
    integration: string,
  ): Promise<(key: string, values?: Record<string, string>) => string>;
  callWS<T>(message: { type: string; [key: string]: unknown }): Promise<T>;
  callService(
    domain: string,
    service: string,
    data?: object,
    target?: { entity_id: string },
    notifyOnError?: boolean,
  ): Promise<unknown>;
}

/** From TodoListEntityFeature in Home Assistant. */
export const CAN_CREATE_ITEMS = 1;
export const CAN_DELETE_ITEMS = 2;
export const CAN_UPDATE_ITEMS = 4;
export const CAN_SET_NOTES = 64;

/** What callWS throws. Without a message if the connection was lost. */
export interface HomeAssistantError {
  message?: string;
  translation_domain?: string;
  translation_key?: string;
  translation_placeholders?: Record<string, string>;
}

/**
 * Whether the connection was lost before there was an answer, so that nobody knows
 * whether it worked. Home Assistant uses a number for this, and text for all else.
 */
export const isConnectionLost = (error: unknown): boolean =>
  (error as { error?: { code?: unknown } } | undefined)?.error?.code === 3;

/** A short message at the bottom of the screen. */
export interface Notification {
  /** Replaces an earlier one with the same id. */
  id?: string;
  message: string;
  /** In milliseconds. */
  duration?: number;
  action?: { text: string; action: () => void };
}

interface CardHelpers {
  createCardElement(config: { type: string; entity: string }): HTMLElement;
  showConfirmationDialog(
    element: HTMLElement,
    dialog: {
      title: string;
      text: string;
      confirmText: string;
      dismissText: string;
      destructive: boolean;
    },
  ): Promise<boolean>;
  /** What the user typed, or null if they cancelled. */
  showPromptDialog(
    element: HTMLElement,
    dialog: {
      title: string;
      inputLabel: string;
      defaultValue?: string;
      /** A field for several lines, which grows with what is typed. */
      multiline?: boolean;
      textBelowInput?: HTMLElement;
      confirmText: string;
      dismissText: string;
    },
  ): Promise<string | null>;
}

declare global {
  interface Window {
    /** Available on all dashboards. */
    loadCardHelpers(): Promise<CardHelpers>;
    /** What is in the card picker, besides Home Assistant's own cards. */
    customCards?: object[];
  }
}
