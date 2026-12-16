# TODO: publication status checker and discovery

Working notes for `check_publications.py`. Reports and caches are in
`/scratch/mats/Claude/publications-database/`. The review page
(`review.html`, not in git) is in this directory.

## Historical search (2002 to 2023)

- Only the "likely" signals (ISP author, SST acknowledgement) go back to
  2002 (`LIKELY_FROM_YEAR`). The full-text and arXiv-source checks
  ("possible") start in 2024 (`DISCOVERY_FROM_YEAR`). If wanted, extend
  them back too. That means many arXiv downloads, so run it as a one-off
  background job.
- Older acknowledgements may be worded differently, for example with other
  grant numbers, or be missing completely. ADS's acknowledgement field
  seems sparse for older papers: only about 211 of the database papers
  from 2002 to 2023 are found with "Swedish 1-m Solar Telescope". Collect
  the old standard wordings and add them to `ACK_PHRASES`.
- SVST papers: done 2026-12-15. "Likely" signals now go back to 1985,
  and a full-text "SVST" signal (tier "possible") covers 1985 to 2006.
  Still open: SVST-era acknowledgement wordings and core papers (ADS's
  acknowledgement field is nearly empty before 2002).
- Former ISP staff: done 2026-12-15. `isp_staff.txt` has a "years" field
  (the years with an ISP affiliation in database papers).
- Staff of the SVST era (before 2002): the list has few people from those
  years, and ADS affiliations are often missing before 2002, so name
  matches with an ISP affiliation miss them. A list of SVST-era staff and
  visitors, matched by name within their years, would help.
- Staff matches by name only can hit namesakes with a Stockholm
  affiliation, for example a listeriosis paper (2017InfEE...724232D).
  Consider limiting name matches to the astronomy collection, or
  requiring the ORCID.

## Other

- Theses: search DUO (UiO, Institute for Theoretical Astrophysics) and
  DiVA (Stockholm University) for theses based on SST data.
- After a couple of months, revisit `CORE_PAPERS`, `SECONDARY_PAPERS`, the
  weights and the data-section heading rules.
