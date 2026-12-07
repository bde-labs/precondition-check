# precondition-check

Report the RFC 9110 status for one saved conditional request, and lint an unsafe write.

![Checks](https://github.com/bde-labs/precondition-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-blue) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/precondition-check precondition-check evaluate samples/clean-match.txt
pipx install git+https://github.com/bde-labs/precondition-check
python3 -B -m precondition_check evaluate samples/clean-match.txt
```

```sh
python3 -B -m precondition_check evaluate samples/clean-match.txt
```

```text
preferred: 200
section: 13.2.2-6
```

## What it checks

Evaluate a saved exchange, compare two entity tags, or lint a write guard.

RFC 9110 section 13.1.1 and section 13.1.4 MAY answer a false If-Match or If-Unmodified-Since with a 2xx status when the change is already applied. This tool still prefers 412. On POST, PUT, PATCH, or DELETE, observed 200 through 299 is allowed, class already-applied, exit 0. RFC 9110 section 13.1.3 SHOULD answer a false If-Modified-Since with 304. On GET or HEAD, observed 200 is allowed, class bandwidth, exit 0. The tool does not call those results deviates.


| shape | result | mistake | rfc |
|---|---|---|---|
| `W/"1"` against `W/"1"` | strong no-match, weak match | Treating a weak tag as a strong match. | RFC 9110 §8.8.3.2 Table 3 |
| `W/"1"` against `W/"2"` | both no-match | Matching every weak tag to every other weak tag. | RFC 9110 §8.8.3.2 Table 3 |
| `W/"1"` against `"1"` | strong no-match, weak match | Requiring both tags to carry `W/` or neither. | RFC 9110 §8.8.3.2 Table 3 |
| `"1"` against `"1"` | both match | Stripping quotes from one side only. | RFC 9110 §8.8.3.2 Table 3 |
| `If-Match: W/"abc"` against `"abc"` | 412, section `13.2.2-1` | Weak comparison on `If-Match`. | RFC 9110 §13.1.1 and §8.8.3.2 |
| `If-None-Match: W/"abc"` against `"abc"` on GET | 304, section `13.2.2-3` | Strong comparison on `If-None-Match`. | RFC 9110 §13.1.2 and §8.8.3.2 |
| `If-Match` list with a tab before the comma | 200 | Failing to treat tab as optional whitespace. | RFC 9110 §5.6.1 and §13.1.1 |
| `If-Match: "abc", *` | `list-bad`, no status | Treating `*` as a member that matches anything. | RFC 9110 §13.1.1 |
| `If-None-Match: *` when the resource exists, GET | 304 | Stripping space, `W`, and slash leaves `*`, which is not equal to a quoted tag, missing the required 304. | RFC 9110 §13.1.2 |
| `If-None-Match` with a tab between `"zzz"` and `"abc"` | 304 | The tab hides the matching member. | RFC 9110 §5.6.1 and §13.1.2 |
| `If-None-Match: "abc"` against stored `W/"abc"` | 304 | The stored weak tag is left unchanged, so the strong tag does not equal it. | RFC 9110 §13.1.2 and §8.8.3.2 |
| `""` against `""` | both match | Rejecting an empty quoted tag. | RFC 9110 §8.8.3 |
| `If-Match: "a,b"` against `"a,b"` | 200 | Splitting on a comma inside the quotes. | RFC 9110 §8.8.3 and §5.6.1 |
| `If-Match: w/"abc"` | `list-bad` | Folding the case of `W/`. | RFC 9110 §8.8.3 |

A reader that splits on comma and strips the characters space, W, and slash from each end misses the required 304 for star, misses a match when a tab sits between members, and misses a weak stored tag. Measured on Python 3.12.3 on 2026-12-07.

## Scope and non-goals

Input is one saved conditional request. Range evaluation, cache freshness, and network requests are outside the scope.

## Contributing

Issues, fixtures, and pull requests are welcome.

Report bugs or request checks at https://github.com/bde-labs/precondition-check/issues. Ask questions and share fixtures at https://github.com/bde-labs/precondition-check/discussions.
