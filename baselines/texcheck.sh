#!/usr/bin/env bash
# Compiles paper/sec-baselines.tex and paper/sec-candidates.tex inside a small
# document that has the preamble of paper/wiggum-break.tex, into baselines/out/
# (not in git), so that a LaTeX error in a section or in the generated files
# is found without touching the paper. Skips with a note when pdflatex is not there.
#
# Usage: baselines/texcheck.sh
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v pdflatex >/dev/null; then
  echo "texcheck: pdflatex not found, section not compiled" >&2
  exit 0
fi
out=baselines/out
mkdir -p "$out"
{
  sed '/\\title{/,$d' paper/wiggum-break.tex
  cat <<'TEX'
\begin{document}
\section{Results}
\input{sec-baselines}
\input{sec-candidates}
\section{Extensions}\label{sec:extensions}
\section{Discussion}\label{sec:threats}
\section{Remedy}\label{sec:remedy}
\begin{thebibliography}{9}
\bibitem{openhands} OpenHands. Agent stuck detector.
\end{thebibliography}
\end{document}
TEX
} > "$out/sec-baselines-check.tex"
for pass in 1 2; do
  if ! TEXINPUTS="paper:" pdflatex -interaction=nonstopmode -halt-on-error \
      -output-directory "$out" "$out/sec-baselines-check.tex" > "$out/texcheck.log" 2>&1; then
    grep -n -A6 '^!' "$out/texcheck.log" >&2 || tail -30 "$out/texcheck.log" >&2
    echo "texcheck: paper/sec-baselines.tex or paper/sec-candidates.tex does not compile (log: $out/texcheck.log)" >&2
    exit 1
  fi
done
if grep -q 'LaTeX Warning: .*undefined' "$out/texcheck.log"; then
  grep 'LaTeX Warning: .*undefined' "$out/texcheck.log" >&2
  echo "texcheck: undefined reference or citation" >&2
  exit 1
fi
overfull=$(grep -c '^Overfull \\hbox' "$out/texcheck.log" || true)
echo "texcheck: paper/sec-baselines.tex and paper/sec-candidates.tex compile ($overfull overfull boxes; $out/sec-baselines-check.pdf)"
