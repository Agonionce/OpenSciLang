# Paired trial 01 • protocol before collection

Use the three English tasks in prompts.jsonl in file order, each in a fresh one-message conversation, once per model. Freeze this protocol, the exact prompt file and the four checks per case in criteria.json by committing their SHA-256 digests before inference. Do not post the tasks or their solutions until both collections have ended. No fine-tuning, retrieval, extra system message from the runner, tools, feedback or retries. The models get the input string alone through their own chat templates. Source facts in the second task are supplied.

Use the Q4_K_M GGUF files from Unsloth with these exact SHA-256 digests.

- Qwen3-4B-Instruct-2507. 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597
- Phi-4-mini-instruct. 88c00229914083cd112853aab84ed51b87bdf6b9ce42f532d8c85c7c63b1730a

Use llama.cpp build b13507, Vulkan, 8,192 context tokens, temperature 0, seed 42, up to 3,072 generated tokens per reply and 300 seconds per request. Disable prompt caching in each request. Retain the visible output verbatim, including partial outputs if the length cap is reached. Record failures and missing responses. Never replace an attempt. Do not include hidden reasoning channels, service logs or machine identifiers in the release.

Give two fresh Codex reviewers the prompts, checks and answers masked by arbitrary per-task labels in opposite orders. Keep them unaware of the reviewers' other findings and provider labels. Request one of supported, partial or missing per check, with evidence. Mark a check supported only with a valid argument for all parts. Use partial for correct substantive progress with omissions or errors, missing for no valid supporting work. Report disagreements and any response self-identification. Include controls in assessment. Do not collapse the judgments into a leaderboard.

These are three purpose-written tasks. One tests a supplied application of a published result. A public digest does not certify absence of prior exposure to similar problems. This is a small exploratory comparison of specific quantized builds. Contexts, templates, vocabularies, model sizes and token budgets are not equivalent measures of inference cost. The reviewers share a model family. Masking and fresh sessions cannot ensure independence. Do not extrapolate model quality from this sample.
