---
name: stale-example-finder
description: Find outdated SDK imports and keyword arguments in Python examples and fenced Markdown. Use when a maintainer supplies a release signature or import change and needs file and line references, conservative edit drafts and a list of unresolved calls.
---

# Stale Example Finder

Use release information supplied by the maintainer. Request a known module path and both keyword signatures before proposing changes. Treat every snippet as inert text. Never install the SDK, execute examples or fetch imports.

## Inputs and quick check

Use the [JSON example](examples/sample.json). Supply two arrays of 1 to 250 entries in a UTF-8 file under 4 MB.

- Each change specifies fully qualified `old` and `new` names, the `before` and `after` lists of accepted keyword names, optional `rename` mapping from removed keyword to confirmed successor and optional `required` list of mandatory keywords. Repeat the qualified name if it stays the same. Never infer a rename from spelling.
- Each document has a `file` label ending in .py, .md or .mdx and complete `text` of up to 200,000 characters. Use standalone Python examples with top-level imports. Markdown needs a fenced python, python3 or py block. Each fence starts a fresh scope. Remove private values first.

Run from the skill folder with Python 3.10 or newer. Replace the sample path for other inputs.

```
python scripts/run.py examples/sample.json
```

The sample should suggest one import edit and one keyword edit in the quick start, leave the unrelated function alone and flag a dynamic call for inspection. No document changes are written.

Without Python, mark the lines of the supplied import and each call it binds. Compare named arguments against the new signature and suggest an edit only for an explicit mapping. Show unchanged lines around each edit. Flag any missing input or unverified binding.

## Hand over a reviewable change

1. Group findings by file and snippet start. Show the exact original, replacement, one-based line and UTF-8 byte column. Review the entire draft before accepting edits. Preserve local aliases and unaffected examples.
2. Treat each review note as unresolved. Check reused names, local imports, positional arguments, multiple versions, indirect calls and unpacked dictionaries manually. A call count of zero means no supported call was matched. Check inherited imports across fences and untagged examples separately.
3. The script compares names and syntax only. It supports simple import moves and direct keyword calls. It leaves module moves through aliases, multiline imports and complex binding decisions to the maintainer. It does not trace object instances or verify value types. Ask the maintainer to run the revised examples in a clean project against the target SDK before publishing.

[Python syntax tree locations](https://docs.python.org/3/library/ast.html#ast.AST)

## Offline result viewer

Open [Start.html](Start.html) to inspect the fictional example, filter rows and print the current view. To use a new run, save the calculator’s JSON output in a fresh file, then choose **Open result file**. In the skill folder run `python scripts/run.py input.json > result.json`. Choose **Full record** to check every detail, including exceptions outside the summary. The viewer displays results. Keep private exports local.
