# Security Policy

## Supported versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

The CLI reads local wheel metadata without importing, installing, extracting or
running the wheels it checks. A defect in how WheelWitness parses or reports
a wheel can be a security problem. The optional replay and PyPI trial helpers
make network requests for public inputs. The Action installs the checker.
Its optional `pypi-baseline` input also requests a public release from PyPI.
Use local baselines for private distributions. Treat job summaries and
copied trial links as public. The browser downloads its runtime
and processes selected files on the device. See the [browser privacy
notes](https://miriyaladhanwinn.github.io/wheelwitness/about.html).

Configuration files are opt-in. For a release gate, review changes to
`[tool.wheelwitness]` and any waivers with the same care as changes to the
build job. Use a policy from a trusted revision when evaluating proposed
changes. The configuration cannot select downloads, run commands, set
report-only mode or specify output paths.

## Reporting a vulnerability

Keep suspected vulnerabilities out of public issues. Choose either private channel.

- Use [GitHub’s private reporting form](https://github.com/miriyaladhanwinn/wheelwitness/security/advisories/new).
- Email miriyaladhanwinn@gmail.com with "WheelWitness security" in the
  subject line and a minimal reproducing wheel pair or input if you can
  provide one.

Include the WheelWitness version, Python or browser version and steps to
reproduce. Use synthetic inputs and remove secrets and private package data.
The maintainer reviews reports. There is no paid bounty programme. Confirmed
reports receive a fix and changelog entry. Reporters may decline credit.
