# Citation integrity

Citations are the highest-risk surface in automated paper writing. This file is the contract that keeps them honest.

## The map is the law

`citation_map.json` is the only citable universe. Schema: `../schemas/citation_map.schema.json`. Each entry:

```json
{
  "Hu2021LoraLowrank": {
    "title": "LoRA: Low-Rank Adaptation of Large Language Models",
    "authors": ["Edward J. Hu", "Yelong Shen"],
    "venue": "ICLR",
    "year": 2022,
    "doi": "10.48550/arXiv.2106.09685",
    "url": "https://arxiv.org/abs/2106.09685",
    "abstract": "...",
    "priority": "P0",
    "status": "verified",
    "found_by": "citation_hint: LoRA",
    "cutoff_status": "prior"
  }
}
```

Rules:

- A paper with `status` other than `verified` is never cited. Candidates live in a separate `candidates` list until verified.
- Every citation key resolves to the map, and every map entry has a matching BibTeX entry. `validate_citations.py` enforces both directions across natbib and biblatex commands (`\cite`, `\citep`, `\citet`, `\parencite`, `\textcite`, `\autocite`, `\footcite`, multi-bracket forms). If citation commands exist but no keys can be extracted, the gate fails rather than passing blind.
- Uncited map entries are reported, not silently kept: either cite them where relevant or move them to candidates.

## Verification ladder

Verify in this order; stop at the first rung that confirms title + authors + year:

1. DOI resolution (doi.org) or publisher page.
2. Semantic Scholar Graph API record (title match, year, venue, abstract).
3. OpenAlex work record.
4. arXiv / ACL Anthology / PMLR / OpenReview canonical page.
5. Author's institutional page or the paper PDF itself.

A search-result snippet alone is not verification. A fuzzy title match below 0.90 similarity is not verification; record it as a candidate with the mismatch noted. Preprints are citable as preprints: venue field says so, and the text never upgrades a preprint to a published venue.

## P0 / P1 classification

- **P0 (must-cite):** baselines compared in experiments; datasets used; core methods built upon or modified; metrics and standard numbers relied on; anything with a citation hint from the outline.
- **P1 (good-to-have):** broad background, general related work, minor tools mentioned in passing.

Gate: P0 coverage must be 100% cited in the manuscript. P1 coverage is reported as a ratio. This mirrors the upstream citation-F1 autorater: missing a P0 is a defect; missing a P1 is a style choice.

## Claim rules tied to citations

- **Superiority:** "outperforms X" requires X in the log's evaluated baselines with comparable protocol. Otherwise write "complements", "differs from", or "concurrent work explores".
- **Cutoff:** entries with `cutoff_status: concurrent` (published after the cutoff) may be cited for context, never as beaten baselines, and the text must not imply the comparison was run.
- **Specificity:** a sentence about a cited paper must be supportable from its abstract or full text in the map. If you only know the title, write only what the title supports.
- **Grouping:** Related Work groups distinct works comparatively; the Introduction cites foundations, surveys, and impact evidence. Do not duplicate the same citation cluster in both.
- **Self-citation (double-blind):** refer to the authors' prior work in third person; anonymized concurrent submissions are cited as anonymous per venue rules.

## Search task design

- Targeted (from citation hints): find the primary introducing paper. One hint, one paper. If two papers plausibly introduced the thing, verify both and pick the earlier/canonical one; note the ambiguity in the map entry.
- Exploration (from search directions): 3-5 queries per direction, narrow limitation queries preferred over broad topic queries. Prefer papers that document the exact limitation the outline hypothesizes.
- Record every query and its result count in the literature worklog, including zero-result queries. A gap with a recorded search is evidence; a gap without one is an oversight.

## Common failure modes

- **Count pressure:** user wants "at least 40 references". Meet it by widening verified search tasks, never by lowering the verification bar. Report the verified count honestly.
- **Famous-paper reflex:** citing CLIP/ResNet/AdamW from memory with a guessed key. These still need map entries; they are P0 whenever named.
- **Venue inflation:** calling an arXiv preprint "NeurIPS 2024" because a later version exists. Cite the version you verified.
- **Abstract drift:** summarizing a paper's contribution beyond its abstract. Downgrade the sentence or fetch the full text.
