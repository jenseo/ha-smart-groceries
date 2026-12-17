# Smart Groceries for Home Assistant

Sort the shopping list you already have in Home Assistant in the order you walk
through the store.

> [!WARNING]
> In early development. Nothing below works yet, and it is not ready to install.
> This describes what we are building.

## The idea

Choose your store, tap sort, and your list follows your route through the shop.

- **Keeps your list.** Works with your existing Home Assistant to-do list.
  Remove the integration and your list is still there.
- **One order per store.** You decide which sections a store has and in which
  order you pass them.
- **Learns from you.** Drag an item to the right section and it is remembered for
  that store.
- **Understands spellings.** "Tomato" and "tomatoes" can count as the same item.
- **English and Swedish** from the start.

## Do I need AI?

No. AI is optional and only saves you some work in the beginning.

Without AI, new items start under "Other". Move an item to the right section
once, and it is sorted automatically in that store from then on.

| | Without AI | With AI |
| --- | --- | --- |
| Items you have placed before | Sorted automatically | Sorted automatically |
| New items | You place them once | AI suggests a section |
| Capitals, spaces, hyphens and amounts | Handled | Handled |
| Different spellings, such as tomato and tomatoes | You link them once | AI recognises those that look alike, for sorting |

With AI, you use any provider you have connected to Home Assistant through
[AI Task](https://www.home-assistant.io/integrations/ai_task/), such as Anthropic,
OpenAI, Google or a local Ollama. To turn it on:

1. Add the provider's integration in Home Assistant, and an AI Task to it.
2. Open Smart Groceries, choose **Configure**, and choose that AI Task.

The AI is only asked when someone presses **Suggest sections** in the card, or
uses the `smart_groceries.suggest_sections` action. The button is only shown
while the list has products that the store does not know and that the AI has not
been asked about. The answers are remembered, so each product is normally only
asked about once per store.

What is sent to the provider: the store's name, its sections, and the text of
the items with those products. The AI only chooses among the store's sections. It never
changes your list, and your own choices always win over the AI's.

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
a to-do list with made-up items, two stores and a dashboard with the card:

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

To start over, stop it and remove everything in `config` except
`configuration.yaml`.

To publish a release, set the version in `manifest.json` on `main` and push a
tag with the same version, without a "v":

```shell
git tag 0.5.0
git push origin 0.5.0
```

The release workflow builds the card, zips the integration and publishes the
release with the zip already attached. Do not create the release on GitHub
yourself, since it would be offered before the zip is there.

See [the design document](docs/design.md) for decisions and the order of work.

## Credits

Started from
[integration_blueprint](https://github.com/ludeeus/integration_blueprint) (MIT).
