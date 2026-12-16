# Design

Sort the to-do list you already have in the order you walk through a store.

## Decisions

- **Works with existing lists.** We never create our own list or copy items. Removing the integration leaves the list intact.
- **Only sorting and what supports it.** No prices, offers or store lookups.
- **AI is optional** and goes through Home Assistant's AI Task, so any provider works. Without one, sections are learned from the user's corrections.
- **The AI only picks a section from the store's own list.** It never edits, adds or removes items. Anything unknown goes last, under "Other". If the AI fails, the list is left untouched.
- **Corrections always beat the AI.** They are remembered per store and survive restarts and renamed sections. AI answers are remembered too, so each item is normally only asked about once per store.
- **Names are matched through an index** shared by all stores. Cleanup (case, spaces, hyphens, stray question marks) is automatic. Other spellings come from the AI or the user.
- **Never merge on spelling similarity alone.** In Swedish, "mjöl" (flour) and "mjölk" (milk) are closer than "tomat" and "tomater".
- **Sorting may use AI guesses about names. Duplicate handling may not:** only exact matches after cleanup, or pairs the user approved.
- **The user's text is never rewritten.** "grädde 2 x 5 dl" keeps its amount but is recognised as "grädde".
- **Automatic removal of duplicates is off by default.** Count purchase history before removing anything.
- **Code, comments and docs are in English.** English and Swedish translations ship from the start.

## Words we use

| Word | Meaning |
| --- | --- |
| List | The existing Home Assistant to-do list being sorted |
| Store | A shop with its own ordered sections |
| Section | A part of a store, such as Dairy. "Other" is always last |
| Item | One entry on the list, exactly as the user wrote it |
| Product | What an item is, whatever the spelling |
| Alias | A spelling that means a product |
| Correction | A section the user chose for a product in a store |

## Where we test (proposed, not yet agreed)

1. **Actions, in a test Home Assistant with a real local to-do list and a fake AI.** Sort, add, correct a section, link two names. Also after a reload. Catches most behaviour. Misses how good a real AI is.
2. **Setup screens.** Adding and editing a list, stores and sections, including mistakes and recovery. Misses how the screens look.
3. **Name matching on its own.** Many spelling pairs, quickly. Misses whether the rest of the integration uses it correctly.
4. **The card's connection to the integration,** when we get to the card. The card needs its own browser tests and a try on a real phone.

Real AI answers are checked separately with a set of real item names, not in the automatic tests.

## Order of work

Everything up to step 6 works without AI.

1. Sort with known sections, unknown items last
2. Stores and sections in the setup screens
3. Name matching
4. Corrections, remembered per store
5. Adding without duplicates
6. Card: sections, sorting, dragging between sections with "always put it here for this store?", and a "Move to" menu
7. AI for unknown items and spellings, with remembered answers
8. Frequently bought items, counted from history
9. Duplicate cleanup
10. Optional: choose the store from the zone you are in

Later ideas: copy what a store has learned to a new store, and a built-in word list for common groceries.

Before sharing: short videos of sorting a list, dragging an item to teach it, and setting up a store.
