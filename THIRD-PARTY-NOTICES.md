# Third-party notices

## Council (MIT)

`scripts/council_core.py` vendors verbatim functions from Council
(https://github.com/chaseai-yt/council), `skills/council/scripts/runner.py`
at commit `e254e9cb8c26b9974e1a835d37f5a91e75939c36`: `digest`, `git`,
`snapshot`, `validate_review`, `check_approval`, `previous_record`,
`REVIEW_SCHEMA`, `SEVERITIES`. `scripts/gate.py` and `scripts/oc_review.py`
adapt the snapshot/approval/validation mechanisms; the blind-brief pattern in
the protocol follows Council's `challenge.py`.

Council is licensed under the MIT License:

```
MIT License

Copyright (c) 2026 Chase AI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## OpenCode Ensemble

The team engine is the unmodified npm package
`@hueyexe/opencode-ensemble@0.23.0` (MIT), installed separately; no code from
it is vendored here.
