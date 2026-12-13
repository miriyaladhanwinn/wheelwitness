# When an entire wheel is missing

[Inspect the five-wheel comparison](https://miriyaladhanwinn.github.io/wheelwitness/#autobahn-abi) · [Learn how to read a compatibility tag](https://miriyaladhanwinn.github.io/wheelwitness/wheel-tags.html)

[Autobahn issue #1848](https://github.com/crossbario/autobahn-python/issues/1848) describes a wheel-only installation pipeline that could not find the Linux ARM64 CPython 3.12 build for 25.12.2. The [upstream change](https://github.com/crossbario/autobahn-python/pull/1861) expanded the release matrix.

We inspected the **21 manylinux AArch64 wheels** published for the five versions below. This is a scoped replay of public artifacts. It does not cover every platform, emulate pip or establish that Autobahn uses WheelWitness.

## Reproduce

```sh
python -m pip install .
python demo/replay.py --case autobahn --download-to arm-wheels
```

The script verifies the [pinned files](wheels.lock.json) and checks the CLI's JSON decisions. The two required standard CPython tags are `cp312-cp312-manylinux_2_28_aarch64` and `cp314-cp314-manylinux_2_28_aarch64`.

| PyPI release | Wheels inspected | CPython 3.12 | Standard CPython 3.14 | Free-threaded 3.14 |
|---|---:|---|---|---|
| [25.12.1](https://pypi.org/project/autobahn/25.12.1/#files) | 3 | absent | absent | absent |
| [25.12.2](https://pypi.org/project/autobahn/25.12.2/#files) | 3 | absent | absent | absent |
| [26.6.1](https://pypi.org/project/autobahn/26.6.1/#files) | 5 | present | absent | present |
| [26.6.2](https://pypi.org/project/autobahn/26.6.2/#files) | 5 | present | absent | present |
| [26.7.1](https://pypi.org/project/autobahn/26.7.1/#files) | 5 | present | present | absent |

All three coverage columns refer to exact `manylinux_2_28_aarch64` tags. The [free-threaded ABI](https://docs.python.org/3.14/howto/free-threading-extensions.html#building-extensions-for-the-free-threaded-build) uses `cp314t`. Counting files alone misses the difference between the last two rows.

## Check a specific release

```sh
wheelwitness --matrix arm-wheels/autobahn/25.12.2 arm-wheels/autobahn/26.6.1 \
  --require-tag cp312-cp312-manylinux_2_28_aarch64 \
  --require-tag cp314-cp314-manylinux_2_28_aarch64 --quiet
```

```text
FAIL required-tag-missing cp314-cp314-manylinux_2_28_aarch64: no candidate wheel advertises this required tag
WheelWitness: FAIL (1 blocking)
```

Change only the candidate to `26.7.1`. The same two requirements now pass, with no tag loss relative to `25.12.2`. Change the baseline to `26.6.2` as well, and WheelWitness reports two removed `cp314t` tags for manylinux 2.24 and 2.28. Both findings refer to one compressed wheel.

The `25.12.1` to `25.12.2` comparison also reports four other tag losses on the CPython 3.11 and 3.13 wheels. The explicit requirements isolate the two gaps that predated that comparison. We check the specific rules and tag subjects as well as the exit codes.

If a change is intentional, review the [exact waiver policy](../docs/matrix.md#json-and-exact-waivers) and keep running real installation tests.
