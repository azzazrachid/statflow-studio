# Build a report

The **Report** tab in the bottom panel arranges your results into a report: Introduction, Data, Methods,
Results, Discussion, References and Appendix. StatFlow writes the data, methods, references and appendix
from the run itself. You choose which results go in, and write or draft the text around them. Export to
Word, PDF or HTML.

![The Report tab: results to add on the left, the outline on the right with the author's introduction
text](../assets/screenshots/report-tab.png)

## Arrange the results

The left column lists every step with a result (analyses and charts). To add one:

- **Drag** it into a section, or
- **Choose a section** in its list and press **+**. This works from the keyboard.

By default, *Results* contains *All results, in workflow order*. Adding the first result of your own
replaces it, so the report contains only what you chose. Use the arrows to reorder items and the bin to
remove one. **Back to automatic** restores the default outline.

The outline is saved with the project.

## Write, or draft with AI

Press **+ Text** in any section to write your own paragraphs. Separate paragraphs with an empty line.

**Draft with AI** (Introduction, Results, Discussion) asks the model chosen in AI settings to write a
paragraph:

- The model receives only the results (answers, methods, checks and their numbers), never your data rows.
- Every number it writes is checked against the results. A sentence with a number that no analysis
  produced is sent back once for a rewrite, then removed. The note under the outline says how many
  sentences were removed.
- The paragraph is marked **AI draft — not reviewed**. In the exported report it starts with
  *[AI draft — not yet reviewed by the author]* until you tick **I have reviewed this text**.
- The report ends with a short **Use of AI assistance** statement that names the sections drafted with AI.

!!! warning "Numbers are checked; claims are not"
    StatFlow checks every number in a draft, but not what the sentence says about it. Small local models
    can reverse a direction. In our tests, qwen2.5:3b wrote that tutored students had *lower* grades
    when the analysis found them higher (12.92 vs 11.72), with every number correct. Read each draft
    against the results before you tick *reviewed*.

With AI off, the button says that drafting needs a model. Nothing else changes.

## What StatFlow writes for you

![The methods section of an exported report: data source with its SHA-256, the analyses with their
options, assumption checks and software versions](../assets/screenshots/report-methods.png)

**Methods** is built from the run, in workflow order:

- The data file, its size in rows and variables, and the start of its **SHA-256** fingerprint.
- Each preparation step with its options and the rows and variables before → after, for example
  *Filter rows (Keep rows where: age >= 19): 300 → 277 rows, 12 → 12 variables* on the sample data.
- Each analysis with the exact method and the options you changed from the defaults.
- The assumption checks of each analysis, with their status.
- Multiple-testing corrections (the *Adjust p-values* node).
- The software and package versions, with APA 7 citations in *References*.

**Results** uses each result's own text, written from templates filled with the computed numbers. Tables
and figures are numbered in APA style (*Table 1*, *Figure 1*), with the label in bold and the title in
italics.

![The reproducibility appendix: settings that differ from the defaults, data file hashes, session and the
script](../assets/screenshots/report-appendix.png)

**Appendix** helps others reproduce the analysis:

- The numbered list of steps and a **workflow diagram**.
- A table of every setting that differs from its default.
- **Data files** with their full SHA-256 and size.
- The **session**: StatFlow, Python and package versions, operating system and date.
- The **script**: when you export, StatFlow also writes the Python script next to the report (in the
  browser, it is downloaded with it). The appendix gives the script's name and SHA-256.

## Export

Press **Export report…** (or **Share** in the toolbar). Choose the format, language, explanation level and
theme. The dialog notes when it uses your outline. In the desktop app, choose where to save. The script is
saved next to the report.
