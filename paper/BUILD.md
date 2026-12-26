# Building the manuscript

The source is `main.tex`, `references.bib`, and `sections/`. Figures are drawn in the TeX source. No third-party image is included.

From this directory, with TeX Live or MiKTeX:

```text
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```

`latexmk` is an equivalent command when Perl is available. The first verified build of this draft used `pdflatex` and `bibtex` directly, because `latexmk` could not find a Perl engine. That build wrote `main.pdf` next to `main.tex`. The PDF bytes were scanned for a local user path and none was present.

Remove `main.aux`, `main.bbl`, `main.blg`, `main.log`, `main.out`, and `main.fls` after checking the PDF. Do not archive those logs. They can contain a local path.

If those tools are absent, the PDF has not been built. Do not describe an unbuilt PDF as finished.

This draft is not deposited on Zenodo. See `docs/ZENODO_PREPARATION.md`.
