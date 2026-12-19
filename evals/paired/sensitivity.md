# Runtime sensitivity check • separate from the first six attempts

We saw altered input numbers and three length stops in the first collection. A subsequent short transcription probe with Qwen on the original GPU configuration altered digits. On a two-thread CPU setup and an alternate GPU configuration both model files copied that probe exactly. This may be backend-sensitive. Several settings changed together. We did not isolate a cause.

Before this separate collection, retain the original six records by digest. Keep the exact same prompts, template selection, seed, temperature, timeout, output limit, order and model files. Use fresh server processes. Change the runtime settings to Vulkan1 with GGML_VK_DISABLE_COOPMAT=1 and GGML_VK_DISABLE_COOPMAT2=1, two generation and two batch threads, no warmup and flash attention off. No additional attempts or feedback. Retain missing and truncated replies. Preserve the distinction between this post hoc comparison and the original trial. The original six judgments per reviewer remain tied to the original files.

Check whether the copied readings and the mathematical arguments changed. Make all six new records available separately. Use a new masked review of those records against the frozen criteria. No pooling of rounds, selection of best answers or rankings. The solver never receives prior replies or solutions.
