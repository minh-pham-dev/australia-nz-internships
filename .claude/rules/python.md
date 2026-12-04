---
paths:
  - "scripts/**/*.py"
---

# Python scripts

- Start each script with a docstring that shows how to run it from the repo root.
- Use `from __future__ import annotations` and type hints on functions.
- Build file paths with `pathlib.Path` from a `ROOT` constant, not string joins.
- Keep a `main()` that returns the exit code, and end the file with `sys.exit(main())`.
- The only third-party library is `yaml`. Don't add another without asking.
