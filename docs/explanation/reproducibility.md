# Reproducibility

StatFlow is *reproducible by default*: the same workflow on the same data always gives the same numbers, and
you can prove it.

## Content hashes
Each node's result is identified by a SHA-256 hash of:

- the node type and its **version** (a new version of a method gives a new hash);
- its **parameters**, written in a canonical form (sorted keys, normalised numbers);
- the **content** of any input file (not its path — moving a project to another folder or computer keeps
  the same hashes);
- the hashes of the nodes it depends on.

If nothing in this list changed, the result is taken from the cache instead of being recomputed. That is why
changing a histogram's variable re-runs only the histogram.

## Projects
A `.sflow` file is plain JSON. It stores the workflow, the versions of the software used (StatFlow core,
Python, pandas, NumPy, operating system) and the hash of every result. Re-opening and re-running a project
lets you compare the new hashes with the saved ones — the *identical re-run check* used in the thesis
evaluation (hypothesis H3).

No AI is involved in re-running a project: results come only from the deterministic engine.
