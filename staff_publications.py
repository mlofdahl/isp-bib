#!/usr/bin/env python3
"""
staff_publications.py -- Collect the publications of staff members by ORCID iD.

For each ORCID iD listed in staff_pages.txt, this script finds the person's
publications and writes them as BibTeX files in

    staff/<orcid>/<year>-ref.bib          refereed journal articles
    staff/<orcid>/<year>-sci.bib          other scientific publications
    staff/<orcid>/<year>.bib              other publications
    staff/<orcid>/unpublished-ref.bib     arXiv-only preprints etc.
    staff/<orcid>/name.txt                the name in the ORCID record

with the same layout and division as the svst-*.bib files, so that the IDL
program staff2html.pro can make a web page <orcid>.html from them in the
same way as bib2html.pro makes the main page.

Where the publications come from
--------------------------------
* ADS: all records that carry the ORCID iD (search "orcid:<id>"; ADS gets
  the iD from the publisher or from the person's claims).
* ORCID: the works in the person's public ORCID record. Their identifiers
  (DOI, arXiv ID, bibcode) are looked up in ADS, so that works claimed on
  orcid.org are included even if ADS has not linked them to the iD yet.
  Works that ADS does not know are only listed in the report.

Which version of a record is used
---------------------------------
1. If the publication is in one of the svst-*.bib files (matched by
   bibcode, DOI or arXiv ID), the record is copied verbatim from there, on
   every run, so that edits made in the svst files carry over. It goes in
   the same kind of file (-ref, -sci, ...) as in the svst files.
2. Otherwise, if the record is already in the person's staff files, it is
   kept as it is (so it can be edited by hand there).
3. Otherwise ADS's BibTeX is fetched and written in the svst layout.

A publication can be left out by putting its bibcode (or the key of the
record) on a line of its own in staff/<orcid>/exclude.txt ('#' starts a
comment).

Files are only rewritten when their content changes, so that bib2html's
check of file modification times keeps working.

Usage
-----
    python3 staff_publications.py              # all iDs in staff_pages.txt
    python3 staff_publications.py --only 0000-0002-8546-1447

A short report is printed, and written to
/scratch/mats/Claude/publications-database/reports/staff-<date>.md.
"""

import argparse
import datetime
import os
import re
import sys

# Reuse the BibTeX parser/formatter and the ADS connection of the weekly
# checker, which lives in the same directory.
import check_publications as cp

BIB_DIR = cp.BIB_DIR
STAFF_DIR = os.path.join(BIB_DIR, 'staff')
PAGES_FILE = os.path.join(BIB_DIR, 'staff_pages.txt')
ORCID_API = 'https://pub.orcid.org/v3.0'
ORCID_RE = re.compile(r'^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$')

# Lowest title similarity (0-1, see check_publications.title_similarity)
# for an ADS record found through an identifier in an ORCID work.
MIN_TITLE_SIMILARITY = 0.5


# ---------------------------------------------------------------------------
# Reading bib files as raw text
# ---------------------------------------------------------------------------

def raw_records(path):
    """Return a list of (key, raw text) for the records in a bib file.

    The raw text is the record exactly as written in the file, from the '@'
    to the closing brace, so that it can be copied without any change.
    """
    with open(path, encoding='utf-8') as fh:
        text = fh.read()
    out = []
    # re.split with a lookahead keeps the '@' at the start of each piece.
    for chunk in re.split(r'(?m)^(?=@)', text):
        m = re.match(r'@\w+\s*\{\s*([^,\s]+)\s*,', chunk)
        if m:
            out.append((m.group(1), chunk.rstrip() + '\n'))
    return out


def svst_category(filename):
    """Map an svst file name to (year, suffix) for the staff files.

    svst-2024-ref.bib -> ('2024', '-ref'); svst-unpublished-ref.bib ->
    ('unpublished', '-ref'); svst-1999.bib -> ('1999', '').
    Returns None for other files (e.g. svst-0.6m-ref.bib).
    """
    m = re.match(r'^svst-(\d{4}|unpublished)(-ref|-sci)?\.bib$', filename)
    return (m.group(1), m.group(2) or '') if m else None


def svst_index():
    """Index the records of the svst-*.bib files.

    Returns a dict from identifier (lower case: key, DOI, 'arxiv:<id>') to
    (key, raw text, year, suffix).
    """
    index = {}
    for name in sorted(os.listdir(BIB_DIR)):
        cat = svst_category(name)
        if not cat:
            continue
        path = os.path.join(BIB_DIR, name)
        raws = dict(raw_records(path))
        for rec in cp.parse_bib_file(path):
            entry = (rec['key'], raws[rec['key']]) + cat
            ids = [rec['key']]
            if rec['fields'].get('doi'):
                ids.append(rec['fields']['doi'])
            axid = cp.arxiv_id_of(rec)
            if axid:
                ids.append('arxiv:' + axid)
            for i in ids:
                index.setdefault(i.lower(), entry)
    return index


# ---------------------------------------------------------------------------
# ORCID and ADS
# ---------------------------------------------------------------------------

def orcid_get(web, orcid, what):
    """Get a section ('person', 'works') of a public ORCID record as JSON."""
    r = web.session.get(f'{ORCID_API}/{orcid}/{what}',
                        headers={'Accept': 'application/json'}, timeout=60)
    r.raise_for_status()
    return r.json()


def orcid_name(web, orcid):
    """The person's name as given in the ORCID record ('Given Family')."""
    try:
        name = orcid_get(web, orcid, 'person').get('name') or {}
    except Exception:
        return orcid
    given = (name.get('given-names') or {}).get('value', '')
    family = (name.get('family-name') or {}).get('value', '')
    return (given + ' ' + family).strip() or orcid


def orcid_works(web, orcid):
    """The works of an ORCID record, as a list of dicts.

    Each dict has 'title' and 'ids', a list of ADS-searchable identifiers
    ('10.1051/...', 'arXiv:2101.01234', '2021A&A...650A..10X').
    """
    works = []
    for group in orcid_get(web, orcid, 'works').get('group', []):
        ids = set()
        for ext in (group.get('external-ids') or {}).get('external-id', []):
            kind = (ext.get('external-id-type') or '').lower()
            value = (ext.get('external-id-value') or '').strip()
            if not value:
                continue
            if kind == 'doi':
                # ORCID sometimes stores DOIs as URLs.
                ids.add(re.sub(r'^https?://(dx\.)?doi\.org/', '', value, flags=re.I))
            elif kind == 'arxiv':
                ids.add('arXiv:' + re.sub(r'^arxiv:', '', value, flags=re.I))
            elif kind == 'bibcode':
                ids.add(value)
        summary = (group.get('work-summary') or [{}])[0]
        title = ((summary.get('title') or {}).get('title') or {}).get('value', '')
        works.append({'title': title, 'ids': sorted(ids)})
    return works


ADS_FIELDS = 'bibcode,identifier,doi,doctype,property,year,title'


def ads_docs(web, query):
    """All ADS records matching a query (with the fields we need)."""
    docs, _ = cp.ads_search_all(web, query, extra={'fl': ADS_FIELDS})
    return docs


def ads_by_identifiers(web, ids):
    """Look up identifiers in ADS; return the matching ADS records."""
    docs = []
    ids = sorted(set(ids))
    for i in range(0, len(ids), 40):
        part = ids[i:i + 40]
        query = 'identifier:(' + ' OR '.join('"' + x.replace('"', '') + '"'
                                             for x in part) + ')'
        docs += ads_docs(web, query)
    return docs


def doc_ids(doc):
    """All identifiers of an ADS record, in lower case."""
    ids = {doc['bibcode'].lower()}
    for x in doc.get('identifier', []) + doc.get('doi', []):
        x = x.lower()
        if x.startswith('10.48550/arxiv.'):          # arXiv's own DOI
            x = 'arxiv:' + x[len('10.48550/arxiv.'):]
        ids.add(x)
    return ids


def ads_category(doc):
    """(year, suffix) for an ADS record that is not in the svst files.

    Follows the rules of the svst files: refereed journal articles go in
    -ref, arXiv-only preprints in unpublished-ref, everything else in -sci.
    """
    if doc.get('doctype') == 'eprint':
        return ('unpublished', '-ref')
    refereed = 'REFEREED' in doc.get('property', [])
    if refereed and doc.get('doctype') == 'article':
        return (doc.get('year', ''), '-ref')
    return (doc.get('year', ''), '-sci')


def ads_bibtex_many(web, bibcodes):
    """ADS BibTeX for several bibcodes, formatted in the svst layout.

    Returns a dict bibcode -> record text.
    """
    out = {}
    bibcodes = list(bibcodes)
    for i in range(0, len(bibcodes), 100):
        r = web.session.post(f'{cp.ADS_API}/export/bibtex',
                             json={'bibcode': bibcodes[i:i + 100]},
                             headers={'Authorization': 'Bearer ' + web.ads_token},
                             timeout=120)
        r.raise_for_status()
        for rec in cp.parse_bib_text(r.json().get('export', '')):
            out[rec['key']] = cp.format_record(rec) + '\n'
    return out


# ---------------------------------------------------------------------------
# One person
# ---------------------------------------------------------------------------

def read_exclusions(folder):
    """Bibcodes/keys listed in exclude.txt, in lower case."""
    path = os.path.join(folder, 'exclude.txt')
    if not os.path.exists(path):
        return set()
    with open(path, encoding='utf-8') as fh:
        return {line.split('#')[0].strip().lower() for line in fh
                if line.split('#')[0].strip()}


def existing_records(folder):
    """Records already in the person's staff files: key -> (raw, year, suffix)."""
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        m = re.match(r'^(\d{4}|unpublished)(-ref|-sci)?\.bib$', name)
        if m:
            for key, raw in raw_records(os.path.join(folder, name)):
                out[key] = (raw, m.group(1), m.group(2) or '')
    return out


def write_if_changed(path, text):
    """Write text to path unless the file already has exactly that content."""
    if os.path.exists(path):
        with open(path, encoding='utf-8') as fh:
            if fh.read() == text:
                return False
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return True


def update_person(web, orcid, svst):
    """Collect one person's publications and write their staff files.

    Returns a dict with numbers and lists for the report.
    """
    folder = os.path.join(STAFF_DIR, orcid)
    os.makedirs(folder, exist_ok=True)
    excluded = read_exclusions(folder)
    old = existing_records(folder)

    # 1. ADS records with the iD, and the ADS records of the ORCID works.
    docs = {d['bibcode']: d for d in ads_docs(web, f'orcid:{orcid}')}
    n_ads = len(docs)
    works = orcid_works(web, orcid)
    work_ids = [i for w in works for i in w['ids']]
    # An identifier in an ORCID record can be wrong (e.g. the DOI of
    # another paper), so an ADS record found through a work is only used
    # if its title resembles the work's title. Mismatches are reported.
    mismatched = []
    for d in ads_by_identifiers(web, work_ids):
        ids = doc_ids(d)
        titles = [w['title'] for w in works
                  if any(i.lower() in ids for i in w['ids'])]
        ads_title = (d.get('title') or [''])[0]
        if titles and all(t and cp.title_similarity(t, ads_title) < MIN_TITLE_SIMILARITY
                          for t in titles):
            if d['bibcode'] not in docs:
                mismatched.append((titles[0], d['bibcode'], ads_title))
            continue
        docs.setdefault(d['bibcode'], d)

    # ORCID works that no ADS record matches (for the report).
    known = set()
    for d in docs.values():
        known |= doc_ids(d)
    not_in_ads = [w for w in works
                  if not any(i.lower() in known for i in w['ids'])]

    # 2. Drop arXiv-only records whose arXiv ID also belongs to another
    #    (published) record in the list: ADS sometimes keeps both.
    published_arxiv = set()
    for d in docs.values():
        if d.get('doctype') != 'eprint':
            published_arxiv |= {i for i in doc_ids(d) if i.startswith('arxiv:')}
    for b in [b for b, d in docs.items() if d.get('doctype') == 'eprint'
              and {i for i in doc_ids(d) if i.startswith('arxiv:')} & published_arxiv]:
        del docs[b]

    # 3. Choose the record text for each publication.
    chosen = {}          # key -> (raw, year, suffix, source)
    to_fetch = []
    for b, d in sorted(docs.items()):
        ids = doc_ids(d)
        if ids & excluded:
            continue
        hit = next((svst[i] for i in sorted(ids) if i in svst), None)
        if hit:
            key, raw, year, suffix = hit
            if key.lower() not in excluded:
                chosen[key] = (raw, year, suffix, 'svst')
        elif b in old:
            chosen[b] = old[b] + ('kept',)
        else:
            to_fetch.append(b)
    fetched = ads_bibtex_many(web, to_fetch) if to_fetch else {}
    for b in to_fetch:
        if b in fetched:
            chosen[b] = (fetched[b],) + ads_category(docs[b]) + ('ADS',)

    # 4. Write the files: one per (year, suffix), records in key order.
    files = {}
    for key, (raw, year, suffix, _) in chosen.items():
        files.setdefault(f'{year}{suffix}.bib', []).append((key, raw))
    changed = []
    for name, recs in sorted(files.items()):
        text = '\n' + '\n'.join(raw for _, raw in sorted(recs))
        if write_if_changed(os.path.join(folder, name), text):
            changed.append(name)
    # Remove year files that no longer have any records.
    for name in os.listdir(folder):
        if re.match(r'^(\d{4}|unpublished)(-ref|-sci)?\.bib$', name) and name not in files:
            os.remove(os.path.join(folder, name))
            changed.append(name + ' (removed)')

    # Works without a matching identifier are only worth reporting if no
    # publication on the page has a similar title (an ORCID record often
    # has extra copies of a work without identifiers).
    page_titles = [cp.parse_bib_text(raw)[0]['fields'].get('title', '')
                   for raw, _, _, _ in chosen.values()]
    not_in_ads = [w for w in not_in_ads
                  if not any(cp.title_similarity(w['title'], t) >= MIN_TITLE_SIMILARITY
                             for t in page_titles)]

    # The name, for the page title (read by staff2html.pro).
    name = orcid_name(web, orcid)
    write_if_changed(os.path.join(folder, 'name.txt'), name + '\n')

    sources = [c[3] for c in chosen.values()]
    return {'orcid': orcid, 'name': name,
            'n_ads': n_ads, 'n_works': len(works), 'n_total': len(chosen),
            'n_svst': sources.count('svst'), 'n_kept': sources.count('kept'),
            'new': sorted(b for b in to_fetch if b in fetched),
            'removed': sorted(k for k in old if k not in chosen),
            'not_in_ads': not_in_ads, 'mismatched': mismatched,
            'changed': changed}


# ---------------------------------------------------------------------------
# Main program
# ---------------------------------------------------------------------------

def read_pages_file():
    """ORCID iDs listed in staff_pages.txt (first word of each line)."""
    ids = []
    with open(PAGES_FILE, encoding='utf-8') as fh:
        for line in fh:
            word = line.split('#')[0].strip().split()
            if word:
                if not ORCID_RE.match(word[0]):
                    sys.exit(f'Not an ORCID iD in {PAGES_FILE}: {word[0]}')
                ids.append(word[0])
    return ids


def report_lines(results, today):
    lines = [f'# Staff publication pages, {today}', '']
    for r in results:
        lines += [f"## {r['name']} ({r['orcid']})", '',
                  f"- {r['n_total']} publications: {r['n_svst']} from the svst files, "
                  f"{r['n_kept']} kept from the staff files, {len(r['new'])} new from ADS.",
                  f"- Found in ADS by ORCID iD: {r['n_ads']}; works in the ORCID record: "
                  f"{r['n_works']}."]
        if r['new']:
            lines.append('- New: ' + ', '.join(r['new']))
        if r['removed']:
            lines.append('- No longer found (removed): ' + ', '.join(r['removed']))
        if r['not_in_ads']:
            lines.append("- ORCID works not found in ADS and not on the page (no publication with a similar title):")
            for w in r['not_in_ads']:
                lines.append(f"  - {w['title'] or '(no title)'}"
                             + (f" [{', '.join(w['ids'])}]" if w['ids'] else ' [no identifier]'))
        if r['mismatched']:
            lines.append('- ORCID works whose identifier points to an ADS record with '
                         'another title (not used; check the ORCID record):')
            for wt, b, at in r['mismatched']:
                lines.append(f'  - "{wt}" -> {b} "{at}"')
        lines.append('- Changed files: ' + (', '.join(r['changed']) or 'none'))
        lines.append('')
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--only', metavar='ORCID', help='update only this ORCID iD')
    args = ap.parse_args()

    ids = [args.only] if args.only else read_pages_file()
    web = cp.Web()
    svst = svst_index()
    results = [update_person(web, orcid, svst) for orcid in ids]

    today = datetime.date.today().isoformat()
    text = '\n'.join(report_lines(results, today)) + '\n'
    print(text)
    os.makedirs(os.path.join(cp.OUT_DIR, 'reports'), exist_ok=True)
    with open(os.path.join(cp.OUT_DIR, 'reports', f'staff-{today}.md'), 'w',
              encoding='utf-8') as fh:
        fh.write(text)


if __name__ == '__main__':
    main()
