# Layer-H Systems website

A dependency-free static landing page for Layer-H Developer Core. The page describes intended product objectives and clearly distinguishes them from current availability and optional research.

## Preview locally

From this directory, run:

```sh
python3 -m http.server 4173 --bind 127.0.0.1
```

Open <http://127.0.0.1:4173/> in a browser. Stop the server with `Ctrl+C`.

## Smoke test

Run from this directory:

```sh
python3 tests/smoke_test.py
```

The test starts a temporary loopback-only HTTP server and checks the page, local stylesheet and favicon, release metadata, section anchors, internal links, semantic landmarks, heading order, keyboard focus and reduced-motion hooks, and absence of scripts or remote assets. No package installation is required.
