#!/usr/bin/env python3
"""
check_publications.py -- Weekly status check of unpublished/preprint records.

This script READS the svst-*.bib files in this directory and asks several
online sources whether the papers have made progress (submitted -> accepted
-> published online -> published with volume and pages). It never changes
the bib files. Instead it writes a report that lists, for each record with
news, what was found and which changes are proposed. The changes are then
applied by hand (or with Claude's help).

Records that are checked:
  * Every record in svst-unpublished-ref.bib and svst-unpublished-sci.bib.
  * Records in the year files (svst-<year>.bib, -ref, -sci) whose key is an
    arXiv bibcode (e.g. 2024arXiv241108801H), to see whether a published
    version with a journal bibcode has appeared. Only the last
    LOOKBACK_YEARS years are checked, unless --all-years is given.

Sources:
  * arXiv API   : the authors' own comment ("Accepted in A&A"), journal_ref
                  and DOI.
  * ADS API     : whether ADS has a journal record, merged with the arXiv
                  record or not. Needs the token in ~/.ads/dev_key.
  * Crossref API: whether the journal has registered a DOI, and whether
                  volume and pages are known yet. This replaces looking at
                  the journals' own "forthcoming"/"advance articles" pages,
                  which block scripts.

Output (in OUT_DIR):
  * reports/<date>.md   : human-readable report.
  * reports/<date>.json : the same information in machine-readable form.
  * state.json          : what was found last time, so the report can say
                          which findings are new since the previous run.

Output in this directory (BIB_DIR, not in git):
  * review.html         : the discovery candidates as a page where each paper
                          can be marked add / reject / wait, with comments.

Usage:
  python3 check_publications.py               # normal weekly run
  python3 check_publications.py --all-years   # also old year files
  python3 check_publications.py --only KEY    # check a single record (test)
  python3 check_publications.py --no-state    # do not update state.json
  python3 check_publications.py --discovery-only  # only look for new papers
  python3 check_publications.py --bibtex BIBCODE  # print an ADS record in
                                                  # the layout of the bib files

Python notes for the reader (the author of the bib files is not a regular
Python programmer):
  * A "dict" is like an IDL hash: d['key'] = value.
  * A "list" is like an IDL list: lst.append(x) adds an element.
  * "re" is Python's regular expression module (like IDL's stregex).
  * f"text {x}" is a format string: {x} is replaced by the value of x.
  * "for a, b in zip(x, y)" loops over two lists in parallel.
  * try/except catches errors (like IDL's catch).
"""

import argparse
import datetime
import difflib
import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# The directory with the bib files: the directory this script lives in.
BIB_DIR = os.path.dirname(os.path.abspath(__file__))

# Where reports and the state file are written. /scratch is shared between
# the servers (unlike /tmp).
OUT_DIR = '/scratch/mats/Claude/publications-database'

# How many years back to look in the year files for arXiv-keyed records.
LOOKBACK_YEARS = 3

# Identify the script to the web services. (No personal information.)
USER_AGENT = 'svst-publication-status-checker/1.0 (python-requests)'

# Where the ADS API token is stored.
ADS_TOKEN_FILE = os.path.expanduser('~/.ads/dev_key')

ADS_API = 'https://api.adsabs.harvard.edu/v1'
ARXIV_API = 'https://export.arxiv.org/api/query'
CROSSREF_API = 'https://api.crossref.org/works'

# Two titles are considered the same paper if their similarity (0..1) is at
# least this large. Titles sometimes change a little between the arXiv
# version and the published version.
TITLE_MATCH = 0.85

# Publication stages, in increasing order. The numbers let us compare
# stages with < and >.
PREPRINT, SUBMITTED, ACCEPTED, ONLINE, PUBLISHED = 0, 1, 2, 3, 4
STAGE_NAMES = {PREPRINT: 'preprint', SUBMITTED: 'submitted',
               ACCEPTED: 'accepted ("In press")',
               ONLINE: 'published online (DOI, no volume/pages yet)',
               PUBLISHED: 'published (volume and pages)'}

# ADS journal abbreviations (bibstems) -> the AASTeX journal macros used in
# the bib files (the same macros that expand_journal in bib2html.pro knows).
BIBSTEM_TO_MACRO = {
    'A&A': r'\aap', 'A&AS': r'\aaps', 'A&ARv': r'\aapr', 'AJ': r'\aj',
    'ApJ': r'\apj', 'ApJL': r'\apjl', 'ApJS': r'\apjs', 'ApOpt': r'\ao',
    'ApSS': r'\apss', 'JGRA': r'\jgr', 'JQSRT': r'\jqsrt',
    'MNRAS': r'\mnras', 'Natur': r'\nat', 'NewA': r'\na',
    'NewAR': r'\nar', 'PASJ': r'\pasj', 'PASP': r'\pasp',
    'SoPh': r'\solphys', 'SSRv': r'\ssr', 'PhRvL': r'\prl',
}

# Crossref journal names -> journal macros (used when ADS has nothing yet).
JOURNAL_NAME_TO_MACRO = {
    'astronomy & astrophysics': r'\aap',
    'astronomy and astrophysics': r'\aap',
    'the astrophysical journal': r'\apj',
    'the astrophysical journal letters': r'\apjl',
    'the astrophysical journal supplement series': r'\apjs',
    'monthly notices of the royal astronomical society': r'\mnras',
    'solar physics': r'\solphys',
    'space science reviews': r'\ssr',
    'nature': r'\nat',
    'the astronomical journal': r'\aj',
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def tex_to_text(s):
    """Convert TeX markup (accents, braces, ~) to plain Unicode text.

    Uses the pylatexenc package (the same one bib2html.pro uses) if it is
    installed; otherwise just removes braces and backslash commands.
    """
    if not s:
        return ''
    try:
        from pylatexenc.latex2text import LatexNodes2Text
        s = LatexNodes2Text().latex_to_text(s)
    except Exception:
        s = re.sub(r'\\[a-zA-Z]+\s*', '', s)
        s = s.replace('{', '').replace('}', '').replace('~', ' ')
    return ' '.join(s.split())      # Collapse all whitespace to single spaces


def normalize_title(s):
    """Lower-case, Unicode-cleaned title with only letters/digits/spaces.

    Used to compare titles from different sources.
    """
    s = tex_to_text(s).lower()
    s = re.sub(r'[^\w\s]', ' ', s)   # Replace punctuation with spaces
    return ' '.join(s.split())


def title_similarity(a, b):
    """A number between 0 (nothing in common) and 1 (identical)."""
    return difflib.SequenceMatcher(None, normalize_title(a),
                                   normalize_title(b)).ratio()


def split_authors(author_field):
    """Split a BibTeX author field on ' and ' outside braces."""
    names, depth, current = [], 0, ''
    i = 0
    while i < len(author_field):
        c = author_field[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        if depth == 0 and author_field[i:i + 5] == ' and ':
            names.append(current)
            current = ''
            i += 5
            continue
        current += c
        i += 1
    names.append(current)
    return [' '.join(n.split()) for n in names if n.strip()]


def first_author_lastname(author_field):
    """Last name of the first author, as plain text ('' if unknown).

    Handles both 'Last, First' and 'First Last' forms.
    """
    names = split_authors(author_field or '')
    if not names:
        return ''
    name = names[0]
    if ',' in name:
        last = name.split(',')[0]
    elif name.startswith('{'):
        last = name                  # '{Collaboration Name}' etc.
    else:
        last = name.split()[-1]
    return tex_to_text(last)


def arxiv_id_of(entry):
    """The arXiv identifier of a record, e.g. '2611.22753', or None.

    Taken from the eprint field if present, otherwise from an arXiv-style
    bibcode key such as 2026arXiv261122753S or 2014arXiv1410.5354K.
    """
    eprint = entry['fields'].get('eprint', '')
    if eprint:
        return eprint.replace('arXiv:', '').strip()
    m = re.match(r'^\d{4}arXiv(.+)[A-Z.]$', entry['key'])
    if m:
        s = m.group(1)
        return s if '.' in s else s[:4] + '.' + s[4:]
    return None


def is_arxiv_doi(doi):
    return doi.lower().startswith('10.48550/')


def aanda_forthcoming_pdf(doi):
    """Construct the URL of A&A's 'forthcoming' pdf from an A&A DOI.

    Example: 10.1051/0004-6361/202660773 ->
             https://www.aanda.org/articles/aa/pdf/forth/aa60773-26.pdf
    The URL cannot be verified from the script (aanda.org blocks scripts).
    """
    m = re.match(r'^10\.1051/0004-6361/(\d{4})(\d+)$', doi or '')
    if not m:
        return None
    year, number = m.groups()
    return f'https://www.aanda.org/articles/aa/pdf/forth/aa{number}-{year[2:]}.pdf'


# ---------------------------------------------------------------------------
# Reading the bib files
# ---------------------------------------------------------------------------

def parse_bib_file(path):
    """Read a .bib file and return a list of records.

    Each record is a dict with:
      'type'   : entry type in lower case, e.g. 'article'
      'key'    : the citation key (bibtag)
      'fields' : dict of field name (lower case) -> raw value (TeX kept,
                 outer braces/quotes removed, whitespace collapsed)
      'file'   : the file name
    This is a small parser written for the files in this directory (ADS
    style). It handles values in "..." or {...} (with nested braces) and bare
    values such as numbers and month macros.
    """
    with open(path, encoding='utf-8') as f:
        text = f.read()
    return parse_bib_text(text, os.path.basename(path))


def parse_bib_text(text, filename=''):
    """Parse BibTeX text (see parse_bib_file); filename is just stored."""
    records = []
    # Each record starts with '@' at the beginning of a line.
    for chunk in re.split(r'\n(?=@)', '\n' + text):
        m = re.match(r'\s*@(\w+)\s*\{\s*([^,\s]+)\s*,', chunk)
        if not m:
            continue
        rtype, key = m.group(1).lower(), m.group(2)
        body = chunk[m.end():]
        fields = {}
        pos = 0
        # Find 'name = ' and then read the value that follows.
        field_re = re.compile(r'\s*([A-Za-z][\w-]*)\s*=\s*')
        while True:
            fm = field_re.search(body, pos)
            if not fm:
                break
            name = fm.group(1).lower()
            i = fm.end()
            if i >= len(body):
                break
            if body[i] in '{"':
                # Read until the matching closing brace or quote. Braces
                # inside the value are counted so nested {..} work.
                closer = '}' if body[i] == '{' else '"'
                depth, j = 0, i + 1
                while j < len(body):
                    c = body[j]
                    if c == '{':
                        depth += 1
                    elif c == '}' and depth > 0:
                        depth -= 1
                    elif c == closer and depth == 0:
                        break
                    j += 1
                value = body[i + 1:j]
                pos = j + 1
            else:
                # Bare value: up to the next comma or newline.
                j = i
                while j < len(body) and body[j] not in ',\n}':
                    j += 1
                value = body[i:j]
                pos = j
            fields[name] = ' '.join(value.split())
        records.append({'type': rtype, 'key': key, 'fields': fields,
                        'file': filename})
    return records


# Entry type names as written in the bib files.
TYPE_NAMES = {'article': 'Article', 'inproceedings': 'InProceedings',
              'phdthesis': 'PhdThesis', 'mastersthesis': 'MastersThesis',
              'inbook': 'InBook', 'incollection': 'InCollection',
              'misc': 'Misc', 'book': 'Book', 'techreport': 'TechReport',
              'proceedings': 'Proceedings', 'unpublished': 'Unpublished'}

MONTHS = {'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep',
          'oct', 'nov', 'dec'}


def format_record(rec, width=80):
    """Write a record in the layout used in the svst-*.bib files.

    Example:
      @Article{2026SoPh..301..155A,
        author       = "Asensio Ramos, A.",
        year         = 2026,
        ...
      }
    Values are quoted, except plain numbers and month abbreviations. Long
    values are wrapped with continuation lines indented under the value.
    """
    out = [f"@{TYPE_NAMES.get(rec['type'], rec['type'].capitalize())}{{{rec['key']},"]
    indent = ' ' * 18
    for name, value in rec['fields'].items():
        if name == 'archiveprefix':
            name = 'archivePrefix'
        elif name == 'primaryclass':
            name = 'primaryClass'
        if re.fullmatch(r'\d+', value) or value.lower() in MONTHS:
            text = value
        else:
            text = '"' + value + '"'
        head = f'  {name:<13}= ' if len(name) < 13 else f'  {name}= '
        # Wrap the value at word boundaries.
        line, lines = head, []
        for word in text.split(' '):
            if len(line) + 1 + len(word) > width and line.strip() not in ('', head.strip()):
                lines.append(line.rstrip())
                line = indent + word
            else:
                line = line + word if line.endswith(('= ', ' ')) else line + ' ' + word
        lines.append(line.rstrip())
        out.extend(lines[:-1])
        out.append(lines[-1] + ',')
    out[-1] = out[-1].rstrip(',')
    out.append('}')
    return '\n'.join(out)


def records_to_check(all_years, only_key):
    """Collect the records that should be checked (see module docstring).

    Returns two things: the list of records to check, and a dict of ALL keys
    in the database (key -> file name). The latter is used to recognize a
    "published version" that is in fact already a separate record.
    """
    this_year = datetime.date.today().year
    selected = []
    all_keys = {}

    names = sorted(os.listdir(BIB_DIR))
    for name in names:
        m = re.match(r'^svst-(\d{4}|unpublished)(-ref|-sci)?\.bib$', name)
        if not m:
            continue                 # E.g. the 0.6m files are skipped
        year_part = m.group(1)
        for rec in parse_bib_file(os.path.join(BIB_DIR, name)):
            all_keys[rec['key']] = name
            if only_key and rec['key'] != only_key:
                continue
            if year_part == 'unpublished':
                rec['scope'] = 'unpublished'
                selected.append(rec)
            elif re.match(r'^\d{4}arXiv', rec['key']):
                if all_years or int(year_part) >= this_year - LOOKBACK_YEARS:
                    rec['scope'] = 'year-file arXiv key'
                    selected.append(rec)
            elif '.tmp.' in rec['key']:
                # Temporary ADS bibcode (e.g. 2026NatAs.tmp..241D), given
                # to papers published online before they get a volume. ADS
                # replaces it later, so these are always checked.
                rec['scope'] = 'year-file temporary key'
                selected.append(rec)
    return selected, all_keys


def current_stage(rec):
    """The stage the record is at according to its own year field."""
    year = rec['fields'].get('year', '').strip().lower()
    if '.tmp.' in rec['key']:
        return ONLINE                # Temporary ADS key: no volume/pages yet
    if year.startswith('submitted'):
        return SUBMITTED
    if year.startswith('in press') or year.startswith('accepted'):
        return ACCEPTED
    if year.startswith('in prep'):
        return PREPRINT
    # A numeric year: a preprint if it is an arXiv record (or unpublished),
    # otherwise considered published.
    if rec['scope'] == 'unpublished' or 'arxiv' in rec['fields'].get('journal', '').lower():
        return PREPRINT
    return PUBLISHED


# ---------------------------------------------------------------------------
# Talking to the web services
# ---------------------------------------------------------------------------

class Web:
    """Wraps HTTP requests with a user agent, timeouts and polite pauses."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        self.ads_token = self._read_ads_token()
        self.last_arxiv = 0.0

    @staticmethod
    def _read_ads_token():
        for var in ('ADS_API_TOKEN', 'ADS_DEV_KEY'):
            if os.environ.get(var):
                return os.environ[var].strip()
        try:
            with open(ADS_TOKEN_FILE) as f:
                return f.read().strip()
        except OSError:
            sys.exit(f'Cannot read the ADS token from {ADS_TOKEN_FILE}')

    # --- ADS ---------------------------------------------------------------

    ADS_FIELDS = ('bibcode,bibstem,doi,pub,year,volume,issue,page,identifier,'
                  'property,doctype,pubdate,title,author')

    def ads_search(self, query, rows=10):
        """Run an ADS search; return a list of result dicts."""
        r = self.session.get(f'{ADS_API}/search/query',
                             params={'q': query, 'fl': self.ADS_FIELDS,
                                     'rows': rows},
                             headers={'Authorization': 'Bearer ' + self.ads_token},
                             timeout=60)
        r.raise_for_status()
        return r.json()['response']['docs']

    def ads_bibtex(self, bibcode):
        """Get ADS's own BibTeX export for a bibcode (as a string)."""
        r = self.session.post(f'{ADS_API}/export/bibtex',
                              json={'bibcode': [bibcode]},
                              headers={'Authorization': 'Bearer ' + self.ads_token},
                              timeout=60)
        r.raise_for_status()
        return r.json().get('export', '').strip()

    # --- arXiv -------------------------------------------------------------

    def arxiv_lookup(self, ids):
        """Look up several arXiv IDs; return dict id -> info dict.

        info contains 'comment', 'journal_ref', 'doi' and 'title'. arXiv asks
        for at most one request every 3 seconds, so IDs are sent in batches.
        """
        ns = {'a': 'http://www.w3.org/2005/Atom',
              'x': 'http://arxiv.org/schemas/atom'}
        result = {}
        ids = sorted(set(ids))
        for start in range(0, len(ids), 50):
            batch = ids[start:start + 50]
            wait = 3.0 - (time.time() - self.last_arxiv)
            if wait > 0:
                time.sleep(wait)
            r = self.session.get(ARXIV_API,
                                 params={'id_list': ','.join(batch),
                                         'max_results': len(batch)},
                                 timeout=60)
            self.last_arxiv = time.time()
            r.raise_for_status()
            root = ET.fromstring(r.content)
            for e in root.findall('a:entry', ns):
                # The entry id is e.g. http://arxiv.org/abs/2611.22753v2
                abs_id = e.findtext('a:id', '', ns).rsplit('/abs/', 1)[-1]
                abs_id = re.sub(r'v\d+$', '', abs_id)

                def txt(tag):
                    return ' '.join((e.findtext(tag, '', ns) or '').split())
                result[abs_id] = {'comment': txt('x:comment'),
                                  'journal_ref': txt('x:journal_ref'),
                                  'doi': txt('x:doi'),
                                  'title': txt('a:title')}
        return result

    # --- Crossref ----------------------------------------------------------

    def crossref_doi(self, doi):
        """Crossref metadata for a DOI, or None if Crossref does not know it."""
        r = self.session.get(f'{CROSSREF_API}/{doi}', timeout=60)
        time.sleep(0.2)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()['message']

    def crossref_search(self, title, lastname, from_year):
        """Search Crossref for a journal article by title and first author."""
        params = {'query.bibliographic': tex_to_text(title), 'rows': 5,
                  'filter': f'type:journal-article,from-pub-date:{from_year}'}
        if lastname:
            params['query.author'] = lastname
        r = self.session.get(CROSSREF_API, params=params, timeout=60)
        time.sleep(0.2)
        r.raise_for_status()
        return r.json()['message']['items']


# ---------------------------------------------------------------------------
# Interpreting what the sources say
# ---------------------------------------------------------------------------

def crossref_summary(msg):
    """Extract the interesting bits of a Crossref record into a small dict."""
    def first(lst):
        return html.unescape(lst[0]) if lst else ''

    # 'issued' is the earliest publication date (online or print).
    issued = (msg.get('issued', {}).get('date-parts') or [[None]])[0]
    journal = first(msg.get('container-title'))
    info = {
        'doi': msg.get('DOI', ''),
        'journal': journal,
        'title': first(msg.get('title')),
        'volume': msg.get('volume', ''),
        'issue': msg.get('issue', ''),
        'page': msg.get('page', '') or msg.get('article-number', ''),
        'issued': '-'.join(str(x) for x in issued if x),
        'url': msg.get('URL', ''),
    }
    info['stage'] = PUBLISHED if info['volume'] and info['page'] else ONLINE
    info['macro'] = JOURNAL_NAME_TO_MACRO.get(journal.lower(), '')
    return info


def ads_summary(doc):
    """Extract the interesting bits of an ADS search result."""
    bib = doc['bibcode']
    info = {
        'bibcode': bib,
        'bibstem': (doc.get('bibstem') or [''])[0],
        'pub': doc.get('pub', ''),
        'year': doc.get('year', ''),
        'volume': doc.get('volume', ''),
        'issue': doc.get('issue', ''),
        'page': (doc.get('page') or [''])[0],
        'doi': [d for d in doc.get('doi', []) if not is_arxiv_doi(d)],
        'refereed': 'REFEREED' in doc.get('property', []),
        'temporary': '.tmp.' in bib,    # e.g. 2026MNRAS.tmp..123X
        'title': (doc.get('title') or [''])[0],
    }
    if info['temporary'] or not (info['volume'] and info['page']):
        info['stage'] = ONLINE
    else:
        info['stage'] = PUBLISHED
    info['macro'] = BIBSTEM_TO_MACRO.get(info['bibstem'], '')
    return info


def arxiv_claims(info):
    """What the arXiv comment/journal_ref claims: a stage, or None."""
    if not info:
        return None
    text = f"{info.get('comment', '')} {info.get('journal_ref', '')}"
    if info.get('journal_ref'):
        return ACCEPTED   # At least accepted; volume/pages come from elsewhere
    if re.search(r'\b(accepted|in press|to appear|published)\b', text, re.I):
        return ACCEPTED
    if re.search(r'\bsubmitted\b', text, re.I):
        return SUBMITTED
    return None


def check_record(rec, web, arxiv_info, all_keys):
    """Gather evidence for one record and propose changes.

    Returns a dict with 'evidence' (list of strings), 'found_stage',
    'proposals' (list of strings), 'ads' (ADS journal record or None),
    'crossref' (Crossref record or None) and 'ads_bibtex'.
    """
    f = rec['fields']
    title = f.get('title', '')
    lastname = first_author_lastname(f.get('author', '') or f.get('editor', ''))
    axid = arxiv_id_of(rec)
    doi = f.get('doi', '')
    if is_arxiv_doi(doi):
        doi = ''                     # An arXiv DOI says nothing about a journal
    evidence = []
    stages = []
    ads_pub = None                   # ADS journal (non-arXiv) record
    cr = None                        # Crossref journal record

    # --- 1. arXiv: what do the authors say? ---------------------------------
    ax = arxiv_info.get(axid) if axid else None
    if axid and ax is None:
        evidence.append(f'arXiv {axid}: not found in the arXiv API')
    if ax:
        bits = []
        if ax['comment']:
            bits.append(f'comment "{ax["comment"]}"')
        if ax['journal_ref']:
            bits.append(f'journal_ref "{ax["journal_ref"]}"')
        if ax['doi']:
            bits.append(f'DOI {ax["doi"]}')
        evidence.append(f'arXiv {axid}: ' + ('; '.join(bits) if bits
                                             else 'no comment, journal_ref or DOI'))
        claim = arxiv_claims(ax)
        # For year-file records we only look for a published journal
        # version; a "submitted" comment there (e.g. a white paper submitted
        # to a funding agency) is not news.
        if claim is not None and rec['scope'] == 'unpublished':
            stages.append(claim)
        if ax['doi'] and not doi and not is_arxiv_doi(ax['doi']):
            doi = ax['doi']

    # --- 2. ADS: is there a journal record? ---------------------------------
    docs = []
    if axid:
        docs += web.ads_search(f'identifier:"arXiv:{axid}"')
    if doi:
        docs += web.ads_search(f'doi:"{doi}"')
    if '.tmp.' in rec['key']:
        # ADS keeps a replaced temporary bibcode as an alternative identifier.
        docs += web.ads_search(f'identifier:"{rec["key"]}"')
    candidates = [d for d in docs if 'arXiv' not in d['bibcode']]
    # Prefer final bibcodes over temporary ones (sorted() puts False first).
    candidates = sorted(candidates, key=lambda d: '.tmp.' in d['bibcode'])
    how = 'merged with the arXiv record / found by DOI'
    if not candidates and title and lastname:
        # Not merged: search by title words and first author, excluding arXiv.
        words = [w for w in normalize_title(title).split() if len(w) > 3][:8]
        if words:
            year = f.get('year', '')
            y0 = int(year) - 1 if year.isdigit() else datetime.date.today().year - 3
            q = (f'title:({" ".join(words)}) author:"^{lastname}" '
                 f'-bibstem:"arXiv" year:[{y0} TO {datetime.date.today().year + 1}]')
            hits = web.ads_search(q, rows=5)
            candidates = [d for d in hits
                          if title_similarity(title, (d.get('title') or [''])[0]) >= TITLE_MATCH]
            how = 'NOT merged with the arXiv record, found by title search'
    # A journal record that is already a separate record in the database is
    # a different publication (e.g. a proceedings version with the same
    # title), so it is mentioned but not used.
    # Their DOIs are remembered so that Crossref does not find them either.
    separate_dois = set()
    for d in candidates:
        if d['bibcode'] in all_keys and d['bibcode'] != rec['key']:
            evidence.append(f"ADS: {d['bibcode']} matches, but is already a separate "
                            f"record in {all_keys[d['bibcode']]}; ignored")
            separate_dois.update(x.lower() for x in d.get('doi', []))
    candidates = [d for d in candidates
                  if not (d['bibcode'] in all_keys and d['bibcode'] != rec['key'])]
    if candidates:
        ads_pub = ads_summary(candidates[0])
        stages.append(ads_pub['stage'])
        evidence.append(
            f"ADS: journal record {ads_pub['bibcode']} ({how}); "
            f"{ads_pub['pub']} {ads_pub['year']}, volume '{ads_pub['volume']}', "
            f"page '{ads_pub['page']}', refereed={ads_pub['refereed']}"
            + ('; TEMPORARY bibcode (will change)' if ads_pub['temporary'] else ''))
        if not doi and ads_pub['doi']:
            doi = ads_pub['doi'][0]
    else:
        evidence.append('ADS: no journal record found')

    # --- 3. Crossref: has the journal registered the paper? -----------------
    if doi:
        msg = web.crossref_doi(doi)
        if msg:
            cr = crossref_summary(msg)
        else:
            evidence.append(f'Crossref: DOI {doi} not (yet) registered')
    elif title:
        y = f.get('year', '')
        from_year = int(y) - 1 if y.isdigit() else datetime.date.today().year - 3
        for item in web.crossref_search(title, lastname, from_year):
            if item.get('DOI', '').lower() in separate_dois:
                continue
            if title_similarity(title, (item.get('title') or [''])[0]) >= TITLE_MATCH:
                cr = crossref_summary(item)
                break
    if cr:
        stages.append(cr['stage'])
        evidence.append(
            f"Crossref: DOI {cr['doi']} in {cr['journal']}, issued {cr['issued']}, "
            f"volume '{cr['volume']}', page/article '{cr['page']}'")
        if not doi:
            doi = cr['doi']

    found = max(stages) if stages else None
    result = {'evidence': evidence, 'found_stage': found, 'ads': ads_pub,
              'crossref': cr, 'doi': doi, 'proposals': [], 'ads_bibtex': ''}
    result['proposals'] = propose_changes(rec, result)

    # If a proper journal bibcode exists and the paper is published, fetch
    # ADS's BibTeX for it so the new fields can be copied from there.
    if ads_pub and not ads_pub['temporary'] and found == PUBLISHED:
        try:
            result['ads_bibtex'] = web.ads_bibtex(ads_pub['bibcode'])
        except requests.RequestException as err:
            evidence.append(f'ADS BibTeX export failed: {err}')
    return result


def propose_changes(rec, res):
    """Turn the evidence into a list of proposed edits (plain text).

    Follows the rules agreed with the maintainer:
      * the year field holds the status (Submitted / In press) until the
        paper is published, then the publication year;
      * add DOI and the A&A forthcoming pdf URL when available;
      * when published: change the key to the journal's ADS bibcode (keep
        eprint/archivePrefix/primaryClass), remove obsolete fields such as
        the forthcoming URL, move the record to svst-<year>-<ref|sci>.bib,
        and delete bibitems/<old key>.bib.
    """
    f = rec['fields']
    have = current_stage(rec)
    found = res['found_stage']
    ads, cr, doi = res['ads'], res['crossref'], res['doi']
    p = []

    # A DOI we did not have before (journal DOIs only).
    if doi and not is_arxiv_doi(doi) and f.get('doi', '') != doi:
        p.append(f'set doi = "{doi}"' + (f" (currently {f['doi']})" if f.get('doi') else ''))

    if found is None or found <= have and not p:
        return p

    macro = (ads or {}).get('macro') or (cr or {}).get('macro') or ''
    journal_now = f.get('journal', '')
    if macro and journal_now != macro and found >= ACCEPTED:
        p.append(f'set journal = "{macro}" (currently "{journal_now}")')

    if found == SUBMITTED and have < SUBMITTED:
        p.append('set year = "Submitted" (journal: see the arXiv comment)')
    elif found in (ACCEPTED, ONLINE) and have < ACCEPTED:
        p.append('set year = "In press"')

    if found == ONLINE:
        url = aanda_forthcoming_pdf(doi)
        if url and f.get('url', '') != url:
            p.append(f'set url = "{url}" (A&A forthcoming pdf, constructed from the DOI)')

    if found == PUBLISHED:
        src = ads if ads and ads['stage'] == PUBLISHED else cr
        year = (ads or {}).get('year') or (cr or {}).get('issued', '')[:4]
        p.append(f'set year = {year}')
        if src.get('volume'):
            p.append(f"set volume = {src['volume']}")
        if src.get('page'):
            p.append(f"set pages = \"{src['page']}\"")
        if 'aanda.org/articles/aa/pdf/forth' in f.get('url', ''):
            p.append('remove url (obsolete forthcoming pdf)')
        if ads and not ads['temporary'] and ads['bibcode'] != rec['key']:
            p.append(f"change key {rec['key']} -> {ads['bibcode']} "
                     f"and adsurl -> https://ui.adsabs.harvard.edu/abs/{ads['bibcode']}; "
                     f"keep eprint/archivePrefix/primaryClass")
            p.append(f"delete bibitems/{rec['key']}.bib")
        elif not ads:
            p.append('ADS has no journal record yet: keep the key for now')
        # The file the record belongs in: same kind (-ref, -sci or plain)
        # as now, but for the publication year. Records from the
        # unpublished files are -ref unless they come from the -sci file.
        m = re.match(r'^svst-(\d{4}|unpublished)(-ref|-sci)?\.bib$', rec['file'])
        kind = m.group(2) or ('-ref' if m.group(1) == 'unpublished' else '')
        target = f'svst-{year}{kind}.bib'
        if target != rec['file']:
            p.append(f'move the record from {rec["file"]} to {target}')
    return p


# ---------------------------------------------------------------------------
# Report writing
# ---------------------------------------------------------------------------

def short_citation(rec):
    f = rec['fields']
    last = first_author_lastname(f.get('author', '') or f.get('editor', ''))
    n = len(split_authors(f.get('author', '')))
    who = last + (' et al.' if n > 2 else (' and ' + first_author_lastname(
        ' and '.join(split_authors(f.get('author', ''))[1:])) if n == 2 else ''))
    return f'{who}, "{tex_to_text(f.get("title", ""))}"'


def fingerprint(res):
    """A compact summary used to tell whether findings changed since last run."""
    return json.dumps({'stage': res['found_stage'], 'proposals': res['proposals'],
                       'evidence': res['evidence']}, sort_keys=True)


def write_report(checked, state, today, discovery=None, seen=()):
    """Write the Markdown and JSON reports; return their paths."""
    os.makedirs(os.path.join(OUT_DIR, 'reports'), exist_ok=True)
    md_path = os.path.join(OUT_DIR, 'reports', f'{today}.md')
    json_path = os.path.join(OUT_DIR, 'reports', f'{today}.json')

    # Records without proposed changes are listed (with their evidence) only
    # the first time, or when what the sources say has changed. After that
    # they are only counted.
    new, pending, quiet_changed, quiet, errors = [], [], [], [], []
    for rec, res in checked:
        if 'error' in res:
            errors.append((rec, res))
        elif not res['proposals']:
            if state.get(rec['key']) != fingerprint(res):
                quiet_changed.append((rec, res))
            else:
                quiet.append((rec, res))
        elif state.get(rec['key']) != fingerprint(res):
            new.append((rec, res))
        else:
            pending.append((rec, res))

    lines = [f'# Publication status check {today}', '',
             f'Checked {len(checked)} records: {len(new)} with new findings, '
             f'{len(pending)} with earlier findings not yet applied, '
             f'{len(quiet_changed)} with changed information but nothing to update, '
             f'{len(quiet)} without news (not listed), {len(errors)} with errors.', '']

    def section(title, items, full=True):
        if not items:
            return
        lines.append(f'## {title}')
        lines.append('')
        for rec, res in items:
            f = rec['fields']
            lines.append(f"### {rec['key']}")
            lines.append('')
            lines.append(f"{short_citation(rec)}")
            lines.append('')
            lines.append(f"- File: `{rec['file']}`; journal `{f.get('journal', '')}`, "
                         f"year `{f.get('year', '')}`, doi `{f.get('doi', '')}`")
            if not full:
                lines.append('- Proposed: ' + '; '.join(res['proposals']))
                lines.append('')
                continue
            if 'error' in res:
                lines.append(f"- ERROR: {res['error']}")
                lines.append('')
                continue
            stage = res['found_stage']
            lines.append(f"- Record says: {STAGE_NAMES[current_stage(rec)]}; "
                         f"sources say: {STAGE_NAMES[stage] if stage is not None else 'nothing'}")
            lines.append('- Evidence:')
            lines.extend([f'  - {e}' for e in res['evidence']])
            lines.append('- Proposed changes:')
            lines.extend([f'  - {p}' for p in res['proposals']] or ['  - none'])
            if res['ads_bibtex']:
                lines.extend(['- ADS BibTeX of the published version:', '',
                              '```bibtex', res['ads_bibtex'], '```'])
            lines.append('')

    section('New findings since the last run', new)
    section('Earlier findings, not yet applied', pending, full=False)
    section('Errors', errors)
    section('Changed information, nothing to update (shown once)', quiet_changed)

    if discovery is not None:
        lines.append('')
        lines.extend(discovery_lines(discovery, set(seen)))

    with open(md_path, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')

    data = [{'key': rec['key'], 'file': rec['file'], 'scope': rec['scope'],
             'fields': rec['fields'], 'result': res} for rec, res in checked]
    with open(json_path, 'w', encoding='utf-8') as fh:
        json.dump({'date': today, 'records': data,
                   'candidates': discovery or []}, fh, indent=1,
                  ensure_ascii=False)
    return md_path, json_path


# ---------------------------------------------------------------------------
# Discovery of new publications
# ---------------------------------------------------------------------------
#
# Four kinds of ADS searches find candidate publications from
# DISCOVERY_FROM_YEAR onwards:
#   1. Papers by current and former ISP staff (isp_staff.txt), found by
#      ORCID iD or name, within the years the person was at ISP (see
#      _staff_author_index for the details).
#   2. Papers whose acknowledgements contain the SST acknowledgement text
#      (ACK_PHRASES).
#   3. Papers whose full text mentions the telescope or its instruments
#      (FULLTEXT_PHRASES).
#   4. Papers citing the CORE_PAPERS or the SECONDARY_PAPERS.
# Everything already in the database is removed, and so is everything in
# discovery_decisions.txt marked "not relevant". The rest is sorted into
# tiers. Calibration against the database (2026-12-14, papers since 2024):
#   acknowledgement match        97% of the hits were in the database
#   ISP author                   92%
#   full text mention + citation 57%  (24% without ack/staff)
#   full text mention only       17%
#   citation only                 0%  -> not listed at all
# Since then, the arXiv LaTeX source is also read, to see WHERE the SST is
# mentioned (data sections, figure captions); see fulltext_signals() and
# the calibration in candidate_tier().
# Tier 1 "likely":   acknowledgement or ISP author.
# Tier 2 "possible": SST/instrument mentioned, or a core paper cited, in a
#                    data section or a figure caption.
# Tier 3 "unlikely": full-text mention only, or no arXiv source to check.

DISCOVERY_FROM_YEAR = 2024
# The "likely" searches (ISP author, acknowledgement) are cheap and precise,
# so they go back to the year the SST was installed.
LIKELY_FROM_YEAR = 1985

# Papers with data from the SVST (Swedish Vacuum Solar Telescope, the SST's
# predecessor 1985-2000) are found by full-text search for these phrases.
# Calibration 2026-12-15 (astronomy papers): 120 of 184 hits 1985-2001 and
# about 65% of the hits 2002-2006 were in the database; 2007-2012 only about
# 45%, so the search stops at SVST_TO_YEAR. "Swedish Solar Observatory" and
# "Swedish solar telescope" are only used up to 2001: after that they
# usually mean the SST.
SVST_PHRASES = ['Swedish Vacuum Solar Telescope', 'SVST']
SVST_EARLY_PHRASES = ['Swedish Solar Observatory', 'Swedish solar telescope']
SVST_TO_YEAR = 2006
STAFF_FILE = os.path.join(BIB_DIR, 'isp_staff.txt')
DECISIONS_FILE = os.path.join(BIB_DIR, 'discovery_decisions.txt')

# Phrases searched for in the acknowledgements only. These come from the
# acknowledgement text that SST users are asked to include.
ACK_PHRASES = [
    'Swedish 1-m Solar Telescope',
    'Swedish Solar Telescope',
    'Institute for Solar Physics of Stockholm University',
    # Standard acknowledgement of the Swedish Research Council grant for
    # ISP; 44 of 44 papers since 2024 were in the database (2026-12-14).
    'Institute for Solar Physics is supported',
    # Older wordings (the SST was operated by the Royal Swedish Academy of
    # Sciences until 2012).
    'Institute for Solar Physics of the Royal Swedish Academy',
    'Swedish 1-meter Solar Telescope',
]

# Phrases searched for in the full text (body and acknowledgements).
# Note: ADS splits "SST/CRISP" into separate words, which matches far too
# much, so instrument names are only used when they are unusual words.
FULLTEXT_PHRASES = [
    'Swedish 1-m Solar Telescope',
    'Swedish 1-meter Solar Telescope',
    'Swedish Solar Telescope',
    'Swedish Vacuum Solar Telescope',
    'CHROMIS',
    'TRIPPEL',
    'CRISPRED',
    'SSTRED',
    # MiHI is not a common-user instrument but is installed at the SST.
    # The acronym alone also matches physics papers ("MI-HI" phases), so
    # only the full name is searched.
    'Microlensed Hyperspectral Imager',
    # HeSP: as for MiHI, the acronym alone is ambiguous in ADS.
    'Helium Spectropolarimeter',
]

# Citing these is a strong sign that SST data (or our pipelines) are used.
CORE_PAPERS = {
    '2003SPIE.4853..341S': 'SST',
    '2019A&A...626A..55S': 'SST revamped',
    '2003SPIE.4853..370S': 'SST AO',
    '2024A&A...685A..32S': 'SST 85-electrode AO',
    '2006A&A...447.1111S': 'CRISP',
    '2008ApJ...689L..69S': 'CRISP',
    '2017psio.confE..85S': 'CHROMIS',
    '2011A&A...535A..14K': 'TRIPPEL',
    '2015A&A...573A..40D': 'CRISPRED',
    '2021A&A...653A..68L': 'SSTRED',
    '2020A&A...641A.146R': 'SST/IRIS database',
    '2022A&A...668A.149V': 'MiHI',
    '2022A&A...668A.150V': 'MiHI',
    '2022A&A...668A.151V': 'MiHI',
    '2025A&A...696A...3L': 'HeSP',
}

# Often cited also for work with other telescopes: only counts together
# with some other signal.
SECONDARY_PAPERS = {
    '2005SoPh..228..191V': 'MOMFBD',
    '2002SPIE.4792..146L': 'MFBD',
    '2010A&A...521A..68S': 'MFBD high-order',
    '2022A&A...668A.129L': 'MFBD high-order',
    '2008A&A...489..429V': 'polarimetry',
    '2011A&A...534A..45S': 'polarimetric calibration',
    '2019A&A...623A..74D': 'STiC',
    '2016ApJ...830L..30D': 'STiC',
}

# Weights used to rank candidates within a tier (higher = listed first).
WEIGHT_STAFF, WEIGHT_ACK, WEIGHT_FULLTEXT, WEIGHT_CORE, WEIGHT_SECONDARY = 3, 3, 1, 2, 1
WEIGHT_DATA, WEIGHT_CAPTION = 3, 2     # From the arXiv source, see below
TIER_NAMES = {1: 'likely', 2: 'possible', 3: 'unlikely'}

DISCOVERY_FIELDS = ('id,bibcode,title,author,aff,pub,year,pubdate,doctype,'
                    'property,doi,identifier,orcid_pub,orcid_user,orcid_other')


def read_staff():
    """Read isp_staff.txt; return a list of dicts.

    Each dict has 'name', 'orcid', 'names' (all name forms) and 'years':
    (first, last) with last = None for "2015-", or None if the field is
    empty (see the explanation at the top of isp_staff.txt).
    """
    staff = []
    with open(STAFF_FILE, encoding='utf-8') as fh:
        for line in fh:
            line = line.split('#')[0].strip()     # Drop comments
            if not line:
                continue
            parts = [p.strip() for p in line.split('|')]
            parts += [''] * (4 - len(parts))      # Pad missing fields
            names = [parts[0]] + [n.strip() for n in parts[2].split(';') if n.strip()]
            years = None
            m = re.match(r'^(\d{4})\s*-\s*(\d{4})?$', parts[3])
            if m:
                years = (int(m.group(1)), int(m.group(2)) if m.group(2) else None)
            staff.append({'name': parts[0], 'orcid': parts[1], 'names': names,
                          'years': years})
    return staff


def read_decisions():
    """Read discovery_decisions.txt.

    Each line: identifier | decision | optional note
    where identifier is an ADS bibcode, a DOI or arXiv:NNNN.NNNNN, and
    decision is "not relevant" (never show again) or "wait" (keep it on
    the review page, marked "wait", whatever its tier). Returns a dict:
    lower-case identifier -> (decision, note).
    """
    decisions = {}
    if not os.path.exists(DECISIONS_FILE):
        return decisions
    with open(DECISIONS_FILE, encoding='utf-8') as fh:
        for line in fh:
            if line.lstrip().startswith('#') or not line.strip():
                continue
            parts = [p.strip() for p in line.split('|')]
            parts += [''] * (3 - len(parts))
            decisions[parts[0].lower()] = (parts[1].lower(), parts[2])
    return decisions


def database_identifiers():
    """All identifiers of all records in the database, in lower case.

    Includes the keys (mostly ADS bibcodes), the DOIs and the arXiv IDs (as
    'arxiv:NNNN.NNNNN'), so that a candidate is recognized as known whichever
    of its identifiers the record uses. Also returns a dict of normalized
    titles, used to point out records with the same title (which may be the
    same paper under a non-ADS key, or e.g. a talk with the same title).
    """
    ids = set()
    titles = {}           # normalized title -> 'key (file)'
    for name in os.listdir(BIB_DIR):
        if not re.match(r'^svst-.*\.bib$', name):
            continue
        for rec in parse_bib_file(os.path.join(BIB_DIR, name)):
            ids.add(rec['key'].lower())
            t = normalize_title(rec['fields'].get('title', ''))
            if t:
                titles[t] = f"{rec['key']} ({name})"
            doi = rec['fields'].get('doi', '')
            if doi:
                ids.add(doi.lower())
            axid = arxiv_id_of(rec)
            if axid:
                ids.add('arxiv:' + axid.lower())
    return ids, titles


def ads_search_all(web, query, extra=None):
    """Run an ADS search and return ALL results (several pages if needed).

    Returns (docs, highlighting) where highlighting is a dict from the ADS
    internal id to text snippets (only if highlighting was asked for).
    """
    docs, highlights, start = [], {}, 0
    while True:
        params = {'q': query, 'fl': DISCOVERY_FIELDS, 'rows': 200,
                  'start': start, 'sort': 'date desc'}
        params.update(extra or {})
        r = web.session.get(f'{ADS_API}/search/query', params=params,
                            headers={'Authorization': 'Bearer ' + web.ads_token},
                            timeout=120)
        r.raise_for_status()
        js = r.json()
        page = js['response']['docs']
        docs += page
        highlights.update(js.get('highlighting', {}))
        start += len(page)
        if not page or start >= js['response']['numFound']:
            return docs, highlights


def _ascii_lower(s):
    """'Löfdahl' -> 'lofdahl': for comparing names with/without accents."""
    import unicodedata
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()


# Affiliations that count as ISP (name matches need one of these).
ISP_AFF_RE = re.compile(r'Institute for Solar Physics|Stockholm|Royal Swedish Academy',
                        re.IGNORECASE)


def _staff_author_index(doc, person):
    """Index of the staff member in doc's author list, or None.

    The rules (see also the top of isp_staff.txt):
      * The publication year must be within the person's 'years' (the
        period with ISP, plus a margin for former staff). Without 'years',
        any year is accepted.
      * The person's ORCID iD at some author position is a match, whatever
        the affiliation (papers written at ISP but published after the
        person moved on), except when 'years' is missing: then the
        affiliation must be ISP/Stockholm.
      * A matching last name AND first initial is a match only with an
        ISP/Stockholm affiliation at that position, because many names are
        common (e.g. "Yadav, R.").
    """
    years = person.get('years')
    try:
        year = int(doc.get('year', 0))
    except ValueError:
        year = 0
    if years and not (years[0] <= year and (years[1] is None or year <= years[1])):
        return None
    authors = doc.get('author', [])
    affs = doc.get('aff', [])

    def isp_aff(i):
        return bool(ISP_AFF_RE.search(affs[i] if i < len(affs) else ''))

    for field in ('orcid_pub', 'orcid_user', 'orcid_other'):
        for i, o in enumerate(doc.get(field) or []):
            if person['orcid'] and o == person['orcid'] and (years or isp_aff(i)):
                return i
    for form in person['names']:
        last, _, first = form.partition(',')
        last, first = _ascii_lower(last.strip()), _ascii_lower(first.strip())
        for i, a in enumerate(authors):
            a_last, _, a_first = a.partition(',')
            if _ascii_lower(a_last.strip()) != last:
                continue
            if first and a_first.strip() and _ascii_lower(a_first.strip())[0] != first[0]:
                continue
            if isp_aff(i):
                return i
    return None


# ---------------------------------------------------------------------------
# Full-text check: WHERE in the paper is the SST mentioned?
# ---------------------------------------------------------------------------
#
# Many papers mention the SST or cite its instrument papers only in passing
# ("high-resolution telescopes such as the SST ..."). ADS can tell us that a
# paper mentions the SST, but not where. So for candidates that are not
# already "likely", we read the paper itself: the LaTeX source that the
# authors uploaded to arXiv. In it we look for:
#   * mentions of the SST or its instruments in the sections that describe
#     the data ("Observations", "Data", "Observational data", "Data
#     reduction", ...),
#   * citations of the CORE_PAPERS in those sections,
#   * mentions or core citations in figure captions,
#   * mentions in the abstract.
#
# The downloaded source is reduced to its text files (.tex, .bbl, .bib),
# which are kept in SRC_CACHE_DIR as one small JSON file per paper, so each
# paper is downloaded only once. Nothing from the archive is ever unpacked
# to disk or executed; the files are only read as text.
#
# Papers without an arXiv version (or uploaded as PDF only) keep the
# ranking from the ADS searches and are marked "no arXiv source".

ARXIV_SRC_URL = 'https://export.arxiv.org/e-print/'
SRC_CACHE_DIR = os.path.join(OUT_DIR, 'arxiv_src')
MAX_SOURCE_DOWNLOADS = 400    # Per run; the rest are fetched next week
SOURCE_PAUSE = 5.0            # Seconds between downloads (arXiv's request)
MAX_SOURCE_BYTES = 80e6       # Skip absurdly large uploads

# Section titles that describe the data. A heading counts if it matches
# DATA_SECTION_RE and does not match NOT_DATA_SECTION_RE. Examples:
#   counted:     "Observations", "Observational data", "Data and methods",
#                "Observations and data reduction", "Instrumentation"
#   not counted: "Synthetic observations", "Results from observations",
#                "Comparison with observations", "Observational perspective",
#                "Interpretation of the observations", "Observability",
#                "Expected improvements with higher-resolution data"
# A text piece counts if any heading above it counts, so the subsections
# of an "Observations" section are included.
DATA_SECTION_RE = re.compile(
    r'\bobservations?\b|\bobservational\s+(?:data|setup|material)'
    r'|\bdata\b|\bdatasets?\b|\binstrument(?:s|ation)?\b|\breduction\b',
    re.IGNORECASE)
NOT_DATA_SECTION_RE = re.compile(
    r'synthe|simulat|numerical|model|result|perspective|interpret|discussion'
    r'|conclusion|summary|compar|implication|future|outlook|prospect'
    r'|introduction|motivation|overview|review|expect|improv',
    re.IGNORECASE)

# Mentions of the telescope or its instruments in the LaTeX text. The names
# are case-sensitive on purpose ("CRISP" but not "crisp"). The text between
# "Swedish" and "Solar" may be "1-m", "1~m", "1\,m", "Vacuum", ...
SST_MENTION_RE = re.compile(
    r'\bSST\b|Swedish\s+(?:\S+\s+){0,2}[Ss]olar\s+[Tt]elescope'
    r'|\bCRISP\b|\bCHROMIS\b|\bTRIPPEL\b|\bCRISPRED\b|\bSSTRED\b'
    r'|\bMiHI\b|Microlensed\s+Hyperspectral\s+Imager'
    r'|\bHeSP\b|Helium\s+Spectropolarimeter')


def mention_name(match_text):
    """Canonical short name for a regex match, e.g. 'Swedish 1-m ...' -> 'SST'."""
    t = ' '.join(match_text.split())
    if t.startswith('Swedish'):
        return 'SST'
    if t.startswith('Microlensed'):
        return 'MiHI'
    if t.startswith('Helium'):
        return 'HeSP'
    return t


def braced(text, pos):
    """Content of the {...} group that starts at text[pos] == '{'.

    Counts nested braces, like reading a LaTeX argument. Returns
    (content, index after the closing brace); if the braces never close,
    the rest of the text is returned.
    """
    depth = 0
    for i in range(pos, len(text)):
        ch = text[i]
        if ch == '\\':           # Skip escaped characters such as \{ or \}
            continue
        if ch == '{' and (i == 0 or text[i - 1] != '\\'):
            depth += 1
        elif ch == '}' and text[i - 1] != '\\':
            depth -= 1
            if depth == 0:
                return text[pos + 1:i], i + 1
    return text[pos + 1:], len(text)


def strip_comments(text):
    """Remove LaTeX comments: '%' to end of line, unless written '\\%'."""
    return re.sub(r'(?<!\\)%.*', '', text)


def latex_to_ascii(text):
    """Very rough LaTeX -> plain lower-case ASCII, for matching names.

    'L{\\"o}fdahl' -> 'lofdahl'. Accent commands and braces are dropped.
    """
    t = re.sub(r'\\[a-zA-Z]+\s*', ' ', text)    # \textit, \v, \'... -> space
    t = re.sub(r'\\.', '', t)                     # \" \' \^ ...
    t = re.sub(r'[{}~]', '', t)
    return _ascii_lower(t)


def download_arxiv_source(web, arxiv_id):
    """Download the arXiv source; return {filename: text} or None.

    The e-print can be a gzipped tar archive (several files), a single
    gzipped .tex file, or a PDF (no source). Only .tex, .bbl and .bib files
    are kept, as text, in memory.
    """
    import gzip
    import io
    import tarfile
    for attempt in range(4):
        wait = SOURCE_PAUSE - (time.time() - web.last_arxiv)
        if wait > 0:
            time.sleep(wait)
        r = web.session.get(ARXIV_SRC_URL + arxiv_id, timeout=300)
        web.last_arxiv = time.time()
        if r.status_code in (429, 503):
            # Too many requests: wait as long as arXiv asks (or 60 s).
            try:
                delay = float(r.headers.get('Retry-After', 60))
            except ValueError:
                delay = 60
            time.sleep(min(delay, 300))
            continue
        if r.status_code == 404:
            return {}                     # arXiv has no source for this ID
        r.raise_for_status()
        break
    else:
        raise requests.RequestException(f'arXiv kept refusing {arxiv_id}')
    data = r.content
    if len(data) > MAX_SOURCE_BYTES or data[:4] == b'%PDF':
        return {}                         # No usable source: remember that
    files = {}
    try:
        # tarfile can read gzipped and plain tar archives (mode 'r:*').
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as tar:
            for m in tar.getmembers():
                if m.isfile() and m.name.lower().endswith(('.tex', '.bbl', '.bib')) \
                        and m.size < 5e6:
                    raw = tar.extractfile(m).read()
                    files[m.name] = raw.decode('utf-8', errors='replace')
        return files
    except tarfile.TarError:
        pass
    # Not a tar archive: probably a single gzipped .tex file.
    try:
        raw = gzip.decompress(data)
    except OSError:
        raw = data
    if raw[:4] == b'%PDF':
        return {}
    return {'main.tex': raw.decode('utf-8', errors='replace')}


def arxiv_source(web, arxiv_id, budget):
    """The source files of an arXiv paper, from the cache or downloaded.

    budget is a one-element list holding the number of downloads still
    allowed in this run (a list so that this function can change it).
    Returns {filename: text}; {} if arXiv has no LaTeX source; None if the
    source could not be fetched now (try again next run).
    """
    os.makedirs(SRC_CACHE_DIR, exist_ok=True)
    path = os.path.join(SRC_CACHE_DIR, arxiv_id.replace('/', '_') + '.json')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    if budget[0] <= 0:
        return None
    budget[0] -= 1
    try:
        files = download_arxiv_source(web, arxiv_id)
    except requests.RequestException as err:
        print(f'   arXiv source {arxiv_id}: {err}')
        return None
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(files, fh)
    return files


def assemble_latex(files):
    """Put the paper's LaTeX together into one text, comments removed.

    The main file is the one with \\documentclass. \\input{x} and
    \\include{x} are replaced by the contents of x.tex (a few levels deep).
    Returns (text, bib_texts): bib_texts are the .bbl and .bib files, used
    to find out what the citation keys refer to.
    """
    tex = {name: strip_comments(t) for name, t in files.items()
           if name.lower().endswith('.tex')}
    bib_texts = [t for name, t in files.items()
                 if name.lower().endswith(('.bbl', '.bib'))]
    main = [n for n, t in tex.items() if '\\documentclass' in t]
    main.sort(key=lambda n: '\\begin{document}' not in tex[n])  # Prefer full docs
    if not main:
        return '\n'.join(tex.values()), bib_texts
    # Index the files by name without directory and without ".tex".
    by_name = {}
    for n in tex:
        base = n.split('/')[-1]
        by_name[base] = n
        by_name[re.sub(r'\.tex$', '', base, flags=re.I)] = n

    def expand(text, depth):
        if depth > 5:
            return text

        def repl(m):
            target = m.group(1).strip().split('/')[-1]
            n = by_name.get(target) or by_name.get(re.sub(r'\.tex$', '', target))
            return expand(tex[n], depth + 1) if n else ''
        return re.sub(r'\\(?:input|include)\s*\{([^}]*)\}', repl, text)

    return expand(tex[main[0]], 0), bib_texts


def bibliography_entries(text, bib_texts):
    """Map citation key -> text of the bibliography entry.

    Reads \\bibitem entries (from .bbl files or a thebibliography list in the
    paper) and @article{key, ...} entries (from .bib files).
    """
    entries = {}
    bibitem = re.compile(r'\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}')
    for t in bib_texts + [text]:
        parts = bibitem.split(t)
        # re.split with one group gives [before, key1, text1, key2, text2, ...]
        for key, body in zip(parts[1::2], parts[2::2]):
            entries[key.strip()] = body[:1500]
        for m in re.finditer(r'@\w+\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n\s*@\w+\s*\{|\Z)',
                             t, re.S):
            entries.setdefault(m.group(1).strip(), m.group(2)[:3000])
    return entries


def core_paper_matcher(web):
    """Return a function entry_text -> set of CORE_PAPERS labels.

    An entry matches a core paper if it contains the ADS bibcode (many
    reference lists link to ADS), or else the first author's surname, the
    year, the page and (if numeric) the volume. The surnames are looked up
    in ADS once per run.
    """
    docs = web.ads_search('bibcode:(' + ' OR '.join(f'"{b}"' for b in CORE_PAPERS) + ')',
                          rows=len(CORE_PAPERS))
    surname = {d['bibcode']: latex_to_ascii(d['author'][0].split(',')[0])
               for d in docs if d.get('author')}
    tests = []
    for bib, label in CORE_PAPERS.items():
        year, volume, page = bib[:4], bib[9:13].strip('.'), bib[14:18].strip('.')
        tests.append((bib, label, year, volume, page, surname.get(bib, '')))

    def number(n):
        # The number n, not as part of a longer number ("55" in "A55" or
        # "55-60" but not in "155").
        return re.compile(r'(?<![0-9])' + re.escape(n) + r'(?![0-9])')

    compiled = [(bib, label, year, number(volume) if volume.isdigit() else None,
                 number(page), name) for bib, label, year, volume, page, name in tests]

    def match(entry):
        found = set()
        plain = latex_to_ascii(entry)
        raw = entry.replace('%26', '&').replace('\\&', '&')
        for bib, label, year, vol_re, page_re, name in compiled:
            if bib in raw:
                found.add(label)
            elif (name and name in plain and year in plain and page_re.search(plain)
                  and (vol_re is None or vol_re.search(plain))):
                found.add(label)
        return found
    return match


CITE_RE = re.compile(r'\\(?:no)?cite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]*)\}')


def excerpt_around(text, pos, width=110):
    """About 2*width characters of text around pos, whitespace collapsed."""
    t = text[max(0, pos - width):pos + width]
    return ' '.join(t.split())


def fulltext_signals(files, match_core):
    """Look at where the SST is mentioned in a paper's LaTeX source.

    Returns a dict:
      'data'     : SST/instrument names mentioned in data sections
      'datacite' : core papers cited in data sections
      'caption'  : names mentioned, or core papers cited, in figure captions
      'abstract' : names mentioned in the abstract
      'excerpt'  : a piece of text around the first data-section (or caption)
                   mention, for the report
      'sections' : titles of the sections counted as data sections
    """
    text, bib_texts = assemble_latex(files)
    refs = bibliography_entries(text, bib_texts)
    core_of_key = {}
    for key, entry in refs.items():
        labels = match_core(entry)
        if labels:
            core_of_key[key] = labels

    def cited_core(chunk):
        found = set()
        for m in CITE_RE.finditer(chunk):
            for key in m.group(1).split(','):
                found |= core_of_key.get(key.strip(), set())
        return found

    def mentions(chunk):
        return [(m.start(), mention_name(m.group(0))) for m in SST_MENTION_RE.finditer(chunk)]

    out = {'data': set(), 'datacite': set(), 'caption': set(), 'abstract': set(),
           'excerpt': '', 'sections': []}

    # Only look at the body: from \begin{document} to the bibliography.
    start = text.find('\\begin{document}')
    body = text[start:] if start >= 0 else text
    end = re.search(r'\\begin\{thebibliography\}|\\bibliography\s*\{', body)
    if end:
        body = body[:end.start()]

    # Abstract: \begin{abstract}...\end{abstract} or A&A's \abstract{...}.
    for m in re.finditer(r'\\begin\{abstract\}(.*?)\\end\{abstract\}', text, re.S):
        out['abstract'] |= {n for _, n in mentions(m.group(1))}
    for m in re.finditer(r'\\abstract\s*\{', text):
        out['abstract'] |= {n for _, n in mentions(braced(text, m.end() - 1)[0])}

    # Split the body at the section headings. Each piece of text gets the
    # titles of the section, subsection, ... it belongs to.
    levels = {'section': 0, 'subsection': 1, 'subsubsection': 2, 'paragraph': 3}
    heading = re.compile(r'\\(section|subsection|subsubsection|paragraph)\*?\s*(?:\[[^\]]*\])?\s*\{')
    titles = ['', '', '', '']
    pieces = []                     # (list of titles, text)
    pos = 0
    for m in heading.finditer(body):
        pieces.append((list(titles), body[pos:m.start()]))
        title, pos = braced(body, m.end() - 1)
        lev = levels[m.group(1)]
        titles[lev] = ' '.join(title.split())
        for deeper in range(lev + 1, 4):
            titles[deeper] = ''
    pieces.append((list(titles), body[pos:]))

    for tit, chunk in pieces:
        is_data = any(t and DATA_SECTION_RE.search(t) and not NOT_DATA_SECTION_RE.search(t)
                      for t in tit)
        if not is_data:
            continue
        name = ' / '.join(t for t in tit if t)
        if name not in out['sections']:
            out['sections'].append(name)
        found = mentions(chunk)
        out['data'] |= {n for _, n in found}
        out['datacite'] |= cited_core(chunk)
        if found and not out['excerpt']:
            out['excerpt'] = f'[{name}] ' + excerpt_around(chunk, found[0][0])

    # Figure captions: \caption{...} or \caption[short]{...}
    for m in re.finditer(r'\\caption\s*(?:\[[^\]]*\])?\s*\{', body):
        cap = braced(body, m.end() - 1)[0]
        found = mentions(cap)
        out['caption'] |= {n for _, n in found} | cited_core(cap)
        if found and not out['excerpt']:
            out['excerpt'] = '[caption] ' + excerpt_around(cap, found[0][0])

    for k in ('data', 'datacite', 'caption', 'abstract'):
        out[k] = sorted(out[k])
    return out


def arxiv_id_of_doc(doc):
    """The arXiv ID of an ADS search result, from its identifiers, or ''."""
    for ident in doc.get('identifier', []):
        m = re.match(r'arxiv:(\S+)$', ident, re.IGNORECASE)
        if m:
            return m.group(1)
    return ''


def candidate_links(doc):
    """Web links for a candidate: ADS, arXiv and the journal (via its DOI)."""
    # "&" (as in A&A) is written %26 so the link works everywhere.
    bib = doc['bibcode'].replace('&', '%26')
    links = {'ADS': f'https://ui.adsabs.harvard.edu/abs/{bib}/abstract'}
    axid = arxiv_id_of_doc(doc)
    if axid:
        links['arXiv'] = f'https://arxiv.org/abs/{axid}'
    # The journal DOI; arXiv's own DOIs (10.48550/...) are not the journal.
    for doi in doc.get('doi', []):
        if not doi.startswith('10.48550/'):
            links['journal'] = f'https://doi.org/{doi}'
            break
    return links


def candidate_tier(s):
    """Tier of a candidate from its signals dict, or None (not listed).

    Calibration 2026-12-14 (papers since 2024 that ADS finds by full-text
    search and that have an arXiv LaTeX source; "rejected" = marked not
    relevant in discovery_decisions.txt):
                                           in database  rejected  undecided
      SST/instrument in data section,
        or core paper cited there                74         0         6
      ... or in a figure caption                 80         0        11
      none of these                               8        14        72
    Without acknowledgement or ISP author the numbers are 21 / 0 / 11 for
    the second row. Papers without arXiv source: about 22% were in the
    database, whether or not they cite a core paper.
    """
    if s.get('ack') or s.get('staff'):
        return 1                    # likely
    if s.get('data') or s.get('datacite') or s.get('caption') or s.get('svst'):
        return 2                    # possible (SVST: about 65%, see SVST_PHRASES)
    if s.get('fulltext'):
        return 3                    # unlikely (or not checked: no source)
    return None


def discover(web, today):
    """Run the discovery searches; return a list of candidate dicts."""
    staff = read_staff()
    decisions = read_decisions()
    known, known_titles = database_identifiers()
    years = f' year:[{DISCOVERY_FROM_YEAR} TO 2100]'
    likely_years = f' year:[{LIKELY_FROM_YEAR} TO 2100]'
    cands = {}            # bibcode -> candidate dict

    def add(doc, kind, label, snippet=''):
        c = cands.setdefault(doc['bibcode'], {'doc': doc, 'signals': {},
                                              'snippets': []})
        c['signals'].setdefault(kind, [])
        if label not in c['signals'][kind]:
            c['signals'][kind].append(label)
        if snippet and len(c['snippets']) < 2:
            c['snippets'].append(snippet)

    # 1. Staff.
    for person in staff:
        terms = [f'author:"{n}"' for n in person['names']]
        if person['orcid']:
            terms.append(f'orcid:{person["orcid"]}')
        # Search only the years in which the person counts (see isp_staff.txt).
        first, last = person['years'] or (LIKELY_FROM_YEAR, None)
        first = max(first, LIKELY_FROM_YEAR)
        if last is not None and last < first:
            continue                               # Only before 2002
        docs, _ = ads_search_all(web, '(' + ' OR '.join(terms) + ')'
                                 + f' year:[{first} TO {last or 2100}]')
        for doc in docs:
            if _staff_author_index(doc, person) is not None:
                add(doc, 'staff', person['name'])

    # 2. Acknowledgements. Highlighting gives a short excerpt around the match.
    def excerpt(h):
        text = ' '.join((h.get('ack') or h.get('body') or [''])[0].split())
        return re.sub(r'</?em>', '**', text).replace('** **', ' ')

    hl = {'hl': 'true', 'hl.fl': 'ack', 'hl.snippets': 1, 'hl.fragsize': 200}
    for phrase in ACK_PHRASES:
        docs, highlights = ads_search_all(web, f'ack:"{phrase}"' + likely_years, hl)
        for doc in docs:
            add(doc, 'ack', phrase, excerpt(highlights.get(str(doc.get('id')), {})))

    # 3. Full text.
    hl = {'hl': 'true', 'hl.fl': 'ack,body', 'hl.snippets': 1,
          'hl.fragsize': 200}
    for phrase in FULLTEXT_PHRASES:
        docs, highlights = ads_search_all(web, f'full:"{phrase}"' + years, hl)
        for doc in docs:
            add(doc, 'fulltext', phrase, excerpt(highlights.get(str(doc.get('id')), {})))

    # 3b. SVST data (older papers; see SVST_PHRASES).
    for phrase, last in ([(p, SVST_TO_YEAR) for p in SVST_PHRASES]
                         + [(p, 2001) for p in SVST_EARLY_PHRASES]):
        docs, highlights = ads_search_all(
            web, f'full:"{phrase}" collection:astronomy year:[{LIKELY_FROM_YEAR} TO {last}]', hl)
        for doc in docs:
            add(doc, 'svst', phrase, excerpt(highlights.get(str(doc.get('id')), {})))

    # 4. Citations.
    for papers, kind in ((CORE_PAPERS, 'core'), (SECONDARY_PAPERS, 'secondary')):
        for bibcode, label in papers.items():
            docs, _ = ads_search_all(web, f'citations(bibcode:"{bibcode}")' + years)
            for doc in docs:
                add(doc, kind, label)

    # Remove known and rejected candidates.
    kept = []
    for bibcode, c in cands.items():
        doc = c['doc']
        ids = {bibcode.lower()} | {i.lower() for i in doc.get('identifier', [])}
        ids |= {d.lower() for d in doc.get('doi', [])}
        if ids & known:
            continue                               # Already in the database
        decided = [decisions[i] for i in ids if i in decisions]
        if any(d[0].startswith('not') for d in decided):
            continue                               # Marked not relevant
        s = c['signals']
        waiting = [d for d in decided if d[0] == 'wait']
        if waiting:
            # Marked "wait": stays listed (whatever its tier) until decided.
            s['wait'] = [waiting[0][1] or 'marked wait']
        if not (s.get('ack') or s.get('staff') or s.get('fulltext') or s.get('svst')):
            continue                               # Citations only
        kept.append((bibcode, c, decided))

    # Read the arXiv source of the candidates that are not already likely,
    # to see where in the paper the SST is mentioned (see fulltext_signals).
    match_core = core_paper_matcher(web)
    budget = [MAX_SOURCE_DOWNLOADS]
    for bibcode, c, decided in kept:
        s = c['signals']
        if s.get('ack') or s.get('staff') or not s.get('fulltext'):
            continue                   # Likely already, or an old SVST paper
        axid = arxiv_id_of_doc(c['doc'])
        files = arxiv_source(web, axid, budget) if axid else {}
        if files is None:
            s['nosource'] = ['not fetched yet']
            continue
        if not files:
            s['nosource'] = ['no arXiv LaTeX source']
            continue
        try:
            ft = fulltext_signals(files, match_core)
        except Exception as err:                   # Odd LaTeX: keep going
            s['nosource'] = [f'could not read the source ({type(err).__name__})']
            continue
        for k in ('data', 'datacite', 'caption', 'abstract'):
            if ft[k]:
                s[k] = ft[k]
        if ft['excerpt']:
            # The excerpt from the paper itself goes first in the report.
            c['snippets'].insert(0, ft['excerpt'])

    # Tier and score.
    result = []
    for bibcode, c, decided in kept:
        doc = c['doc']
        s = c['signals']
        tier = candidate_tier(s)
        if tier is None:
            continue
        if s.get('wait'):
            tier = min(tier, 2)        # Always shown on the review page
        score = (WEIGHT_STAFF * bool(s.get('staff'))
                 + WEIGHT_ACK * bool(s.get('ack'))
                 + WEIGHT_FULLTEXT * bool(s.get('fulltext'))
                 + WEIGHT_CORE * len(s.get('core', []))
                 + WEIGHT_SECONDARY * len(s.get('secondary', []))
                 + WEIGHT_DATA * bool(s.get('data') or s.get('datacite'))
                 + WEIGHT_CAPTION * bool(s.get('caption'))
                 + WEIGHT_DATA * bool(s.get('svst')))
        refereed = 'REFEREED' in doc.get('property', [])
        year = doc.get('year', '')
        kind = '-ref' if refereed and doc.get('doctype') == 'article' else '-sci'
        result.append({
            'bibcode': bibcode,
            'score': score,
            'tier': tier,
            'signals': s,
            'snippets': c['snippets'],
            'title': (doc.get('title') or [''])[0],
            'authors': doc.get('author', []),
            'pub': doc.get('pub', ''),
            'year': year,
            'pubdate': doc.get('pubdate', ''),
            'doctype': doc.get('doctype', ''),
            'refereed': refereed,
            'suggested_file': f'svst-{year}{kind}.bib',
            'earlier_decision': decided[0] if decided else None,
            'same_title': known_titles.get(normalize_title((doc.get('title') or [''])[0]), ''),
            'links': candidate_links(doc),
        })
    # Sort by tier, then by score (highest first), then newest first.
    result.sort(key=lambda c: (-c['tier'], c['score'], c['pubdate']), reverse=True)
    return result


def discovery_lines(cands, seen):
    """Markdown lines for the discovery part of the report.

    Candidates not seen in earlier reports are shown in full; candidates
    shown before (and still undecided) are listed one per line. Tier 3
    ("unlikely") candidates are always listed one per line.
    """
    new = [c for c in cands if c['bibcode'] not in seen and c['tier'] < 3]
    old = [c for c in cands if c['bibcode'] in seen and c['tier'] < 3]
    weak = [c for c in cands if c['tier'] == 3]
    count = {t: sum(c['tier'] == t for c in cands) for t in TIER_NAMES}
    lines = ['# New publication candidates', '',
             f'{len(cands)} candidates not in the database: '
             + ', '.join(f'{count[t]} {TIER_NAMES[t]}' for t in TIER_NAMES)
             + f'. Of the likely and possible ones, {len(new)} are new and '
             f'{len(old)} were listed before and are still undecided.', '']

    def who(c):
        a = c['authors']
        return (a[0] if a else '?') + (' et al.' if len(a) > 1 else '')

    def signal_text(c):
        names = {'staff': 'ISP author', 'ack': 'acknowledgement',
                 'fulltext': 'mentions',
                 'core': 'cites', 'secondary': 'cites (weak)',
                 'data': 'in data section', 'datacite': 'cites in data section',
                 'caption': 'in figure caption', 'abstract': 'in abstract',
                 'nosource': 'not checked', 'svst': 'SVST (full text)',
                 'wait': 'marked wait'}
        return '; '.join(f"{names[k]}: {', '.join(v)}" for k, v in c['signals'].items())

    def link_text(c):
        # Markdown links: [ADS](url) [arXiv](url) [journal](url)
        return ' '.join(f'[{name}]({url})' for name, url in c.get('links', {}).items())

    if new:
        lines += ['## New candidates', '']
        for c in new:
            lines.append(f"### {c['bibcode']} ({TIER_NAMES[c['tier']]}, score {c['score']})")
            lines.append('')
            lines.append(f"{who(c)}, \"{c['title']}\", {c['pub']}, {c['pubdate'][:7]}")
            lines.append('')
            lines.append(f"- {c['doctype']}, refereed={c['refereed']}; "
                         f"would go in `{c['suggested_file']}`")
            lines.append(f"- Signals: {signal_text(c)}")
            for sn in c['snippets']:
                lines.append(f'- Excerpt: "...{sn}..."')
            if c['same_title']:
                lines.append(f"- Same title as database record {c['same_title']}")
            if c['earlier_decision']:
                lines.append(f"- Earlier decision on another version: {c['earlier_decision']}")
            lines.append('- ' + link_text(c))
            lines.append('')
    for title, items in (('Listed before, still undecided', old),
                         ('Unlikely: full-text mention only', weak)):
        if items:
            lines += [f'## {title}', '']
            for c in items:
                lines.append(f"- `{c['bibcode']}` ({TIER_NAMES[c['tier']]}, score {c['score']}) "
                             f"{who(c)}, \"{c['title'][:80]}\" -- {signal_text(c)} -- "
                             + link_text(c))
            lines.append('')
    return lines


# ---------------------------------------------------------------------------
# Review page (HTML) for the discovery candidates
# ---------------------------------------------------------------------------
#
# A single page, always written to the same file (REVIEW_HTML), so the
# latest candidates appear when the page is reloaded in the browser. For
# each paper one can choose Add / Reject / Wait and write a comment. The
# choices are kept in the browser (localStorage, keyed by bibcode), so they
# survive reloads and new versions of the page. The page cannot write to
# the server: the "Copy decisions" button gives a text to paste into the
# conversation with Claude, who then updates the bib files and
# discovery_decisions.txt.

# In the directory of the bib files, next to the local web page. Not in
# git (listed in .gitignore).
REVIEW_HTML = os.path.join(BIB_DIR, 'review.html')

REVIEW_TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>SST publication candidates</title>
<style>
  body { font-family: sans-serif; max-width: 70em; margin: 1em auto; padding: 0 1em;
         color: #222; line-height: 1.35; }
  h1 { font-size: 1.4em; margin-bottom: 0.2em; }
  .meta { color: #666; font-size: 0.9em; }
  .bar { position: sticky; top: 0; background: #fff; padding: 0.5em 0;
         border-bottom: 1px solid #ccc; z-index: 1; }
  .bar button { margin-right: 0.5em; }
  .paper { border: 1px solid #ccc; border-radius: 6px; padding: 0.6em 0.8em;
           margin: 0.8em 0; }
  .paper.add { border-left: 6px solid #2a8a2a; }
  .paper.reject { border-left: 6px solid #b33; opacity: 0.75; }
  .paper.wait { border-left: 6px solid #d90; }
  .title { font-weight: bold; }
  .tier { display: inline-block; font-size: 0.8em; padding: 0 0.4em;
          border-radius: 3px; color: #fff; margin-right: 0.4em; }
  .tier1 { background: #2a6ebb; } .tier2 { background: #6a8; } .tier3 { background: #999; }
  .bib { font-family: monospace; }
  .sig, .file { font-size: 0.9em; color: #444; }
  .excerpt { font-size: 0.85em; color: #555; background: #f6f6f6;
             padding: 0.3em 0.5em; margin: 0.3em 0; border-radius: 3px; }
  .links a { margin-right: 0.8em; }
  .choice label { margin-right: 1.2em; cursor: pointer; }
  textarea.comment { width: 100%; height: 2.4em; margin-top: 0.3em; font-family: inherit; }
  #out { width: 100%; height: 10em; font-family: monospace; display: none; }
  .hidden { display: none; }
</style>
</head>
<body>
<h1>SST publication candidates</h1>
<div class="meta">Generated __DATE__ by check_publications.py. __COUNTS__</div>
<div class="bar">
  <button onclick="copyDecisions()">Copy decisions</button>
  <button onclick="rejectUndecided()">Reject all undecided papers shown</button>
  <label><input type="checkbox" id="showdecided" checked onchange="filter()"> show papers already marked</label>
  <label><input type="checkbox" id="showtier3" onchange="filter()"> show "unlikely" papers</label>
  <span id="status" class="meta"></span>
  <textarea id="out" readonly></textarea>
</div>
<div id="list"></div>
<script>
const CANDS = __DATA__;
const STORE = 'sst-review-decisions';
let dec = JSON.parse(localStorage.getItem(STORE) || '{}');

function esc(t) {
  return String(t).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function save() { localStorage.setItem(STORE, JSON.stringify(dec)); }

function render() {
  const list = document.getElementById('list');
  list.innerHTML = '';
  CANDS.forEach((c, i) => {
    const d = dec[c.bibcode] || {};
    const div = document.createElement('div');
    div.className = 'paper' + (d.choice ? ' ' + d.choice : '');
    div.dataset.tier = c.tier;
    div.dataset.bib = c.bibcode;
    div.dataset.wait = c.wait ? '1' : '0';
    const authors = c.authors.slice(0, 3).join('; ') + (c.authors.length > 3 ? ' et al.' : '');
    const links = Object.entries(c.links).map(([n, u]) =>
      '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + esc(n) + '</a>').join('');
    const ex = c.snippets.map(s => '<div class="excerpt">' + esc(s) + '</div>').join('');
    const radio = v => '<label><input type="radio" name="c' + i + '" value="' + v + '"' +
      (d.choice === v ? ' checked' : '') + '> ' + v + '</label>';
    div.innerHTML =
      '<div><span class="tier tier' + c.tier + '">' + esc(c.tiername) + '</span>' +
      '<span class="bib">' + esc(c.bibcode) + '</span></div>' +
      '<div class="title">' + esc(c.title) + '</div>' +
      '<div>' + esc(authors) + ' &mdash; ' + esc(c.pub) + ', ' + esc(c.pubdate.slice(0, 7)) +
      ' (' + esc(c.doctype) + (c.refereed ? ', refereed' : '') + ')</div>' +
      '<div class="sig">Signals: ' + esc(c.signaltext) + '</div>' + ex +
      '<div class="file">Would go in <code>' + esc(c.suggested_file) + '</code>' +
      (c.same_title ? '; same title as database record ' + esc(c.same_title) : '') + '</div>' +
      '<div class="links">' + links + '</div>' +
      '<div class="choice">' + radio('add') + radio('reject') + radio('wait') +
      '<label><input type="radio" name="c' + i + '" value=""' + (d.choice ? '' : ' checked') +
      '> undecided</label></div>' +
      '<textarea class="comment" placeholder="Comment">' + esc(d.comment || '') + '</textarea>';
    div.querySelectorAll('input[type=radio]').forEach(r => r.onchange = () => {
      dec[c.bibcode] = Object.assign(dec[c.bibcode] || {}, {choice: r.value});
      div.className = 'paper' + (r.value ? ' ' + r.value : '');
      save(); status();
    });
    div.querySelector('textarea').oninput = e => {
      dec[c.bibcode] = Object.assign(dec[c.bibcode] || {}, {comment: e.target.value});
      save(); status();
    };
    list.appendChild(div);
  });
  filter(); status();
}

function filter() {
  const showDecided = document.getElementById('showdecided').checked;
  const show3 = document.getElementById('showtier3').checked;
  document.querySelectorAll('.paper').forEach(div => {
    const d = dec[div.dataset.bib] || {};
    // Boolean(): toggle() with an undefined second argument would flip the class.
    // Papers with a comment or marked "wait" are always shown.
    const keep = Boolean(d.comment) || d.choice === 'wait' || div.dataset.wait === '1';
    const hide = !keep && Boolean((div.dataset.tier === '3' && !show3) ||
                                  (d.choice && !showDecided));
    div.classList.toggle('hidden', hide);
  });
}

function rejectUndecided() {
  // Mark every paper that is shown and has no choice yet as "reject".
  const divs = [...document.querySelectorAll('.paper')].filter(div =>
    !div.classList.contains('hidden') && !(dec[div.dataset.bib] || {}).choice);
  if (!divs.length || !confirm('Mark ' + divs.length + ' undecided papers as "reject"?')) return;
  divs.forEach(div => {
    dec[div.dataset.bib] = Object.assign(dec[div.dataset.bib] || {}, {choice: 'reject'});
    const r = div.querySelector('input[value=reject]');
    r.checked = true;
    div.className = 'paper reject';
  });
  save(); filter(); status();
}

function lines() {
  // One line per paper with a choice or a comment, only for papers on this page.
  return CANDS.filter(c => dec[c.bibcode] && (dec[c.bibcode].choice || dec[c.bibcode].comment))
    .map(c => c.bibcode + ' | ' + (dec[c.bibcode].choice || 'undecided') + ' | ' +
         (dec[c.bibcode].comment || '').replace(/\s+/g, ' ').trim());
}

function status() {
  const n = lines().length;
  const shown = CANDS.filter(c => c.tier < 3).length;
  document.getElementById('status').textContent =
    n + ' marked or commented; ' + shown + ' likely/possible papers on this page.';
}

function copyDecisions() {
  const text = lines().join('\n');
  const out = document.getElementById('out');
  out.value = text; out.style.display = 'block'; out.select();
  // The clipboard may not be available for local files; then copy from the box.
  if (navigator.clipboard) {
    navigator.clipboard.writeText(text).then(
      () => document.getElementById('status').textContent = 'Copied ' + lines().length +
            ' lines: paste them into the conversation with Claude.',
      () => {});
  }
}
render();
</script>
</body>
</html>
'''


def write_review_html(cands, today, path=REVIEW_HTML):
    """Write the review page for the candidates (see REVIEW_TEMPLATE)."""
    names = {'staff': 'ISP author', 'ack': 'acknowledgement',
             'fulltext': 'mentions', 'core': 'cites', 'secondary': 'cites (weak)',
             'data': 'in data section', 'datacite': 'cites in data section',
             'caption': 'in figure caption', 'abstract': 'in abstract',
             'nosource': 'not checked', 'svst': 'SVST (full text)',
             'wait': 'marked wait'}
    data = []
    for c in cands:
        data.append({
            'bibcode': c['bibcode'], 'tier': c['tier'],
            'tiername': TIER_NAMES[c['tier']],
            # ADS titles may contain HTML tags such as <SUB>; show plain text.
            'title': re.sub(r'<[^>]+>', '', html.unescape(c['title'])),
            'authors': c['authors'], 'pub': c['pub'], 'pubdate': c['pubdate'],
            'doctype': c['doctype'], 'refereed': c['refereed'],
            'signaltext': '; '.join(f"{names.get(k, k)}: {', '.join(v)}"
                                    for k, v in c['signals'].items()),
            'snippets': c['snippets'], 'suggested_file': c['suggested_file'],
            'same_title': c['same_title'], 'links': c.get('links', {}),
            'wait': bool(c['signals'].get('wait')),
        })
    count = {t: sum(c['tier'] == t for c in cands) for t in TIER_NAMES}
    counts = (f'{len(cands)} candidates not in the database: '
              + ', '.join(f'{count[t]} {TIER_NAMES[t]}' for t in TIER_NAMES) + '.')
    # json.dumps gives valid JavaScript; "</" is escaped so that a title can
    # never end the <script> element early.
    js = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    page = (REVIEW_TEMPLATE.replace('__DATE__', today)
            .replace('__COUNTS__', html.escape(counts)).replace('__DATA__', js))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(page)
    return path


# ---------------------------------------------------------------------------
# Main program
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--all-years', action='store_true',
                    help='check arXiv-keyed records in all year files')
    ap.add_argument('--only', metavar='KEY', help='check only this record')
    ap.add_argument('--no-state', action='store_true',
                    help='do not update the state files (for testing)')
    ap.add_argument('--no-discovery', action='store_true',
                    help='skip the search for new publications')
    ap.add_argument('--discovery-only', action='store_true',
                    help='only search for new publications (no status check)')
    ap.add_argument('--bibtex', metavar='BIBCODE',
                    help='only print the ADS record for BIBCODE in the '
                         'layout of the bib files, then stop')
    args = ap.parse_args()

    if args.bibtex:
        # Fetch ADS's BibTeX, parse it and print it in our own layout.
        for rec in parse_bib_text(Web().ads_bibtex(args.bibtex)):
            print(format_record(rec))
        return

    today = datetime.date.today().isoformat()
    state_path = os.path.join(OUT_DIR, 'state.json')
    try:
        with open(state_path, encoding='utf-8') as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}

    records, all_keys = records_to_check(args.all_years, args.only)
    if args.discovery_only:
        records = []
    print(f'{len(records)} records to check')
    web = Web()

    # arXiv first, all IDs in as few requests as possible.
    ids = [i for i in (arxiv_id_of(r) for r in records) if i]
    try:
        arxiv_info = web.arxiv_lookup(ids)
    except requests.RequestException as err:
        print(f'arXiv lookup failed: {err}')
        arxiv_info = {}

    checked = []
    for rec in records:
        print('  ', rec['key'])
        try:
            res = check_record(rec, web, arxiv_info, all_keys)
        except Exception as err:          # Keep going if one record fails
            res = {'error': f'{type(err).__name__}: {err}'}
        checked.append((rec, res))

    # Discovery of new publications. The "seen" file remembers which
    # candidates have been shown in full in an earlier report.
    discovery, seen = None, []
    seen_path = os.path.join(OUT_DIR, 'discovery_seen.json')
    if not args.no_discovery and not args.only:
        try:
            with open(seen_path, encoding='utf-8') as fh:
                seen = json.load(fh)
        except (OSError, ValueError):
            seen = []
        print('Searching for new publications')
        discovery = discover(web, today)
        print(f'Review page: {write_review_html(discovery, today)}')

    md_path, json_path = write_report(checked, state, today, discovery, seen)

    if discovery is not None and not args.no_state:
        with open(seen_path, 'w', encoding='utf-8') as fh:
            json.dump(sorted(set(seen) | {c['bibcode'] for c in discovery}), fh, indent=0)

    # (With --discovery-only nothing was checked, so state.json is kept.)
    if not args.no_state and not args.discovery_only:
        new_state = {rec['key']: fingerprint(res) for rec, res in checked
                     if 'error' not in res}
        os.makedirs(OUT_DIR, exist_ok=True)
        with open(state_path, 'w', encoding='utf-8') as fh:
            json.dump(new_state, fh, indent=1, ensure_ascii=False)

    print(f'Report: {md_path}')
    print(f'Data:   {json_path}')


if __name__ == '__main__':
    main()
