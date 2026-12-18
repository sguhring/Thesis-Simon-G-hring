# Supervisor's writing suggestions, checked against the manuscript (7 Dec 2026)

Source: `notes/supervisor_writing_suggestions.pdf` (Nicolò's "Suggestions for writing your
dissertation", three pages). This file maps each suggestion to the Quarto book in `manuscript/`
and says what still has to change. Entry 14 of `DECISIONS.md` fixes the chapter cut; nothing here
reopens it.

## The rule that governs everything: flow

- Concepts introduced before they are used. The order data (3) before methods (4) already follows
  this; the target is defined before the models that forecast it.
- Every point made once. Key messages are repeated only in the introduction and the conclusion.
  Entry 14 already keeps the mechanisms in chapter 7 and out of chapter 8; keep it that way.
- Every chapter opens with a short paragraph saying what it presents and what role it plays.
  Chapters 5, 6 and 7 do this already. Chapters 1 to 4 and 8 must, once written. Long chapters
  (5 and 7) may need one sentence per section as well.
- Short sentences, at most one adjective. Do not pad. Expect to cut at the end.

## Structure, section by section

| Nicolò's part | Manuscript file | Status | What to change |
|---|---|---|---|
| Abstract | `index.qmd` | skeleton | Same five paragraphs as the introduction, each cut to one sentence. Written last. Portuguese resumo too. |
| Introduction | `01_introduction.qmd` | skeleton, old motivation | Rewrite the skeleton to the five-paragraph recipe (below). It must report the results, not tease them. |
| Background | `02_background.qmd` | skeleton, old motivation | Succinct; end with how the thesis differs and why that matters (the "Where this thesis sits" section already exists). Update to the entry 16 arc. |
| Data | `03_data.qmd` | skeleton | Descriptive only, no model concepts. Say how much work the target construction took (overnight term, earnings-day repair) but keep cleaning details short. Prefer figures to the two planned tables. |
| Methods | `04_methods_m6.qmd`, `06_methods_volare.qmd` (split by stage, entry 19) | chapter 4 drafted in Word, 6 skeleton | Models, training/testing strategy, scores. Already planned that way. The ranks module (Milestone 2 item 1) is the one section without code behind it. |
| Results | `05_`, `07_`, `08_` | drafted | Largest part of the thesis: fine. Comment only the key results; a figure or table carries the rest. Add the intuition or practical relevance where it exists. |
| Conclusions | `09_discussion.qmd` | skeleton | Restate the introduction's key messages, then limitations, then future directions. The skeleton has no future-directions section: add one. |

## The introduction recipe (one paragraph each)

1. Context: volatility forecasts, GARCH against machine learning, the M6 competition.
2. The problem and why it matters: M6 reported overconfidence but its rank probabilities cannot
   see the variance level, so nobody can say which models under-forecast variance.
3. Contributions: the three M6 methods rebuilt and scored against the leaderboard; the same
   models moved to VOLARE where realised variance is observed; the variance-ratio test. Methods,
   data and analysis all named here. One or two paragraphs.
4. Results: what was found, in numbers from `_variables.yml` (forecast variance 11 to 20 percent
   too small at one day for every model; at twenty days the shortfall is the covid episode;
   SebastianR as published is the opposite).
5. Transition: "The rest of this manuscript is structured as follows."

## Styling

- LaTeX output is rewarded. The Quarto book renders PDF through LaTeX, but this machine has no
  TeX: run `quarto install tinytex` with the RStudio-bundled Quarto before Milestone 3's render.
- Numbered chapters and sections: `number-sections: true` is on in `_quarto.yml`.
- Every figure and table numbered, with a caption that explains how to read it, and referenced in
  the text by number only (`@fig-...`, `@tbl-...`), never "the figure below". Check the captions
  written by `figures.py` and `volare_results.py` for the "how to interpret" sentence.

## Suggested writing order

The introduction summarises everything and the abstract summarises the introduction, so write
inwards: methods (4, closest to the code), data (3, Milestone 1 material exists), background
(2, the literature-review PDF exists), then discussion (8), introduction (1), abstract last.
