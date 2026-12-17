# Contribution guidelines

Contributing to this project should be as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features

## Github is used for everything

Github is used to host code, to track issues and feature requests, as well as accept pull requests.

Pull requests are the best way to propose changes to the codebase.

1. Fork the repo and create your branch from `main`.
2. If you've changed something, update the documentation.
3. Make sure your code lints (using `scripts/lint`).
4. Test you contribution.
5. Issue that pull request!

## Any contributions you make will be under the MIT Software License

In short, when you submit code changes, your submissions are understood to be under the same [MIT License](http://choosealicense.com/licenses/mit/) that covers the project. Feel free to contact the maintainers if that's a concern.

## Report bugs using Github's [issues](../../issues)

GitHub issues are used to track public bugs.
Report a bug by [opening a new issue](../../issues/new/choose); it's that easy!

## Write bug reports with detail, background, and sample code

**Great Bug Reports** tend to have:

- A quick summary and/or background
- Steps to reproduce
  - Be specific!
  - Give sample code if you can.
- What you expected would happen
- What actually happens
- Notes (possibly including why you think this might be happening, or stuff you tried that didn't work)

People *love* thorough bug reports. I'm not even kidding.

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

See [the design document](docs/design.md) for decisions and the order of work.

## Home Assistant versions

The tests run on the oldest Home Assistant that Smart Groceries supports, the `homeassistant` version in [`hacs.json`](./hacs.json). Each day, and for each pull request, they also run on the newest release and beta, when those are newer. A failure there means a new Home Assistant breaks something before users get it.

The minimum only changes by hand, never by Renovate. To raise it, change `hacs.json` and `pytest-homeassistant` in `requirements_dev.txt` to the new version. Then update the pins below them with what `scripts/home_assistant_test_requirements.py` prints for that version. The tests fail if the installed Home Assistant is not the one in `hacs.json`.

## License

By contributing, you agree that your contributions will be licensed under its MIT License.
