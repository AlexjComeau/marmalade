"""List what an agent did in a run, from its transcript: the time, the tool, and the command or file.

A transcript is JSON lines, one message a line, as Claude Code keeps them. Each tool call in an assistant message
prints as one line, so a run can be graded on what the agent ran and not only on what it says it ran.

    python3 evals/agent-onboarding/trace.py TRANSCRIPT.jsonl            # every tool call
    python3 evals/agent-onboarding/trace.py TRANSCRIPT.jsonl marmalade  # only the lines that hold this word
"""
import json
import sys

WIDTH = 400     # characters of a command worth printing


def calls(path):
    """The tool calls in the transcript at `path` -> [(time, tool, what it was given)], in order."""
    found = []
    with open(path, encoding="utf-8") as lines:
        for raw in lines:
            try:
                row = json.loads(raw)
            except ValueError:
                continue                # a cut-off last line while the run is still going
            content = (row.get("message") or {}).get("content")
            for part in content if isinstance(content, list) else []:
                if isinstance(part, dict) and part.get("type") == "tool_use":
                    given = part.get("input") or {}
                    what = given.get("command") or given.get("file_path") or given.get("skill") or given.get("url") or json.dumps(given)
                    found.append(((row.get("timestamp") or "")[11:19], part.get("name") or "", " ".join(str(what).split())))
    return found


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip())
        return 2
    needle = argv[2] if len(argv) > 2 else ""
    try:
        found = calls(argv[1])
    except OSError as e:
        print(f"Could not read {argv[1]}: {e.strerror}. Give the path of a transcript kept as JSON lines.", file=sys.stderr)
        return 1
    for when, tool, what in found:
        line = f"{when} {tool}: {what}"
        if needle in line:
            print(line[:WIDTH])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
