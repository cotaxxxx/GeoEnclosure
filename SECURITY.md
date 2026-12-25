# Security policy

This policy covers the GeoEnclosure package under `package/` (version 1.1.0, published as GeoEnclosure software 1.1) and the documents in this repository. English is canonical.

## Reporting

- Report problems through **GitHub Issues**: <https://github.com/cotaxxxx/GeoEnclosure/issues>. Use the "Safety report" template for anything that could cause harm, and the "Error report" template for a wrong result.
- There is no personal or private contact address. Please do not look for one.
- Do not put step-by-step exploit instructions in a public Issue. Describe what could happen and which part of the package is involved; details can be arranged in the Issue thread once the author has replied.
- The author has no obligation to respond or to fix anything. The software is provided as is, without warranty (see [`LICENSE`](LICENSE)).

## Canonical source

- The canonical source of the latest release is the Zenodo record of GeoEnclosure software 1.1 (DOI [10.5281/zenodo.25619928](https://doi.org/10.5281/zenodo.25619928)), which carries `geoenclosure-1.1.0.zip` (SHA-256 `4b1ec6ec4b6f0e17c2cb8d2c98cd269db95dffab13b6ebd73be536fb7db6d82b`, 553,525 bytes), built from `package/` at commit `7a3a38cf49793baf8c9adacaa6337ada935cc108` of this repository.
- The canonical source of software 1.0 is the Zenodo record of the GeoEnclosure 1.0 compendium (DOI [10.5281/zenodo.25378300](https://doi.org/10.5281/zenodo.25378300)), which carries GeoEnclosure software 1.0 (`GeoEnclosure_software_1.0_geoenclosure-0.3.2.zip`, SHA-256 `055a53360e608d067c0d60872e25d4397ca800e18df5061497fd794571a83596`, 275,411 bytes), and in this repository the commit tagged `software-1.0`. Software 1.0 has no DOI of its own; the related GeoEnclosure main record is DOI [10.5281/zenodo.24421364](https://doi.org/10.5281/zenodo.24421364).
- Modified or redistributed copies (other mirrors, repackaged ZIPs or wheels, forks) have not been confirmed by the author. Compare the SHA-256 of what you hold with the hash on the Zenodo record before relying on it.

## What the package does and does not do

The following describes the code in `package/geoenclosure/` at version 1.1.0:

- It does not use the network.
- It does not start other processes.
- It writes only to the output folder you name (a new, empty location; it refuses an existing one) and to the temporary folder created by its self-test.
- The optional Arb backend depends on the third-party `python-flint==0.9.0`, which is outside this repository's control.
- The problem code you pass in (`classify`, probes and so on) is ordinary Python that runs with your privileges. Read it as you would any program.

## Reading a ledger from someone else

- A ledger (`ledger.jsonl`) is JSON, one object per line. The verifier parses it as data and never executes it as code.
- Before reading a third party's ledger, check its contents (the header's claim, exclusions, conventions and limits) and its SHA-256 as given by its source. A ledger that passes verification records what interval enclosures established under its stated assumptions; it is not a proof of the claim. All output is DIAGNOSTIC_ONLY.

## Supported versions

Only the latest release receives attention, and only on a best-effort basis.

This text follows the form of the Hugging Face Transformers `SECURITY.md`, adapted to this project.
