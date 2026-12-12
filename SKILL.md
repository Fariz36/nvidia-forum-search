---
name: nvidia-forum
description: Search and read the NVIDIA Developer Forums (forums.developer.nvidia.com), including the Knowledge Base (kb-tagged posts) and threads with accepted answers. Use for any NVIDIA hardware/software question, error message or "how do I" - Jetson (AGX/Orin/Nano/Thor/Xavier), JetPack/L4T flashing, DGX Spark/GB10, DGX, DRIVE, CUDA, TensorRT, DeepStream, Isaac Sim/Omniverse, Mellanox/ConnectX/BlueField/InfiniBand, drivers, nvpmodel, SDK Manager. Prefer it to generic web search for these: the forum carries NVIDIA-moderator answers and fixes for very recent releases.
---

# NVIDIA Developer Forums search

The forum runs Discourse, and its JSON API is public with no login. Use `scripts/nvforum.py`, which needs only the Python standard library:

```bash
F=~/.claude/skills/nvidia-forum/scripts/nvforum.py
python3 $F search <words...> [--solved] [--kb] [-c CATEGORY] [-t TAG] [--order latest|views|likes] [--after YYYY-MM-DD] [--page N] [--limit N] [--json]
python3 $F kb [words...] [-c CATEGORY]          # Knowledge Base: curated "kb" posts (newest first without words)
python3 $F topic <id|url> [--accepted-only] [--max-posts 40] [--max-chars 4000]   # whole thread as markdown
python3 $F categories [filter]                  # category keys for -c, e.g. "jetson", "spark", "cuda"
```

## Workflow
1. **Search narrow first.** Use distinctive tokens such as the exact error string, the board and the JetPack/L4T version. Add `--solved` to get threads with an accepted answer, and run `kb <words>` to check the curated Knowledge Base.
2. **If results are thin,** drop words or filters. Search does keyword stemming, not semantic matching, so try synonyms (`AGX Orin` / `orin agx`, `flash` / `reflash`).
3. **Scope by product** with `-c` (run `categories <word>` to find the key; a parent category includes its subcategories). Add `--order latest` and `--after` when the user's version is new.
4. **Read the best 1-3 threads** with `topic`. `--accepted-only` gives the question and the accepted answer. Without it you get the full thread, where later posts often hold corrections or the real fix. Posts from NVIDIA moderators (titles such as "Moderator", often usernames like `*_nv`/`kayccc`/`DaneLLL`/`WayneWWW`) are authoritative.
5. **In the answer,** cite thread URLs and note the JetPack/driver version each fix applies to. Forum fixes are often version-specific.

## Notes
- Search returns up to 50 topics per page, and the default `--limit` shows 20. Search filters can also be typed inline: `status:solved`, `tags:kb`, `#slug`, `in:first`, `order:latest`, `after:`.
- Login-only or private categories return 404. The script backs off on HTTP 429.
- The category list is cached for 24h in `~/.cache/nvforum/`.
