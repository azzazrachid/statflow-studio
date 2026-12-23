# Cite StatFlow

If StatFlow Studio helped your work, please cite it. GitHub's **"Cite this repository"** button (from
`CITATION.cff`) gives APA and BibTeX formats.

```bibtex
@software{statflow_studio,
  title   = {StatFlow Studio: AI-guided visual workflows for reproducible data analysis},
  author  = {{StatFlow Studio contributors}},
  year    = {2026},
  version = {1.0.0},
  url     = {https://github.com/azzazrachid/statflow-studio},
  license = {AGPL-3.0-or-later}
}
```

## DOI (Zenodo)

A DOI is added once the repository is connected to Zenodo. Only the repository owner can do it, once:

1. Sign in to [zenodo.org](https://zenodo.org) with the GitHub account.
2. In the Zenodo settings, open **GitHub** and switch the `azzazrachid/statflow-studio` repository on.
3. Create a GitHub release (the `release.yml` workflow does it when a `vX.Y.Z` tag is pushed). Zenodo then
   archives it and gives it a DOI automatically.
4. Copy the DOI into `CITATION.cff` (an `doi:` line), into the BibTeX above and into the README.

Zenodo can give one DOI for every version and one for all versions ("concept DOI"). Cite the version DOI
for exact reproducibility and the concept DOI for the project in general.
