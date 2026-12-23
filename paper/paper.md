---
title: 'StatFlow Studio: a guided, reproducible workflow environment for statistical analysis'
tags:
  - Python
  - statistics
  - reproducibility
  - visual programming
  - education
  - Arabic
authors:
  - name: StatFlow Studio contributors
    affiliation: 1
affiliations:
  - name: ESGEN, Algeria
    index: 1
date: 22 December 2026
bibliography: paper.bib
---

# Summary

`StatFlow Studio` is an open-source desktop application for visual statistical analysis. An analysis is a
workflow: data sources, preparation steps and statistical methods are nodes on a canvas, connected into a
directed acyclic graph. A deterministic engine executes the graph and caches each node by a SHA-256 of its
type, parameters, input file fingerprints and the hashes of its parents, so an unchanged analysis is never
recomputed and a saved project re-runs to identical results.

Every node is a validated plugin (`node.yaml` manifest, `impl.py`, translations): 52 nodes ship in six
toolboxes (data reading from CSV, Excel, SPSS, Stata, Parquet and SQLite; preparation; descriptive
statistics; classical inference from t-tests and ANOVA to linear, logistic, survival and tree models;
surveys with reliability, exploratory factor analysis and PCA; charts). Results are three-layered (answer,
plain explanation, technical detail) and can be exported as APA-styled Word, HTML or PDF reports, or as
Python, R and Quarto scripts generated from the same workflow.

Two guidance layers help users who are not statisticians. A deterministic **Method Advisor** reads a plan
(what the user wants to know, the variables and their measurement levels) against a curated knowledge base
and recommends a method with traffic-light assumption checks; an optional **assistant** can rephrase,
explain and draft, but the rules engine keeps the final word and every number it writes is checked against
computed results. The interface is available in English, French and Arabic, including
right-to-left layout.

# Statement of need

Researchers, students and applied analysts in the social and health sciences often face two bad options:
point-and-click statistical packages, whose analysis history is invisible and hard to reproduce, or
code-based environments, which reward expertise but impose a steep learning curve. The gap matters most for
teaching and for theses in low-resource settings: the analysis must be understandable, the result
reproducible, and the software must run offline on modest hardware.

`StatFlow Studio` targets that gap. The workflow graph is the analysis record: every step applied to the
data is visible, editable and re-runnable, and the project file (`.sflow`, JSON) is the reproducibility
artifact. Numeric results are validated against R and textbook values in a reference suite, and the
exported Python/R scripts are executed and compared with the engine's own results in a parity suite
[@sandve2013ten].

# Comparison with existing tools

| | Graphical interface | Visible analysis workflow | Reproducible re-run | Offline, no account | Arabic / RTL |
|---|---|---|---|---|---|
| jamovi [@jamovi] | yes | no (results only) | via syntax/R | yes | no |
| JASP [@jasp] | yes | no (results only) | via R | yes | no |
| SPSS [@spss] | yes | no | via syntax | yes (licensed) | partial |
| R + RStudio [@rcore; @rstudio] | optional | no (code) | yes (scripts) | yes | partial |
| `StatFlow Studio` | yes | yes (node graph) | yes (content-hash cache, project) | yes | yes (en/fr/ar) |

The distinguishing feature is not the menu of tests but the combination: a visible, validated workflow,
deterministic caching, in-application statistical guidance, and a fully offline interface in three
languages.

# Evaluation

The application is evaluated in a within-participant user study against jamovi, the closest open-source
GUI baseline, using five tasks (group comparison, association, regression, modifying an analysis,
reproducing a shared project), the System Usability Scale [@brooke1996sus], graded on the Sauro and Lewis curved scale [@sauro2016quantifying], a raw
NASA-TLX workload measure [@hart1988tlx] and scales for perceived transparency and comprehension. Study
Mode inside the application runs the protocol, times the tasks and exports anonymised data together with a
generated analysis project, so the study itself is reproducible.

# Acknowledgements

StatFlow Studio builds on the scientific Python stack: pandas, NumPy and SciPy for data and statistics,
statsmodels and scikit-learn for models, FastAPI for the local engine, and React with React Flow for the
interface.

# References
