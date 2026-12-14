# EyeDentify3D: check three required model files before release

[Issue #45](https://github.com/EveCharbie/EyeDentify3d/issues/45) reports that the published 1.0.8 package is missing model files. An archive-only replay found all three in 1.0.7 and none in 1.0.8. WheelWitness's default comparison warned without blocking; explicitly requiring the paths made it report all three as failures (exit 1). This was our replay, not a maintainer trial. It does not verify animation, dependencies, or conda packages.

## Reproduce with public wheels

Download the original pure-Python wheels from [1.0.7](https://pypi.org/project/eyedentify3d/1.0.7/#files) and [1.0.8](https://pypi.org/project/eyedentify3d/1.0.8/#files). Keep their filenames and verify their SHA-256 hashes before comparing:

```text
c8853c8bcea57d97745942c993f13e490f40b96a3d2c7ddbcc17d8907d9088a1  eyedentify3d-1.0.7-py3-none-any.whl
a0dcf5acae52b7531547688b71010c1a29b30eb448999ac9196b472f05927680  eyedentify3d-1.0.8-py3-none-any.whl
```

```sh
python -m pip install wheelwitness==0.1.4
wheelwitness eyedentify3d-1.0.7-py3-none-any.whl eyedentify3d-1.0.8-py3-none-any.whl \
  --require-path eyedentify3d/model/head_model.bioMod \
  --require-path eyedentify3d/model/jaw_s.vtp \
  --require-path eyedentify3d/model/skull_s.vtp
```

## Try one candidate build without blocking release

In a separate manual CI job with read-only repository permissions, stage the verified 1.0.7 baseline and your own matching candidate wheel. In this step, replace the candidate filename with your actual build. It audits archives without installing either one.

```yaml
- name: Check required EyeDentify3D model files
  uses: miriyaladhanwinn/wheelwitness@v0.1.4
  with:
    baseline: dist/eyedentify3d-1.0.7-py3-none-any.whl
    candidate: dist/eyedentify3d-1.0.9-py3-none-any.whl
    report-only: "true"
    required-paths: |
      eyedentify3d/model/head_model.bioMod
      eyedentify3d/model/jaw_s.vtp
      eyedentify3d/model/skull_s.vtp
```

Check the job summary even if CI is green. This does not replace an installed-wheel animation smoke test. If you try it, a link to your run or a short note about what happened is enough; no need to send unpublished artifacts.
