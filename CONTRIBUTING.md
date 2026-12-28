# Contributing

Bug reports, questions, ideas and fixes are all welcome, in
[GitHub issues](../../issues) and pull requests.

## Pull requests

1. Fork the repository and branch from `main`.
2. Update the documentation if your change affects it.
3. Run `scripts/lint`, which formats and checks the code with ruff.
4. Run the tests, see below.
5. Open the pull request.

## Bug reports and ideas

[Open an issue](../../issues/new/choose) and choose a form. Each form asks for
what is needed to look into it, such as the versions and where your to-do list
comes from.

## Translations

Smart Groceries is in English, Dutch, French, German, Italian, Polish, Spanish and
Swedish. If a text is wrong or sounds odd in your language, open an issue or a pull request. Another language is welcome
in the same way, also as an issue with the texts if you would rather not touch the
code.

The texts are in JSON files, one for each language and named by its code, such as
`sv.json`. For a new language, copy `en.json` in each of these folders. Only change
what is after the colons, and keep names in braces, such as `{item}`, as they are.

- `custom_components/smart_groceries/translations` has the setup screens, messages
  and the sections a new store starts with.
- `custom_components/smart_groceries/common_products_data` has the names of common
  products: singular, plural and other spellings that people use. If words change
  after an amount, as in Polish "pomidory" but "1 kg pomidorów", add those forms too. Capitals, spaces
  and hyphens do not matter, so they need no spellings of their own.
- `card/src/translations` has the card's texts.

Then add the language to `LANGUAGES` in `custom_components/smart_groceries/sections.py`
and in `card/src/texts.ts`.

Units, such as "bottles" and "burkar", are in `UNITS` in
`custom_components/smart_groceries/products.py`, so that the amount in "3 burkar
tomater" is recognised. They count in all languages at once. Put those that can also
be the start of a product's name, as in "can opener", in `UNITS_THAT_START_NAMES`.
If they only start names in other languages, as "tube" does in "tube socks" but not in
German, also add them to `UNITS_IN_ONE_LANGUAGE`. They then count when Home Assistant
is in your language.

Add example items in your language to `tests/test_products.py`: some with an amount,
such as "3 burkar tomater", and some that only look like it, such as "1 can opener".
When in doubt, leave a unit out. A missed amount only means that a product may have
to be placed once more or that a duplicate stays, but a wrong one can make two
different products count as the same.

If small words can come between the unit and the product, such as "of" in "2 cans of
tomatoes", add them to `LINKING_WORDS` in the same file.

If the alphabet has letters of its own, as Swedish has å, ä and ö after z, and
Spanish has ñ after n, add them to `LETTERS_AFTER` in
`custom_components/smart_groceries/alphabet.py`, so that items are sorted as in a
dictionary.

## Development

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

```shell
uv venv --python 3.14
uv pip install -r requirements_dev.txt
.venv/bin/pytest
```

The card is in `card` and requires [Node.js](https://nodejs.org/). It is built for
each release, so build it yourself to try it from the source code.

```shell
cd card
npm ci
npx playwright install chromium webkit
npm test
```

`npm test` also builds the card. `npm run build` only builds it.

### A Home Assistant to try changes in

`scripts/develop` starts a Home Assistant that loads the integration from this
folder, with its settings in `config`. The first time, set it up with a login,
a to-do list with made-up items, three stores and a dashboard with the card,
also in a [Bubble Card](https://github.com/Clooos/Bubble-Card) pop-up:

```shell
scripts/develop          # keep it running
cd card && npm run watch # in another terminal: rebuilds the card on each save
.venv/bin/python scripts/develop-setup  # once, in a third terminal
```

Then open <http://localhost:8123/smart-groceries>. The login is in
`config/login.txt`. To try suggesting sections, add an AI integration with an
AI Task in Settings > Devices & services, and choose it under Configure in Smart
Groceries. Reload the page after a change to the card, and restart
`scripts/develop` after a change to the Python code. A phone on the same
network can open it at the computer's address, port 8123.

<http://localhost:8123/fresh-lists> shows what a new user gets, in English and
Swedish: a list in a store with the suggested sections, where nothing has been
learned but that the store does not sell two of the items. A few items are not
known, such as those in the other language.
`scripts/develop` makes both lists and their stores again each time it starts, and
changes nothing else. Links between spellings count in all stores, so those you make
are still there.

To start over, stop it and remove everything in `config` except
`configuration.yaml`.

See [the design document](docs/design.md) for decisions and the order of work.

## Home Assistant versions

The tests run on the oldest Home Assistant that Smart Groceries supports, the `homeassistant` version in [`hacs.json`](./hacs.json). Each day, and for each pull request, they also run on the newest release and beta, when those are newer. A failure there means a new Home Assistant breaks something before users get it.

The minimum only changes by hand, never by Renovate. To raise it, change `hacs.json` and `pytest-homeassistant` in `requirements_dev.txt` to the new version. Then update the pins below them with what `scripts/home_assistant_test_requirements.py` prints for that version. If that release runs on a newer Python, also change `python-version` in the workflows, the devcontainer, and `target-version` in `.ruff.toml`. The tests fail if the installed Home Assistant is not the one in `hacs.json`.

## License

Contributions are released under the project's [MIT License](LICENSE).
