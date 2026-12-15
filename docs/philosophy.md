# Vision and Principles

MetaOpenCoach explores a simple idea: a professional's method should work as software without
requiring a subscription or handing data to a third party.

## Principles

1. **Local-first by default.** Athlete data, settings and chats live on the machine running
   the generated app. The database is encrypted at rest and works without a network
   connection, except for optional AI responses.
2. **Method before model.** The generated configuration carries the professional's prompts,
   questions and quick commands. The model is a pluggable component (local or cloud), not the
   product.
3. **Inspectable generation.** The pipeline is plain Python and Node.js: read the document,
   generate a configuration file, inject it, validate syntax. There is no hidden magic layer.
4. **Honest claims.** Documentation and tests state what was verified and what was not. Known
   limits are documented instead of hidden.

## Non-goals

- A hosted multi-tenant SaaS.
- A general-purpose chatbot wrapper.
- A marketplace of prebuilt binaries.
- Locking users to a single AI provider.

The project started in sports coaching and ships a coaching console as its reference app. The
architecture can be forked for other domains, but each fork is responsible for its own prompts,
data model and validation.

Next: [Overview](overview.md) | [Index](Documentation_Index.md)
