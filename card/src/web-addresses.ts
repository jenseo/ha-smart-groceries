import { html, render } from "lit";

/**
 * A web address, up to a bracket that was opened before it, as in Markdown or when it is
 * in parentheses. Brackets of its own are kept.
 */
const WEB_ADDRESS =
  /https?:\/\/(?:[^\s<>"“”()[\]]|\([^\s<>"“”()[\]]*\)|\[[^\s<>"“”()[\]]*\])+/gi;

/** The web addresses in a text, each once, without the punctuation after them. */
function webAddressesIn(text: string): string[] {
  const found = (text.match(WEB_ADDRESS) ?? []).map((address) =>
    address.replace(/[.,;:!?'’*]+$/, ""),
  );
  return [...new Set(found)].filter((address) => URL.canParse(address));
}

/**
 * The web addresses in a text as links, or nothing if it has none. An element, since
 * Home Assistant shows it in its own dialog, with its own version of Lit.
 */
export function webAddressesToFollow(text: string): HTMLElement | undefined {
  const addresses = webAddressesIn(text);
  if (!addresses.length) return undefined;
  const element = document.createElement("div");
  render(
    addresses.map(
      (address) => html`<div
        style="overflow-wrap: anywhere; padding-block: var(--ha-space-2, 8px)"
      >
        <a href=${address} target="_blank" rel="noreferrer">${address}</a>
      </div>`,
    ),
    element,
  );
  return element;
}
