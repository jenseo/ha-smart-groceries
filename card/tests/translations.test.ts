import { expect, test } from "@playwright/test";
import { readdirSync, readFileSync } from "node:fs";

const FOLDER = new URL("../src/translations/", import.meta.url);

const read = (file: string): Record<string, string> =>
  JSON.parse(readFileSync(new URL(file, FOLDER), "utf8"));

/** What is filled in, such as {item}, for each text. */
const placeholders = (texts: Record<string, string>) =>
  Object.fromEntries(
    Object.entries(texts).map(([key, text]) => [
      key,
      (text.match(/\{\w+\}/g) ?? []).sort(),
    ]),
  );

for (const file of readdirSync(FOLDER)) {
  test(`${file} has all texts, with the same things filled in as in English`, () => {
    const texts = read(file);

    expect(placeholders(texts)).toEqual(placeholders(read("en.json")));
    expect(Object.values(texts).filter((text) => !text.trim())).toEqual([]);
  });
}
