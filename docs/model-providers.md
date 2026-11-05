# Model Provider Decision

## Default path

The fixture provider remains the default for reproducible baselines. For an explicit local model run, select the Ollama adapter and use the existing qwen3.5:4b-mlx model:

- Ollama base URL: http://localhost:11434
- Model: qwen3.5:4b-mlx
- Current local model size: 4.0 GB
- Capabilities reported by Ollama: text, image, thinking, and tools

The gateway uses Ollama's local /api/chat endpoint and schema-constrained JSON output. It accepts loopback URLs only. The type contract and deterministic verification stages remain authoritative: valid JSON is not proof that an extraction is correct or grounded.

## Why Ollama first

- It keeps initial inference on this Mac and avoids sending document content to a provider.
- This Mac has 16 GB unified memory. The existing 4.5B parameter model is a practical starting point; the existing 11.9B model is available for a later measured comparison.
- Fireworks is not the default because current official pricing describes prepaid inference credits. The current free offer is a limited-time training offer, not ongoing inference.

## Local usage

1. Start Ollama (the local service is currently running).
2. Confirm the selected model is installed with ollama list.
3. Set IDP_MODEL_PROVIDER=ollama and IDP_OLLAMA_MODEL=qwen3.5:4b-mlx in your local environment.
4. Keep the provider set to fixture for baseline reproduction.

Do not put API keys in this repo. A hosted provider must use a separate adapter, explicit secret handling, spend limits, and an approved document-data boundary before any customer content is sent.

## References

- [Ollama chat API](https://docs.ollama.com/api/chat) documents JSON-schema output through `format` and the local `/api/chat` endpoint.
- [Ollama Qwen3.5 registry](https://ollama.com/library/qwen3.5) lists the 4B MLX model at about 4 GB with text and image support.
- [Fireworks pricing](https://fireworks.ai/pricing) currently describes serverless inference as pay-per-token with usage drawn from prepaid credits.

## Current limit

The adapter is implemented, but the workflow/API has not yet been wired to select it. Model accuracy has not been evaluated against the Bill of Lading golden fixture. The fixture gateway remains the actual pipeline default until the evaluation path can compare providers.
