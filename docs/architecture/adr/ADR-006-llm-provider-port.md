# ADR-006: LLM provider port

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
Between Phase 2 and Phase 3 the project switched providers three times
(Anthropic on `master`, Gemini on `feature/gemini`, OpenAI on `feature/codex`).
Each switch rewrote `LLMConnector`, which also held the prompts, so prompt
changes and provider changes collided. Measured: the Gemini → OpenAI commit
changed 6 files and modified the `LLMConnector` class.

## Decision
`LLMProvider.complete(system, user, effort, max_output_tokens) -> LLMResponse`
is the only way the core calls a model. `LLMResponse` carries text, input and
output tokens, latency, model name and a truncation flag. Providers live in
`connectors/providers/`, register by subclassing, and are the only modules
allowed to import an LLM SDK. `default_provider_name()` picks a real provider
when its key is set, else the fake one.

## Consequences
- Adding the Anthropic provider was one new file plus its test: 2 files
  added, 0 modified, 0 existing classes changed (measured from git).
- Token usage and truncation are reported uniformly across providers.
- Provider-specific features (reasoning effort, adaptive thinking, refusal
  fallbacks) stay inside each adapter; the port only exposes `effort`.
