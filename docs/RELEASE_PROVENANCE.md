# Release archive provenance

The `v0.1.0` tag points to
[`b1ebb68a50d7aaddbd1527c485528e57293b53cb`](https://github.com/Aneesh495/caissa/commit/b1ebb68a50d7aaddbd1527c485528e57293b53cb).
The [distribution build](https://github.com/Aneesh495/caissa/actions/runs/42302067833)
ran on
[`70d3738a51153554a74984779b5e4b2bbb13cd5d`](https://github.com/Aneesh495/caissa/commit/70d3738a51153554a74984779b5e4b2bbb13cd5d);
both platform jobs wrote their exact build revision to `SOURCE_COMMIT` and
passed the extracted distribution smoke test. The Linux release archive's
own marker was independently checked in [issue #14](https://github.com/Aneesh495/caissa/issues/14).
The [two-commit comparison](https://github.com/Aneesh495/caissa/compare/70d3738a51153554a74984779b5e4b2bbb13cd5d...b1ebb68a50d7aaddbd1527c485528e57293b53cb)
contains documentation and a strength-profile test, not engine source.
The strength evidence has its own [rated engine source and replay instructions](RELEASE_STRENGTH.md).

## Verify an independently downloaded distribution

Using the trusted asset digest as published by GitHub, run from a current
source checkout (Python 3.12):

```sh
python tools/verify_release_source.py caissa-0.1.0-linux-x86_64.tar.gz \
  --expected-commit 70d3738a51153554a74984779b5e4b2bbb13cd5d \
  --expected-sha256 74778ee1473e7823b4bfb254676998f6dfeb7bdbd539763416091aa5154eb229
python tools/verify_release_source.py caissa-0.1.0-macos-arm64.tar.gz \
  --expected-commit 70d3738a51153554a74984779b5e4b2bbb13cd5d \
  --expected-sha256 0578100bd05d647afb72d18bed51b70a910042cc8a5d52698a9c23ba621a89b8
```

The second command checks the actual downloaded macOS archive; the build
workflow establishes the build's revision but is not a new independent
download check. The verifier reads the source marker without extracting
the archive or executing the binary; the optional digest binds the whole
archive to the supplied trusted checksum. For subsequent releases, record
each exact build revision and checksum before publication and verify the
freshly downloaded assets against both. Existing tags and assets are not
moved or replaced.
