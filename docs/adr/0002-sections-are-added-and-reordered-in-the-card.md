# Sections are added and reordered in the card

At first, stores and their sections were only edited in the setup screens, which only administrators can open. But a missing or misplaced section is noticed in the store, with the card open, and then it usually waited until someone remembered at home. So anyone who may change the list shown can add a section and reorder the sections from the card, the same people who may move an item there. Moving an item already teaches the store for all lists, so changing its sections fits.

Only adding and reordering are in the card. Removing a section forgets everything placed in it, so it stays in the setup screens with the administrators. Undo right after adding a section is the exception, since nothing else has been learned for it yet. Renaming is left out for now.

Each change is saved at once, as moving an item is, and every open card follows. A section is moved to before another one by its id rather than to a place, so that a section someone else just added is not lost. The card saves the store as the setup screens do. If both change a store at the same time, the last save wins, which is fine for a household.

## Considered options

- **Only in the setup screens.** Keeps stores with the administrators, but the fix waits until someone is at home and remembers it.
- **Saving all changes when pressing Done.** One save, with a Cancel, but other cards would not follow until then, and a page that is closed would lose the changes.
