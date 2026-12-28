/** How alike two products have to be written to be a likely match, from 0 to 1. */
const LOOKS_ALIKE = 0.5;

/** Few, so that they are quick to look through. */
const MOST_ALIKE = 3;

/** Each two letters after each other in a text, with how many times they are there. */
function pairsIn(text: string): Map<string, number> {
  const letters = [...text];
  const pairs = new Map<string, number>();
  for (let index = 1; index < letters.length; index++) {
    const pair = letters[index - 1] + letters[index];
    pairs.set(pair, (pairs.get(pair) ?? 0) + 1);
  }
  return pairs;
}

const count = (pairs: Map<string, number>) =>
  [...pairs.values()].reduce((sum, times) => sum + times, 0);

/** How many of the letter pairs in two texts are in both, from 0 to 1. */
function likeness(a: Map<string, number>, b: Map<string, number>): number {
  let shared = 0;
  for (const [pair, times] of a) shared += Math.min(times, b.get(pair) ?? 0);
  return (2 * shared) / (count(a) + count(b) || 1);
}

/**
 * Those that are written most like a text, the most alike first. Only a hint about where
 * to look, since products can look alike without being the same, such as milk and silk.
 */
export function mostAlike<T>(text: string, all: T[], textOf: (one: T) => string): T[] {
  const pairs = pairsIn(text);
  return all
    .map((one) => ({ one, alike: likeness(pairs, pairsIn(textOf(one))) }))
    .filter(({ alike }) => alike >= LOOKS_ALIKE)
    .sort((a, b) => b.alike - a.alike)
    .slice(0, MOST_ALIKE)
    .map(({ one }) => one);
}
