# Contributing

Run from the root with Python 3.10+:

```sh
python -m pip install .
python -m unittest discover -s tests -v
```

For a new rule, include: the packaging field it observes, a minimal baseline/candidate pair, a rationale for failure vs. review warning, and a test that asserts the exact diagnostic. Add tests for retained and intentionally changed contracts. Do not execute code from compared artifacts or allow fixtures to silently contact a package index. Use fake package names and endpoints in fixtures instead of real credentials or private metadata.

If reporting an issue, share the Python version and a minimal pair of synthetic wheels. Package URLs and entry points can be sensitive. Avoid posting private artifacts in public issues.

## Troubleshooting exit code 2

- **Different distribution:** Compare two builds of the same package, not a renamed distribution or a wheel selected from another project's artifacts.
- **No overlapping wheel tag:** Use the baseline and candidate for the same Python, ABI, and platform variant. In a release matrix, compare each corresponding pair separately instead of comparing across platforms.
