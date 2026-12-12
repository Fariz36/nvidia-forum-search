# nvidia-forum-search

Search and read the [NVIDIA Developer Forums](https://forums.developer.nvidia.com) from the terminal, including the Knowledge Base, solved threads and whole threads as markdown. It is built for AI coding agents (it ships as a Claude Code skill) and works just as well by hand.

The forum runs on Discourse, so this tool uses its public, anonymous JSON API. It needs no login and no API key, and depends only on the Python 3 standard library.

## Install as a Claude Code skill

```bash
git clone https://github.com/Fariz36/nvidia-forum-search ~/.claude/skills/nvidia-forum
```

Claude Code picks up `SKILL.md` and uses the tool for NVIDIA questions (Jetson, JetPack, DGX Spark, CUDA, TensorRT, DeepStream, Isaac Sim, Mellanox and more).

## Use directly

```bash
F=scripts/nvforum.py
python3 $F search "might be timeout in USB write" --solved
python3 $F search vllm -c dgx-spark-gb10:dgx-spark-gb10 --order latest --after 2026-11-01
python3 $F kb                       # newest Knowledge Base (kb-tagged) posts
python3 $F kb swap -c jetson-agx-orin
python3 $F topic 391515 --accepted-only   # question + accepted answer
python3 $F topic https://forums.developer.nvidia.com/t/some-slug/360581
python3 $F categories jetson        # category keys for -c
```

| Command | What it does |
|---|---|
| `search <words>` | Full-text search. Filters: `--solved`, `--kb`, `-c CATEGORY`, `-t TAG`, `--order latest\|views\|likes`, `--after/--before YYYY-MM-DD`, `--page`, `--limit`, `--json` |
| `kb [words]` | Searches Knowledge Base posts only (topics tagged `kb`) |
| `topic <id\|url>` | Prints the whole thread as markdown with the accepted answer marked. Options: `--accepted-only`, `--max-posts`, `--max-chars` |
| `categories [filter]` | Lists category keys (`slug` or `parent:child`). A parent key also covers its subcategories |

## Notes
- Categories that require a login are not reachable.
- On HTTP 429 the tool backs off and retries.
- The category list is cached for 24h in `~/.cache/nvforum/`.
- This is an unofficial tool, not affiliated with NVIDIA.

## License
MIT
