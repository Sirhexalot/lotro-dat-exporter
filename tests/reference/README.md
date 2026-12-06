# The four jar files (only for the reference test)

The exporter is Python. Nothing in `exporters/` or `llb/` needs
Java, a JDK or these jars.

They exist for one optional test: `tests/test_dat_properties.py` compiles
`tests/reference/DatSourceReader.java`, reads ten records with the original
decoder and compares them byte for byte with the Python output. That is how a
change in the client format gets proven instead of guessed. Without the jars the
test skips itself.

The decoder is Damien Morcellet's `delta-*` library. It is Apache 2.0 and part of
the LOTRO Companion distribution, but it is **not** bundled here.

Tested versions:

| Jar | Version | SHA-256 |
|---|---|---|
| `delta-lotro-dat-utils` | 11.13 | `bbb5ea58987e4fcd4bca612fbe7ecd1f39ab7cb88818a401b9feb15c862d49f2` |
| `delta-common` | 1.19 | `60b3b43c6781893a20a0b2e150dc4caa0062554fec7a0630dfb42b5ff3222774` |
| `delta-json` | 1.1.2 | `f624da1141c040b86a9f20a7bd3966ca3c0a74ee91a8726a168fff33de3410ef` |
| `slf4j-api` | 2.0.16 | `a12578dde1ba00bd9b816d388a0b879928d00bab3c83c240f7013bf4196c579a` |

The test looks for them in
`~/Applications/LOTRO-Companion-Test/LotRO Companion/app/lib`; point it at another
folder by editing the `libraries` path in the test. A JDK with `javac` is needed
for that one test, and nothing else.

## Where to get them

1. **From an existing LOTRO Companion installation** — the jars sit next to the
   application (`app/lib/`). This is the quickest route and what was tested.
2. **From the Companion releases** — the published distribution contains the
   same jars and its `doc/LICENSE.txt` (Apache 2.0) plus `doc/NOTICE.txt`, which
   attributes `delta-*.jar` to Damien Morcellet.
3. **From the author** — `github.com/dmorcellet` and `github.com/LotroCompanion`.

`slf4j-api` is MIT (QOS.ch); the other three are Damien's own work under the
Apache 2.0 of the Companion distribution.

## What is *not* needed

- `delta-lotro-core`, `delta-lotro-memory`, `delta-lotro-maps`: not used.
- `logback`, `jfreechart`: not used.
- The Companion application jar itself: not used.

## Licence note

If you redistribute these jars together with this tool, ship the Apache 2.0
`LICENSE` and the `NOTICE` of the Companion distribution alongside them. The
checksums above identify the tested build; a different version may change the
decoded properties.
