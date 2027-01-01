# UMI Tutor Core

A small, offline-first reference engine for guided primary-school learning.
UMI prompts a learner through short steps rather than supplying a complete
homework answer. It is intended as a reusable starting point for educational
software developers and for experiments with transparent tutoring flows.

**Status: initial open-source release, version 0.1.0.** The current core is
deterministic and Russian-language. It is not a language model, a complete
learning application, a grading system, or a child-safety certification.

## What is included

- A pure Python in-memory session engine with no external dependencies.
- Guided question and hint plans for mathematics, Russian language and reading.
- Explicit separation of hints, skipped steps and unverified responses.
- Time-limited sessions, bounded turns and per-scope session capacity.
- A simple detector for likely contact details and links.
- A synthetic example and regression tests.

The engine does **not** make network requests, call any AI model, read textbooks,
store raw learner answers, inspect a photo, or assert correctness of open-ended
answers. The supplied synthetic example contains an original arithmetic prompt.

## Run locally

Requires Python 3.10+; no network, API key or installation is required.

```sh
python -m unittest discover -s tests -v
python -m examples.synthetic_lesson
```

Use the included `TutorEngine` from your own application:

```python
from umi_core import TutorEngine

tutor = TutorEngine()
exercise = {"id": "demo", "subject": "Математика", "topic": "Addition", "grade": 3}
session, error = tutor.create("demo-family", "demo-learner", exercise, 1, "1")
if error:
    raise RuntimeError(error)
result, error = tutor.turn(
    "demo-family", "demo-learner", session["session_id"], "hint"
)
print(result["feedback"])
```

IDs are synthetic in this example. The embedding application must authenticate
users and verify the scope and exercise metadata before calling the engine.
`create()` expects a trusted, validated book/exercise record. The engine is
not an authentication mechanism or a sanitizer of arbitrary metadata.

## Privacy and limitations

Only in-memory session metadata is kept. The regex for likely personal
information is deliberately limited: it cannot detect all names, addresses
or other sensitive information. Do not send real children's personal data.
There is no network server in this package. The embedding application must
handle authorization, input validation, age-appropriate design, logging,
privacy, abuse mitigation and any third-party model integration independently.

This extraction includes no textbook files, images, user database, internal
application configuration, customer or family records, credentials, or
deployment scripts. All examples are invented.

## What could come next

Multilingual question templates, configurable lesson plans, more rigorous
validation, accessibility, educator-reviewed evaluation, and feedback from
other education developers. Real model integration is outside this release.

Please review the source and tests before using or building on it. Licensed under the [MIT License](LICENSE).
