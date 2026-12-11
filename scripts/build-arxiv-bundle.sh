#!/usr/bin/env bash
# Write a self-contained arXiv source bundle of the paper and test-build it.
#
#   paper/dist/wiggum-break-arxiv.tar.gz   the upload: one file, wiggum-break.tex
#   paper/dist/wiggum-break-arxiv.pdf      what that file builds to
#
# The paper's source is spread over paper/wiggum-break.tex, the sections and
# figures it inputs, and optional sections of other work packages. This
# script flattens it into one .tex file:
#
#   - \input{name} is replaced by the file (recursively);
#   - \IfFileExists{file}{yes}{no} is replaced by the branch that holds for
#     the files in paper/ now, so the bundle does not depend on files that
#     are not in it;
#   - lines that are only a comment are dropped (they name scripts and
#     working files of the repository).
#
# The bibliography is a thebibliography environment in the source, so there
# is no .bib or .bbl file. The figures are TikZ and pgfplots code; there are
# no image files.
#
# Checks, each an error: an \input or \includegraphics left in the flattened
# file, a home path or another path of the build machine, a secret pattern,
# an email address other than the one in ALLOWED_EMAIL, and a failed build. The test build runs pdflatex three times on the extracted
# tarball in a temporary folder outside the repository, so nothing of
# paper/ can help it.
#
# This script does not check numbers. Run scripts/build-paper.sh first; it
# fails if text and data disagree.
#
# Usage: scripts/build-arxiv-bundle.sh
# Nothing is uploaded or submitted.

set -euo pipefail
cd "$(dirname "$0")/.."

ALLOWED_EMAIL='research@nennemann.de'
NAME=wiggum-break
DIST=paper/dist

command -v pdflatex > /dev/null || { echo "error: pdflatex is not installed" >&2; exit 1; }

work=$(mktemp -d "${TMPDIR:-/tmp}/wiggum-arxiv.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/src" "$work/build" "$DIST"

# --- flatten ----------------------------------------------------------------
python3 - "paper" "$NAME.tex" "$work/src/$NAME.tex" <<'PY'
import pathlib
import re
import sys

base, main, out = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])


def find(name):
    """The file \\input{name} reads, or None."""
    for cand in (base / name, base / (name + ".tex")):
        if cand.is_file():
            return cand
    return None


def group(text, i):
    """The brace group that starts at text[i] == '{': (content, index after)."""
    assert text[i] == "{", text[i:i + 40]
    depth, j = 0, i
    while True:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j], j + 1
        j += 1


def skip_space(text, i):
    while text[i] in " \t\n%":
        if text[i] == "%":  # a comment up to the end of the line
            i = text.index("\n", i)
        i += 1
    return i


def flatten(text, seen):
    # Lines that are only a comment.
    text = "".join(l for l in text.splitlines(keepends=True) if not l.lstrip().startswith("%"))
    out, i = [], 0
    pat = re.compile(r"\\(IfFileExists|input)\s*\{")
    while True:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            return "".join(out)
        # An escaped backslash before the command (\\input) is not a command.
        out.append(text[i:m.start()])
        if m.group(1) == "input":
            name, j = group(text, m.end() - 1)
            f = find(name.strip())
            if f is None:
                sys.exit(f"error: \\input{{{name}}}: no such file in {base}/")
            if f in seen:
                sys.exit(f"error: {f} inputs itself")
            out.append(flatten(f.read_text(), seen | {f}).rstrip("\n") + "\n")
        else:
            name, j = group(text, m.end() - 1)
            yes, j = group(text, skip_space(text, j))
            no, j = group(text, skip_space(text, j))
            branch = yes if find(name.strip()) else no
            # A "%" that ended the line of the opening brace protects nothing
            # once the braces are gone.
            branch = re.sub(r"^%\n", "", branch)
            out.append(flatten(branch, seen))
        i = j


src = base / main
out.write_text(flatten(src.read_text(), {src}))
PY

flat="$work/src/$NAME.tex"
fail=0

# --- checks on the flattened source -------------------------------------------
if hits=$(grep -nE '\\(input|include|includegraphics|bibliography|IfFileExists)\b' "$flat"); then
  echo "FAIL: the flattened file still reads other files:" >&2; echo "$hits" | cut -c1-200 >&2; fail=1
fi
PRIVATE='/home/|/Users/|~/|-home-[a-z]|claude-[0-9]{3,}|tailscale|\.local/|xorwell\.de|sk-ant-[A-Za-z0-9]|ghp_[A-Za-z0-9]{20}|github_pat_'
if hits=$(grep -nE "$PRIVATE" "$flat"); then
  echo "FAIL: private paths or secrets in the flattened file:" >&2; echo "$hits" | cut -c1-200 >&2; fail=1
fi
if hits=$(grep -noE '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' "$flat" | grep -vF "$ALLOWED_EMAIL"); then
  echo "FAIL: an email address other than $ALLOWED_EMAIL:" >&2; echo "$hits" >&2; fail=1
fi
[ "$fail" -eq 0 ] || { echo "checks failed; no bundle written" >&2; exit 1; }

# --- bundle -------------------------------------------------------------------
# Fixed order, owner and time, so the same source gives the same tarball.
stamp=$(git log -1 --format=%cI 2> /dev/null || date -Is)
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="$stamp" \
    -C "$work/src" -cf - "$NAME.tex" | gzip -n > "$DIST/$NAME-arxiv.tar.gz"

# --- test build from the tarball ----------------------------------------------
tar -xzf "$DIST/$NAME-arxiv.tar.gz" -C "$work/build"
(
  cd "$work/build"
  for pass in 1 2 3; do
    pdflatex -interaction=nonstopmode -halt-on-error "$NAME.tex" > /dev/null || {
      echo "error: the bundle does not build (pass $pass); the end of the log:" >&2
      tail -n 40 "$NAME.log" >&2
      exit 1
    }
  done
  if grep -nE "LaTeX Warning: (Reference|Citation) .* undefined|There were undefined references|multiply defined" "$NAME.log"; then
    echo "error: undefined or multiply defined references in the bundle" >&2
    exit 1
  fi
)
cp "$work/build/$NAME.pdf" "$DIST/$NAME-arxiv.pdf"
pages=$(grep -oE "Output written on $NAME.pdf \([0-9]+ pages" "$work/build/$NAME.log" | grep -oE '[0-9]+' || true)

# The PDF carries text too: the same private strings must not be in it.
if command -v pdftotext > /dev/null; then
  if hits=$(pdftotext "$DIST/$NAME-arxiv.pdf" - | grep -nE "$PRIVATE"); then
    echo "FAIL: private paths in the text of the built PDF:" >&2; echo "$hits" | cut -c1-200 >&2; exit 1
  fi
fi

echo "bundle:  $DIST/$NAME-arxiv.tar.gz ($(tar -tzf "$DIST/$NAME-arxiv.tar.gz" | tr '\n' ' '))"
echo "test build from the tarball: $DIST/$NAME-arxiv.pdf (${pages:-?} pages)"
echo "nothing was uploaded"
