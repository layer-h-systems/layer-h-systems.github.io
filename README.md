# Layer-H Systems website

A dependency-free static engineering and research website for Layer-H Systems. It presents the existing Epistemic Core and Runtime foundation, a scoped recorded offline Developer Core prototype, planned product milestones, modular engineering directions, historical results from bounded offline scopes, and qualified provider-reported engineering telemetry. Results are explicitly scoped and do not imply general production readiness, full-repository coverage, or causal customer savings. The Engineering Efficiency section links to its public technical report.

## Preview locally

From this directory, run:

```sh
python3 -m http.server 4173 --bind 127.0.0.1
```

Open <http://127.0.0.1:4173/> in a browser. Stop the server with `Ctrl+C`.

## Smoke test

Run from this directory:

```sh
python3 -B tests/smoke_test.py
```

The test starts a temporary loopback-only HTTP server and checks the page, local stylesheet and favicon, release metadata, section anchors, internal links, semantic landmarks, heading order, keyboard focus, reduced-motion support, minimum secondary-text contrast, scoped technical evidence, recorded demonstration outcomes, and claim qualifications, readable type rules, responsive breakpoints, and absence of scripts or remote assets. No package installation is required.
