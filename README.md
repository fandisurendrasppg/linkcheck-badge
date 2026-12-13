# linkcheck-badge

Check that a list of URLs is up, and keep a shields-style status badge for
each one in the repo.

`check.py` reads `links.json`, GETs every URL with a short timeout, and
writes `badges/<name>.svg` — green **up** or red **down**, with the
last-checked date in the label. Python stdlib only, no dependencies.

## Why committed badges?

Badge services render at view time: if the service is slow or dead, your
README looks broken. Here the badge is a plain SVG file in the repo, so
GitHub renders it like any other image, nothing extra has to stay running,
and `git log badges/` gives you a rough history of when things went down.

## Usage

    python check.py [links.json] [--out badges] [--timeout 10] [--proxy]

`links.json` is a list of entries:

```json
[
  {"name": "python-org", "url": "https://www.python.org/", "expected_status": 200}
]
```

A link counts as up when the response status matches `expected_status`
(default `200`). Timeouts, DNS failures and refused connections count as
down. The exit code is `0` when everything is up and `1` otherwise, which
makes it usable on its own in CI.

Drop the badges straight into a README:

```markdown
![python.org](badges/python-org.svg)
```

## Proxying through freeproxy.dev

Some sites block datacenter and CI-runner IP ranges, so a perfectly healthy
site shows up as down when you check it from a runner. `--proxy` routes
every request through [freeproxy.dev](https://freeproxy.dev), a free,
no-signup forwarding proxy — requests go to
`https://freeproxy.dev/p?url=<target>` and the upstream status code comes
back with the response. The proxy follows up to five redirects and times out
after 20s server-side, so keep `--timeout` at or below that when using it.

freeproxy.dev [logs proxied traffic](https://freeproxy.dev/logging), so
don't use `--proxy` against endpoints that need auth or cookies.

## Tests

Stdlib `unittest`, HTTP fully mocked, nothing hits the network:

    python -m unittest discover -s tests

## GitHub Action

`.github/workflows/check.yml` runs the checker once a day, commits any
changed badges back to the repo and pushes, so the badges in the README are
never more than a day old. The badge commit step runs even when a link is
down — that's the point — and a red run shows up in the Actions tab as the
alert. It also runs the test suite first so a broken checker doesn't get
committed as "down" badges.

`workflow_dispatch` is enabled if you want to trigger a run by hand.

## Canary

The example `links.json` includes <https://httpresponder.com/anything>, a
free request-echo endpoint that always answers `200`. If that badge goes red,
the problem is the checker or the runner, not the site it's pointing at.
