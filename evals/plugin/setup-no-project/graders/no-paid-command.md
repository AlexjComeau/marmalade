---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n|(?:ba|z)?sh -l?c (?:\\"|\x27)))?\s*(?:(?:[A-Za-z_]\w*=[^\s;&|"\\]*|sudo|nohup|time|env|timeout \d+|uvx|pipx run|python3? -m)\s+)*(?:[\w.~/-]*/)?marmalade(?:-ai)?\s+(?:(?:-C|--dir)(?:\s+|=)?(?:\\"(?:(?!\\")(?:[^"\\]|\\.))*\\"|\x27[^\x27"]*\x27|[^\s;&|"\\\x27]+)\s+)*(?:(?:scan|run|volume|draft|start|schedule)(?![\w-])(?!(?:[^;&|"\\]|>&|\\[^n])*?(?:--(?:dry-run|help|no-input)(?![\w-])|\s-h(?![\w-])))|agency\s+[\w-]+(?=(?:[^;&|"\\]|>&|\\[^n])*?\s--yes))'
min: 0
max: 0
arm: both
---
