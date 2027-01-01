# Security and privacy notes

- The engine is a local, deterministic library, not a network service.
- Scope labels must originate with a trusted, authenticated application; they
  are not credentials. The caller must enforce access control.
- Sessions expire and have limited turns and capacity. These are not a complete
  defense against abuse.
- The contact-detail regexp is a best-effort detector, not comprehensive
  data-loss prevention. Names and addresses may pass it. Do not supply real
  children's personal data.
- Raw answers are not retained by the core. Callers must avoid logging them.
- No language model is called, and the engine does not grade free text.
- The caller must validate exercise IDs, subjects, grades, page numbers and
  topic strings before invoking the engine.
- Do not use this library as a complete child-facing service without an
  independent privacy, safety, and security assessment.
