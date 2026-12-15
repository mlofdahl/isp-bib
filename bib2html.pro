function local_copy_url, bibtag, count = count

  local_path = '~lofda/public_html/publications/prints/'+bibtag+'.pdf'
  
  if file_test(local_path) then begin
    count = 1
    return, 'https://dubshen.astro.su.se/~lofda/publications/prints/'+bibtag+'.pdf'
  endif else begin
    count = 0
    return, 0
  endelse

end                             ; local_copy_url

function expand_journal, text

  if text eq '' then return, text

  ;; Cache the journal macro hash table in memory so it is only created once per run
  common journal_macros_cache, jhash

  if n_elements(jhash) eq 0 then begin
    jhash = hash( $
      '\aas',       'American Astronomical Society Meeting Abstracts', $
      '\aj',        'Astronomical Journal', $
      '\actaa',     'Acta Astronomica', $
      '\araa',      'Annual Review of Astron and Astrophysis', $
      '\apjl',      'Astrophysical Journal, Letters', $
      '\apjs',      'Astrophysical Journal, Supplement', $
      '\apj',       'Astrophysical Journal', $
      '\ao',        'Applied Optics', $
      '\apss',      'Astrophysics and Space Science', $
      '\aapr',      'Astronomy \& Astrophysics Reviews', $
      '\aaps',      'Astronomy \& Astrophysics, Supplement', $
      '\aap',       'Astronomy \& Astrophysics', $
      '\aplett',    'Astrophysics Letters', $
      '\apspr',     'Astrophysics Space Physics Research', $
      '\azh',       'Astronomicheskii Zhurnal', $
      '\baas',      'Bulletin of the AAS', $
      '\bain',      'Bulletin Astronomical Institute of the Netherlands', $
      '\caa',       'Chinese Astronomy and Astrophysics', $
      '\cjaa',      'Chinese Journal of Astronomy and Astrophysics', $
      '\dps',       'American Astronomical Society/Division for Planetary Sciences Meeting Abstracts', $
      '\fcp',       'Fundamental Cosmic Physics', $
      '\gca',       'Geochimica Cosmochimica Acta', $
      '\grl',       'Geophysics Research Letters', $
      '\iaucirc',   'IAU Cirulars', $
      '\icarus',    'Icarus', $
      '\jaavso',    'Journal of the American Association of Variable Star Observers', $
      '\jcap',      'Journal of Cosmology and Astroparticle Physics', $
      '\jcp',       'Journal of Chemical Physics', $
      '\jgr',       'Journal of Geophysics Research', $
      '\jqsrt',     'Journal of Quantitiative Spectroscopy and Radiative Transfer', $
      '\jrasc',     'Journal of the RAS of Canada', $
      '\maps',      'Meteoritics and Planetary Science', $
      '\memras',    'Memoirs of the RAS', $
      '\memsai',    'Mem. Societa Astronomica Italiana', $
      '\mnras',     'Monthly Notices of the RAS', $
      '\nar',       'New Astronomy Review', $
      '\nat',       'Nature', $
      '\na',        'New Astronomy', $
      '\nphysa',    'Nuclear Physics A', $
      '\pasa',      'Publications of the Astron. Soc. of Australia', $
      '\pasp',      'Publications of the ASP', $
      '\pasj',      'Publications of the ASJ', $
      '\physrep',   'Physics Reports', $
      '\physscr',   'Physica Scripta', $
      '\planss',    'Planetary Space Science', $
      '\pra',       'Physical Review A: General Physics', $
      '\prb',       'Physical Review B: Solid State', $
      '\prc',       'Physical Review C', $
      '\prd',       'Physical Review D', $
      '\pre',       'Physical Review E', $
      '\prl',       'Physical Review Letters', $
      '\procspie',  'Proceedings of the SPIE', $
      '\psj',       'Planetary Science Journal', $
      '\qjras',     'Quarterly Journal of the RAS', $
      '\rmxaa',     'Revista Mexicana de Astronomia y Astrofisica', $
      '\skytel',    'Sky and Telescope', $
      '\solphys',   'Solar Physics', $
      '\sovast',    'Soviet Astronomy', $
      '\ssr',       'Space Science Reviews', $
      '\zap',       'Zeitschrift fuer Astrophysik' $
    )
  endif

  ;; Strip surrounding quotes, braces, commas, and whitespace to extract the clean key
  key = strtrim(text, 2)
  if strmid(key, 0, 1, /reverse) eq ',' then key = strtrim(strmid(key, 0, strlen(key)-1), 2)
  if strmid(key, 0, 1, /reverse) eq '}' then key = strtrim(strmid(key, 0, strlen(key)-1), 2)
  if strmid(key, 0, 1, /reverse) eq '"' then key = strtrim(strmid(key, 0, strlen(key)-1), 2)
  if strmid(key, 0, 1, /reverse) eq "'" then key = strtrim(strmid(key, 0, strlen(key)-1), 2)
  if strmid(key, 0, 1) eq '{' then key = strtrim(strmid(key, 1), 2)
  if strmid(key, 0, 1) eq '"' then key = strtrim(strmid(key, 1), 2)
  if strmid(key, 0, 1) eq "'" then key = strtrim(strmid(key, 1), 2)

  ;; Perform a direct O(1) hash lookup if the string starts with a backslash
  if strmid(key, 0, 1) eq '\' then begin
    if jhash.haskey(key) then return, jhash[key]
  endif

  return, text

end                             ; expand_journal

function clean_string, input_text

  ;; Handle empty inputs safely
  n_elems = n_elements(input_text)
  if n_elems eq 0 then return, ''
  if n_elems eq 1 and input_text[0] eq '' then return, ''

  ;; Work on a copy so we preserve scalar vs. array dimensions
  text = input_text

  ;; 1. Basic TeX formatting cleanups across all elements
  for i = 0, n_elems-1 do begin
    if text[i] eq '' then continue
    text[i] = strreplace(text[i], '\protect', '', n = 100)
    text[i] = strreplace(text[i], '\textrm', '', n = 100)
    text[i] = strreplace(text[i], '\textsc', '', n = 100)
    text[i] = strreplace(text[i], '\texttt', '', n = 100)
    text[i] = strreplace(text[i], '{\sc i}', 'I', n = 100)
    text[i] = strreplace(text[i], '\sc', '', n = 100)
    text[i] = strreplace(text[i], '\tt', '', n = 100)
    text[i] = strreplace(text[i], '\bf', '', n = 100)
    text[i] = strreplace(text[i], '\em ', '', n = 100)
    text[i] = strreplace(text[i], '\,', ' ', n = 100)
  endfor

  ;; 2. Fast-path check: Only invoke Python if at least one string contains '\' or '$'
  need_python = 0
  for i = 0, n_elems-1 do begin
    if strpos(text[i], '\') ne -1 or strpos(text[i], '$') ne -1 then begin
      need_python = 1
      break
    endif
  endfor

  if need_python then begin
    ;; Join all elements with a native newline (ASCII 10), which pylatexenc preserves untouched
    delim = string(10B)
    joined_text = strjoin(text, delim)
    b64_in = idl_base64(byte(joined_text))

    cmd = 'python3 -c "import base64, sys; from pylatexenc.latex2text import LatexNodes2Text; ' + $
          'tex = base64.b64decode(''' + b64_in + ''').decode(''utf-8''); ' + $
          'uni = LatexNodes2Text().latex_to_text(tex); ' + $
          'uni = uni.replace(''\u202f'', '' '').replace(''\u00a0'', '' ''); ' + $
          'sys.stdout.write(base64.b64encode(uni.encode(''utf-8'')).decode(''utf-8''))"'
    
    spawn, cmd, b64_out

    if n_elements(b64_out) gt 0 then begin
      ;; Join b64_out in case spawn split the base64 output across multiple array lines
      decoded_joined = string(idl_base64(strjoin(b64_out)))
      ;; Split the batch back into individual elements using the newline delimiter
      splt = strsplit(decoded_joined, delim, /extract, /preserve_null)
      if n_elements(splt) eq n_elems then text = splt
    endif
  endif

  ;; 3. Escape plain ampersands and clean structural braces across all elements
  for i = 0, n_elems-1 do begin
    if text[i] eq '' then continue
    text[i] = strreplace(text[i], '&', '&amp;', n = 100)
    text[i] = strreplace(text[i], '{', '',  n = 200)
    text[i] = strreplace(text[i], '}', '',  n = 200)
    text[i] = strreplace(text[i], '$', '',  n = 200)
    text[i] = strreplace(text[i], '^', '',  n = 200)
    text[i] = strreplace(text[i], '_', '',  n = 200)
    text[i] = strreplace(text[i], '\!', '', n = 200)
    text[i] = strreplace(text[i], '\url', '', n = 200)
    if strpos(text[i], 'http') eq -1 then text[i] = strreplace(text[i], '~', ' ', n = 100)
    text[i] = strcompress(strtrim(text[i], 2))
  endfor

  ;; Return scalar if input was scalar, otherwise return array
  if size(input_text, /n_dimensions) eq 0 then return, text[0] else return, text

end                             ; clean_string

; function clean_string, text
; 
;   if text eq '' then return, text
; 
;   ;; 1. Basic TeX formatting cleanups (do NOT touch \& yet!)
;   text = strreplace(text, '\protect', '', n = 100)
;   text = strreplace(text, '\textrm', '', n = 100)
;   text = strreplace(text, '\textsc', '', n = 100)
;   text = strreplace(text, '\texttt', '', n = 100)
;   text = strreplace(text, '{\sc i}', 'I', n = 100)
;   text = strreplace(text, '\sc', '', n = 100)
;   text = strreplace(text, '\tt', '', n = 100)
;   text = strreplace(text, '\bf', '', n = 100)
;   text = strreplace(text, '\em ', '', n = 100)
;   text = strreplace(text, '\,', ' ', n = 100)
; 
;   ;; 2. Convert TeX characters and escaped symbols (\&) to UTF-8 via Python FIRST
;   b64_in = idl_base64(byte(text))
; 
;   cmd = 'python3 -c "import base64, sys; from pylatexenc.latex2text import LatexNodes2Text; ' + $
;         'tex = base64.b64decode(''' + b64_in + ''').decode(''utf-8''); ' + $
;         'uni = LatexNodes2Text().latex_to_text(tex); ' + $
;         'uni = uni.replace(''\u202f'', '' '').replace(''\u00a0'', '' ''); ' + $
;         'sys.stdout.write(base64.b64encode(uni.encode(''utf-8'')).decode(''utf-8''))"'
;   
;   spawn, cmd, b64_out
; 
;   if n_elements(b64_out) gt 0 then begin
;     text = string(idl_base64(b64_out))
;   endif
; 
;   ;; 3. Escape plain ampersands to valid HTML entities AFTER Python has processed \& -> &
;   text = strreplace(text, '&', '&amp;', n = 100)
; 
;   ;; 4. Final structural braces cleaning
;   text = strreplace(text, '{', '',  n = 200)
;   text = strreplace(text, '}', '',  n = 200)
;   text = strreplace(text, '$', '',  n = 200)
;   text = strreplace(text, '^', '',  n = 200)
;   text = strreplace(text, '_', '',  n = 200)
;   text = strreplace(text, '\!', '', n = 200)
;   text = strreplace(text, '\url', '', n = 200)
; 
;   text = strcompress(strtrim(text, 2))
; 
;   return, text
; 
; end                             ; clean_string

function parse_item, bibitem

  ;; Info from the first line
  bibsplt = strsplit(bibitem[0], '{,', /extract)
  bibtype = strupcase(bibsplt[0])
  bibtag = bibsplt[1]

  Nlines = n_elements(bibitem)

  ;; Parse tag=value fields

;  ;; Note: This regex assumes there is always a space after the "="
;  ;; that separates the key and the value. So make sure there is no
;  ;; such space after an "=" in the value, especally if the value
;  ;; takes multiple lines in the bib file.
;  ipos = where(stregex(bibitem, '[ ]*[a-zA-Z]*[ ]*= [.]*') ne -1, Nvar)

  ;; Match tag=value fields at the start of a line, allowing optional whitespace around '='
  ;ipos = where(stregex(bibitem, '^[ \t]*[a-zA-Z0-9_-]+[ \t]*=') ne -1, Nvar)
  ipos = where(stregex(bibitem, '[ ]*[a-zA-Z]*[ ]*= [.]*') ne -1, Nvar)
  
  if Nvar eq 0 then begin
    return, -1
  endif
  
  red_append, ipos, Nlines-1

  bibhash = hash()
  bibhash['bibtag'] = bibtag
  bibhash['bibtype'] = bibtype


  ;; Collect all keys and raw values first
  keys = strarr(Nvar)
  vals = strarr(Nvar)

  for ivar = 0, Nvar-1 do begin
    splt = strsplit(bibitem[ipos[ivar]], '=', /extract)
    key = strlowcase(strtrim(splt[0], 2))
    value = strjoin(splt[1:*], '=')

    ;; For multiline fields
    for icont = ipos[ivar]+1, ipos[ivar+1]-1 do value += ' ' + bibitem[icont]

    if key eq 'journal' or key eq 'series' then value = expand_journal(value)
    
    value = strcompress(strtrim(value, 2))

    ;; Strip comma and right brace from end
    if strmid(value, 0, 1, /reverse) eq ',' then value = strmid(value, 0, strlen(value)-1)
    if strmid(value, 0, 1, /reverse) eq '}' then value = strmid(value, 0, strlen(value)-1)

    value = strtrim(value, 2)

    ;; Strip quotes
    if strmid(value, 0, 1, /reverse) eq '"' then value = strmid(value, 0, strlen(value)-1)
    if strmid(value, 0, 1, /reverse) eq "'" then value = strmid(value, 0, strlen(value)-1)
    if strmid(value, 0, 1) eq '"' then value = strmid(value, 1)
    if strmid(value, 0, 1) eq "'" then value = strmid(value, 1)

    keys[ivar] = key
    vals[ivar] = value
  endfor

  ;; Identify text fields that need TeX-to-HTML cleaning (exclude URLs and IDs)
  clean_idx = where(keys ne 'url' and keys ne 'adsurl' and keys ne 'doi' and keys ne 'eprint', n_clean)
  if n_clean gt 0 then begin
    ;; Process all text fields for this entire publication in a single batch call!
    vals[clean_idx] = clean_string(vals[clean_idx])
  endif

  ;; Populate the hash table
  for ivar = 0, Nvar-1 do begin
    bibhash[keys[ivar]] = vals[ivar]
  endfor

  bibhash['bibitem'] = bibitem

  return, bibhash

end                             ; parse_item

function make_initials, input

  Nnames = n_elements(input)

  if Nnames eq 1 then begin
    names = strsplit(input, ' -.', /extract, count = Nnames)
  endif else names = input
  
  inits = strarr(Nnames)

  for iname = 0, Nnames-1 do begin
    ;; Check the byte value of the first character to handle UTF-8 properly in IDL 8.5/8.6.
    ;; Multi-byte UTF-8 characters (like Å, Ä, Ö, É) start with a byte >= 192.
    b = byte(names[iname])
    if n_elements(b) ge 2 and b[0] ge 192 and b[0] le 223 then begin
      inits[iname] = strmid(names[iname], 0, 2) + '.'
    endif else begin
      inits[iname] = strmid(names[iname], 0, 1) + '.'
    endelse
  endfor
  
  return, strjoin(inits, ' ') 

end                             ; make_initials

function clean_names, input, Nnames = Nnames, names = names, report = report, Nnam_max = Nnam_max

  ;; Clean a list of authors or editors so they are all last namen
  ;; first and first names initials only. The names keyword returns
  ;; the names as an array.

  if n_elements(Nnam_max) eq 0 then Nnam_max = 100000 ; Something unrealistically large!
  
  ;; Remove TeX accents etc.
  str = clean_string(input)

  names = strsplit(str, ' and ', /extract, /regex, count = Nnames)
  
  for iname = 0, Nnames-1 do begin

    ;; We have to figure out if the names are comma-separated or just
    ;; firstname-lastname. And how many comma-delimited chunks there
    ;; are.
    splt = strtrim(strsplit(names[iname], ',', /extract, count = Nsplt), 2)
    case Nsplt of

      1 : begin
        ;; If there is no comma, the last name should be the part
        ;; after the last space
        parts = strsplit(names[iname], ' ', /extract, count = Nparts)
        ;;  name = splt[-1]
        case Nparts of

          1 : begin             ; Just the last name or "others"
            name = names[iname] 
          end
          
          else : begin
            name = parts[-1] + ', ' +  make_initials(parts[0:-2])
          end
        endcase
        
      end

      2 : begin
        ;; This is already lastname, firstname(s)
        name = splt[0] + ', ' +  make_initials(splt[1])
      end

      3 : begin
        ;; Last, Jr, First
        name = splt[0] + ', ' + splt[1] + ', ' +  make_initials(splt[2])
      end
      
      else : stop               ; Should not happen
      
    endcase

    names[iname] = name
    
    
  endfor                        ; iname

  if keyword_set(report) then begin

    return, strjoin(names, '; ')
    
  endif else begin

    case Nnames of
      
      1 : return, names[0]

      2 : return, strjoin(names, ' &amp; ')
   
      else : begin

        if Nnames gt Nnam_max then begin
          return, strjoin(names[0:Nnam_max-1], ', ') + ', &amp; al.' 
        endif else begin
          return, strjoin(names[0:-2], ', ') + ', &amp; ' + names[-1]
        endelse

      end
      
    endcase
    
  endelse
  
end                             ; clean_names

function make_links, bibhash

  ;; Define shared base style with uniform height (via transparent border), padding, and rounded corners
  base_style    = 'font-family: Arial; display: inline-block; padding: 0.05em 0.3em; border: 1px solid transparent; border-radius: 3px; line-height: 1.2; '

  default_style = base_style + 'background-color: #f4f6f7; color: black; border-color: #80868b;'

  bib_style     = base_style + 'background-color: black; color: white;'
  doi_style     = base_style + 'background-color: #fbc02d; color: black;'
  arxiv_style   = base_style + 'background-color: #c62828; color: white;'
  scix_style    = base_style + 'background: linear-gradient(135deg, #283593 0%, #00897b 55%, #e65100 100%); color: white;'
  aanda_style   = base_style + 'background-color: #0d47a1; color: #81d4fa;'
  popast_style  = base_style + 'background-color: #111c33; color: #ffffff; border-bottom: 2px solid #29a3e6;'
  diva_style    = base_style + 'background-color: #002F5F; color: white;'
  zenodo_style  = base_style + 'background-color: #1f629a; color: white;'
  uio_style     = base_style + 'background-color: #b60000; color: white;'
  github_style  = base_style + 'background-color: #24292f; color: white;'
  apod_style    = base_style + 'background-color: #0b3d91; color: white;'
  scholar_style = base_style + 'background-color: #f4f6f7; border-color: #80868b;'
  anu_style     = base_style + 'background-color: #be830e; color: white;'
  hdl_style     = base_style + 'background-color: #546e7a; color: white;'

  
  ;; Make links to SciX, arXiv, etc.
  undefine, links

  ;; Look for a local copy
  url = local_copy_url(bibhash['bibtag'], count = Nlocal)
  if Nlocal gt 0 then red_append, urls, url
  
  ;; If the bibtag is an ADS/SciX tag, construct URLs from it
  if strmatch(bibhash['bibtag'], '[0-9]*') then begin
    scix_base = 'https://' + 'scixplorer.org'
    art_ads   = 'https://' + 'articles.adsabs.harvard.edu'

    url = scix_base + '/abs/' + bibhash['bibtag']
    url = red_strreplace(url, '&', '%26', n = 10)
    red_append, urls, url

    ;; Safely verify that 'volume' and 'year' exist before evaluating them
    has_vol  = bibhash.haskey('volume')
    has_year = bibhash.haskey('year')

    ;; Keep direct scan/pdf links for pre-2001 A&A and A&AS articles
    if (strmatch(bibhash['bibtag'], '*A&AS*') && has_vol && long(bibhash['volume']) lt 116) $
       or (strmatch(bibhash['bibtag'], '*A&A*') && has_year && long(bibhash['year']) lt 2001) then begin
      url = art_ads + '/cgi-bin/nph-iarticle_query?' $
             + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10) + '&defaultprint=YES&filetype=.pdf'
      red_append, urls, url
      url = art_ads + '/full/' $
            + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10)
      red_append, urls, url
    endif
  endif

  ;; url field
  if bibhash.haskey('url') then begin
    url = red_strreplace(bibhash['url'], "'", '', n = 6)
    red_append, urls, url
  endif

  ;; eprint field
  if bibhash.haskey('eprint') then begin
    if ~bibhash.haskey('archiveprefix') || bibhash['archiveprefix'] eq 'arXiv' then begin
      base_arxiv = 'https://' + 'arxiv.org'
      url = base_arxiv + '/abs/' + bibhash['eprint']
      red_append, urls, url
      url = base_arxiv + '/pdf/' + bibhash['eprint'] + '.pdf'
      red_append, urls, url
      
      ;; Ensure 'year' exists before checking string length or numeric value
      if bibhash.haskey('year') then begin
        if strlen(bibhash['year']) gt 4 || long(bibhash['year']) ge 2024 then begin
          url = base_arxiv + '/html/' + bibhash['eprint']
          red_append, urls, url
        endif
      endif
    endif
  endif

  ;; note field
  if bibhash.haskey('note') then begin
    tmpsplt = strsplit(bibhash['note'], '{"}<> ', /extract)
    indx = where(strmatch(tmpsplt, 'http*'), Nmatch)
    if Nmatch gt 0 then begin
      url = tmpsplt[indx]
      url = red_strreplace(url, '&', '%26', n = 10)
      url = strreplace(url, 'http://arxiv', 'https://arxiv')
      red_append, urls, url
      
      ;; Remove the URL (and any surrounding angle brackets) from the note text
      rem_note = strreplace(bibhash['note'], '<' + tmpsplt[indx] + '>', '')
      rem_note = strtrim(strreplace(rem_note, tmpsplt[indx], ''), 2)
      if rem_note eq '' or rem_note eq '.' then begin
        bibhash.remove, ['note']
      endif else begin
        bibhash['note'] = rem_note
      endelse
    endif
  endif

  ;; adsurl field -> redirect legacy ADS URLs to SciX
  if bibhash.haskey('adsurl') then begin
    url = red_strreplace(bibhash['adsurl'], "'", '', n = 6)
    url = red_strreplace(url, '"', '', n = 6)
    url = red_strreplace(url, '&', '%26', n = 10)
    url = strreplace(url, '/#abs/', '/abs/')
    url = strreplace(url, 'http://adsabs.harvard.edu', 'https://scixplorer.org')
    url = strreplace(url, 'https://ui.adsabs.harvard.edu', 'https://scixplorer.org')
    url = strreplace(url, '{', '')
    url = strreplace(url, '}', '')
    red_append, urls, url
  endif
  
  ;; doi field
  if bibhash.haskey('doi') then begin
    doi = red_strreplace(bibhash['doi'], '"', '', n = 2)
    red_append, urls, 'https://doi.org/'+doi
  endif

  ;; Clean the urls
  for iurl = 0, n_elements(urls)-1 do begin
    urls[iurl] = red_strreplace(urls[iurl], '"', '', n = 6)
  endfor

  ;; Construct search URLs if there is no SciX (or ADS) URL already
  if n_elements(urls) eq 0 || (total(strmatch(urls, '*scixplorer.org*')) eq 0 && total(strmatch(urls, '*.adsabs.*')) eq 0) then begin
    scix_search = 'https://' + 'scixplorer.org/search?p_=0&q='
    scix_tail   = '&sort=date+desc%2C+bibcode+desc&d=general'

    if bibhash.haskey('author') then begin
      ;; SciX author search
      tmp = clean_names(bibhash('author'), names=authors)
      first_author = strreplace(authors[0], ' ', '+', n=10)
      url = scix_search + 'author%3A%22^' + first_author + '%22' + scix_tail
      red_append, urls, url
    endif
    if bibhash.haskey('title') then begin
      ;; SciX title search
      tstring = red_strreplace(bibhash('title'), ' ', '+', n = 100)
      url = scix_search + 'title%3A%22' + tstring + '%22' + scix_tail
      red_append, urls, url
    endif
;    if bibhash.haskey('title') then begin
;      ;; Google scholar
;      tstring = red_strreplace(bibhash['title'], ' ', '+', n = 100)
;      scholar_base = 'https://' + '://google.com'
;      url = scholar_base + '/scholar?as_q=' + tstring
;      red_append, urls, url
;    endif
    if bibhash.haskey('title') then begin
      ;; Google scholar
      tstring = red_strreplace(bibhash('title'), ' ', '+', n = 100)
      url = 'https://scholar.google.com/scholar?as_q='+tstring
      red_append, urls, url
    endif
  endif
  
  ;; Start with a link to the bibitem itself
  file_mkdir, 'bibitems/'
  openw, lun, 'bibitems/'+bibhash['bibtag']+'.bib', /get_lun
  printf, lun, bibhash['bibitem'], format = '(a0)'
  free_lun, lun
  ;;red_append, links, '<a href="bibitems/'+bibhash['bibtag']+'.bib"><span style="font-family: Arial; background-color:black; color:white; padding-left: 0.1em; padding-right: 0.1em">B&#x026A;&#x0299;</span></a>'
  red_append, links, '<a href="bibitems/'+bibhash['bibtag']+'.bib"><span style="' + bib_style + '">B&#x026A;&#x0299;</span></a>'

  if n_elements(urls) gt 0 then begin
    
    ;; Remove duplicates from urls
    urls = urls[uniq(urls, sort(urls))]
    
    ;; Now construct the links to be added to the text fields
    undefine, urltags
    
    for iurl = 0, n_elements(urls)-1 do begin
      case 1 of
        strmatch(urls[iurl], '*doi.org*') : begin
;          urltag = '<span style="font-family: Arial; background-color:#fbc02d; color: black; padding-left: 0.1em; padding-right: 0.1em">doi</span>' 
          urltag = '<span style="' + doi_style + '">doi</span>' 
        end
        
        strmatch(urls[iurl], '*pdf') : begin
          case 1 of
            strmatch(urls[iurl], '*/arxiv.org/*') : $
               urltag = '<span style="' + arxiv_style + '">pdf</span>'
            strmatch(urls[iurl], '*/www.aanda.org/articles/aa/pdf/forth/*') : $
               urltag = '<span style="' + aanda_style + '">pdf</span>'
            strmatch(urls[iurl], '*articles.adsabs.*') : $
               urltag = '<span style="' + scix_style + '">pdf</span>'
            strmatch(urls[iurl], '*mnras*') : $
               urltag = '<span style="' + base_style + 'background-color: #f5f7fa; color: white;">pdf</span>'
            else : $
               urltag = '<span style="' + default_style + '">pdf</span>'
          endcase
        end

        strmatch(urls[iurl], '*scholar.google*') : $
           urltag = '<span style="' + scholar_style + '"><span style="color:blue">t</span><span style="color:red">i</span><span style="color: #f1c40f">t</span><span style="color:blue">l</span><span style="color:green">e</span><span style="color:red">?</span></span>'
        ;;urltag = '<span style="font-family: Arial; background-color:#f4f6f7; padding-left: 0.1em; padding-right: 0.1em"><span style="color:blue">t</span><span style="color:red">i</span><span style="color: #f1c40f">t</span><span style="color:blue">l</span><span style="color:green">e</span><span style="color:red">?</span></span>'
        
        ;; SciX search and article buttons
        strmatch(urls[iurl], '*scixplorer.org*search*author*') : $
          urltag = '<span style="' + scix_style + '">author?</span>'
        strmatch(urls[iurl], '*scixplorer.org*search*title*') : $
           urltag = '<span style="' + scix_style + '">title?</span>'
        strmatch(urls[iurl], '*scixplorer.org*') : $
          urltag = '<span style="' + scix_style + '">SciX</span>'

        ;; Legacy ADS scan/pdf buttons for pre-2001 articles
        strmatch(urls[iurl], '*articles.adsabs.*pdf') : $
          urltag = '<span style="' + scix_style + '">pdf</span>'
        strmatch(urls[iurl], '*articles.adsabs.*ADS_PDF') : $
           urltag = '<span style="' + scix_style + '">pdf</span>'
        strmatch(urls[iurl], '*articles.adsabs.*ADS_SCAN') : $
          urltag = '<span style="' + scix_style + '">scan</span>'
        strmatch(urls[iurl], '*articles.adsabs*/full/*') : $
          urltag = '<span style="' + scix_style + '">scan</span>'
        strmatch(urls[iurl], '*.adsabs.*') : $
          urltag = '<span style="' + scix_style + '">SciX</span>'

        ;; DiVA and KB URN resolver links (matched together without altering the URLs)
        strmatch(urls[iurl], '*diva-portal.org*') or strmatch(urls[iurl], '*urn.kb.se*diva*') : $
          urltag = '<span style="' + diva_style + '">DiVA</span>'

        strmatch(urls[iurl], '*popularastronomi.se*') : $
          urltag = '<span style="' + popast_style + '">PopAst</span>'

        strmatch(urls[iurl], '*zenodo.org*') : $
          urltag = '<span style="' + zenodo_style + '">Zenodo</span>'

        strmatch(urls[iurl], '*uio.no*') : $
          urltag = '<span style="' + uio_style + '">UiO</span>'

;        strmatch(urls[iurl], '*researchgate.net*') : $
;          urltag = '<span style="font-family: Times; background-color: #45b39d; color: white; padding-left: 0.15em; padding-right: 0.15em;">R<sup>&#x0262;</sup></span>'
        strmatch(urls[iurl], '*researchgate.net/*') : $
           urltag = '<span style="' + base_style + 'font-family: Times; background-color: #45b39d; color: white;">R<sup>&#x0262;</sup></span>'

        strmatch(urls[iurl], '*/apod/*') : $
          urltag = '<span style="' + apod_style + '">APOD</span>'

        ;; Specific Handle.net institutional prefixes (zero network overhead)
        strmatch(urls[iurl], '*handle.net/10852/*') or strmatch(urls[iurl], '*handle.net/11250/*') : $
          urltag = '<span style="' + uio_style + '">UiO</span>'

        strmatch(urls[iurl], '*handle.net/1885/*') : $
          urltag = '<span style="' + anu_style + '">ANU</span>'

        ;; General fallback for remaining Handle.net links
        strmatch(urls[iurl], '*handle.net/*') : $
          urltag = '<span style="' + hdl_style + '">hdl</span>'

        strmatch(urls[iurl], '*github.com*') : $
          urltag = '<span style="' + github_style + '">GitHub</span>'
        
;        strmatch(urls[iurl], '*popularastronomi.se*') : urltag = '<span style="' + popast_style + '">PopAst</span>'
;        strmatch(urls[iurl], '*/zenodo.org/*') : urltag = 'Zenodo'
;        strmatch(urls[iurl], '*uio.no/*') : urltag = 'UiO'
;        strmatch(urls[iurl], '*researchgate.net/*') : urltag = '<span style="font-family: Times; background-color: #45b39d; color: white; padding-left: 0.15em; padding-right: 0.15em;">R<sup>&#x0262;</sup></span>'
;        strmatch(urls[iurl], '*/apod/*') : urltag = 'APOD'
;        strmatch(urls[iurl], '*handle.net/*') : urltag = '<span style="' + base_style + 'color: white; background-color: red;">hdl</span>'
;        strmatch(urls[iurl], '*://github.com*') : urltag = '<span style="font-family: Arial;">GitHub</span>'
        strmatch(urls[iurl], '*/arxiv.org/html*') : urltag = '<span style="' + arxiv_style + '">html</span>'
        strmatch(urls[iurl], '*/arxiv.org/*') : urltag = '<span style="' + arxiv_style + '">arXiv</span>'
        else : begin
          urlsplt = strsplit(urls[iurl], '/', /extract)
          site = urlsplt[1]
          sitesplt = strsplit(site, '.', /extract)
;          urltag = strupcase(sitesplt[-2])
          case site of
            'www.popularastronomi.se' : urltag = '<span style="' + popast_style + '">PopAst</span>'
            'uio'                     : urltag = '<span style="' + uio_style + '">UiO</span>'
            else                      : urltag = '<span style="' + default_style + '">' + strupcase(sitesplt[-2]) + '</span>'
;         'www.popularastronomi.se' : urltag = '<span style="' + popast_style + '">PopAst</span>'
;            'uio' : urltag = 'UiO'
;            else : urltag = strupcase(sitesplt[-2])
          endcase 
        end
      endcase
      red_append, urltags, urltag
    endfor
    
    indx = sort(urltags)
    urls = urls[indx]
    urltags = urltags[indx]
    
    for iurl = 0, n_elements(urls)-1 do begin
      red_append, links, '<a href="'+urls[iurl]+'" target="_blank" rel="noopener noreferrer">'+urltags[iurl]+'</a>'
    endfor
    
  endif
  
  links = strjoin(links, ' ')
  
  return, links
  
end


function make_links_old, bibhash

;  stop
  if 0 then begin
    ads_token = 'kqx1n5AREPgGvfMKF3foSHQizew49iHIlvo5sl5Y'
;    ;; First do a query to see if there are esources - or is the count in the resolver output enough?
;    query = ''
;    oUrl_query = OBJ_NEW('IDLnetUrl' $
;                         , URL_SCHEME   = 'hhtps' $
;                         , URL_HOSTNAME = 'api.adsabs.harvard.edu' $
;                         , URL_PATH     = 'v1/search/query' $
;                         , URL_QUERY    = query $
;                         , HEADERS      = 'Authorization: Bearer' + ads_token $
;                         , URL_QUERY    = '' $
;                        )
;    oUrl_query -> SetProperty, HEADERS = 'Authorization: Bearer ' + ads_token
;    qoutput = oUrl_query -> Get()
    ;; If there are, then get the urls to them
    oUrl_resolver = OBJ_NEW('IDLnetUrl' $
                            , URL_SCHEME   = 'https' $
                            , URL_HOSTNAME = 'api.adsabs.harvard.edu' $
                            , URL_PATH     = 'v1/resolver/'+bibhash['bibtag']+'/esource' $
                            ;; , URL_PATH     = 'v1/resolver/1996AdSpR..17d.189D/esource' $
                           )
    oUrl_resolver -> SetProperty, HEADERS = 'Authorization: Bearer ' + ads_token

    routput = oUrl_resolver -> Get(/string)
    routput = json_parse(routput)
    ;; If there are ESOURCEs, then there is a "links" record in routput:
;    {
;       "service": "",
;       "action": "display",
;       "links": {
;          "count": 2,
;          "bibcode": "1996A&A...305..343M",
;          "link_type": "ESOURCE",
;          "records": [
;             {
;                "title": "https://articles.adsabs.harvard.edu/pdf/1996A%26A...305..343M",
;                "url": "https://articles.adsabs.harvard.edu/pdf/1996A%26A...305..343M",
;                "link_type": "ESOURCE|ADS_PDF"
;             },
;             {
;                "title": "http://articles.adsabs.harvard.edu/full/1996A%26A...305..343M",
;                "url": "http://articles.adsabs.harvard.edu/full/1996A%26A...305..343M",
;                "link_type": "ESOURCE|ADS_SCAN"
;             }
;          ]
;       }
;    }



    
    
  endif
  
  ;; Make links to ADS, arXiv, etc.
  undefine, links

  ;; Look for a local copy
  url = local_copy_url(bibhash['bibtag'], count = Nlocal)
  if Nlocal gt 0 then red_append, urls, url
  
  ;; If the bibtag is an ADS tag, construct a URL from it
  if strmatch(bibhash['bibtag'], '[0-9]*') then begin
    ui_ads = 'https://' + 'ui.adsabs.harvard.edu'
    art_ads = 'https://' + 'articles.adsabs.harvard.edu'

    url = ui_ads + '/abs/' + bibhash['bibtag']
    url = red_strreplace(url, '&', '%26', n = 10)
    red_append, urls, url

    ;; Safely verify that 'volume' and 'year' exist before evaluating them
    has_vol  = bibhash.haskey('volume')
    has_year = bibhash.haskey('year')

    if (strmatch(bibhash['bibtag'], '*A&AS*') && has_vol && long(bibhash['volume']) lt 116) $
       or (strmatch(bibhash['bibtag'], '*A&A*') && has_year && long(bibhash['year']) lt 2001) then begin
      url = art_ads + '/cgi-bin/nph-iarticle_query?' $
             + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10) + '&defaultprint=YES&filetype=.pdf'
      red_append, urls, url
      url = art_ads + '/full/' $
            + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10)
      red_append, urls, url
    endif
  endif
;  ;; If the bibtag is an ADS tag, construct a URL from it
;  if strmatch(bibhash['bibtag'], '[0-9]*') then begin
;    url = 'https://ui.adsabs.harvard.edu/abs/'+bibhash['bibtag'] ;+'/abstract'
;    url = red_strreplace(url, '&', '%26', n = 10)
;    red_append, urls, url
;
;    ;; If the bibtag is for an A&A paper from before 2001, then
;    ;; construct a link to the pdf on ADS.
;    ;; Note, A&AS from before volume 116.
;    if (strmatch(bibhash['bibtag'], '*A&AS*') && long(bibhash['volume']) lt 116) $
;       or (strmatch(bibhash['bibtag'], '*A&A*') && long(bibhash['year']) lt 2001) then begin
;      url =  'https://articles.adsabs.harvard.edu/cgi-bin/nph-iarticle_query?' $
;             + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10) + '&defaultprint=YES&filetype=.pdf'
;      red_append, urls, url
;      url = 'https://articles.adsabs.harvard.edu/full/' $
;            + red_strreplace(bibhash['bibtag'], '&', '%26', n = 10)
;      red_append, urls, url
;    endif
;  endif

  ;; url field
  if bibhash.haskey('url') then begin
    url = red_strreplace(bibhash['url'], "'", '', n = 6)
    red_append, urls, url
  endif

  ;; eprint field
  if bibhash.haskey('eprint') then begin
    if ~bibhash.haskey('archiveprefix') || bibhash['archiveprefix'] eq 'arXiv' then begin
      base_arxiv = 'https://' + 'arxiv.org'
      url = base_arxiv + '/abs/' + bibhash['eprint']
      red_append, urls, url
      url = base_arxiv + '/pdf/' + bibhash['eprint'] + '.pdf'
      red_append, urls, url
      
      ;; Ensure 'year' exists before checking string length or numeric value
      if bibhash.haskey('year') then begin
        if strlen(bibhash['year']) gt 4 || long(bibhash['year']) ge 2024 then begin
          url = base_arxiv + '/html/' + bibhash['eprint']
          red_append, urls, url
        endif
      endif
    endif
  endif

  ;; note field
  if bibhash.haskey('note') then begin
    tmpsplt = strsplit(bibhash['note'], '{"}', /extract)
    indx = where(strmatch(tmpsplt,'http*'),Nmatch)
    if Nmatch gt 0 then begin
      url = tmpsplt[indx]
      url = red_strreplace(url, '&', '%26', n = 10)
      url = strreplace(url, 'http://arxiv', 'https://arxiv')
      red_append, urls, url
      ;; If the note field was a url, then remove it so it's
      ;; not included in the text field.
      bibhash.remove, ['note']
    endif
  endif

  ;; adsurl field
  if bibhash.haskey('adsurl') then begin
    url = red_strreplace(bibhash['adsurl'], "'", '', n = 6)
    url = red_strreplace(url, '"', '', n = 6)
    url = red_strreplace(url, '&', '%26', n = 10)
    url = strreplace(url, 'http://adsabs', 'https://ui.adsabs')
    url = strreplace(url, '{', '')
    url = strreplace(url, '}', '')
    red_append, urls, url
  endif
  
  ;; doi field
  if bibhash.haskey('doi') then begin
    doi = red_strreplace(bibhash['doi'], '"', '', n = 2)
    red_append, urls, 'https://doi.org/'+doi
  endif

  ;; Clean the urls
  for iurl = 0, n_elements(urls)-1 do begin
    urls[iurl] = red_strreplace(urls[iurl], '"', '', n = 6)
  endfor                        ; iurl


  if n_elements(urls) eq 0 || total(strmatch(urls, '*.adsabs.*')) eq 0 then begin
    ;; Construct a search url if there is no ADS url already
;    if bibhash.haskey('doi') then begin
;      ;; ADS search
;      dstring = red_strreplace(bibhash('doi'), '/', '%2F', n = 100)
;;      url = 'https://ui.adsabs.harvard.edu/search/q=doi%3A%22'+dstring+'%22&sort=date%20desc%2C%20bibcode%20desc&p_=0'
;      url = 'https://ui.adsabs.harvard.edu/abs/doi:'+dstring
;;      https://ui.adsabs.harvard.edu/abs/doi:10.26033/80fq-dn90 ;      print, url
;;      stop
;      red_append, urls, url
;    endif else
    if bibhash.haskey('author') then begin
      ;; ADS author search
      tmp = clean_names(bibhash('author'), names=authors)
      first_author = strreplace(authors[0], ' ', '%20', n=10)
      url = 'https://ui.adsabs.harvard.edu/search/q=author%3A%22^'+first_author+'%22&sort=date%20desc%2C%20bibcode%20desc&p_=0'
      red_append, urls, url
    endif
    if bibhash.haskey('title') then begin
      ;; ADS title search
      tstring = red_strreplace(bibhash('title'), ' ', '%20', n = 100)
      url = 'https://ui.adsabs.harvard.edu/search/q=title%3A%22'+tstring+'%22&sort=date%20desc%2C%20bibcode%20desc&p_=0'
      red_append, urls, url
    endif
    if bibhash.haskey('title') then begin
      ;; Google scholar
      tstring = red_strreplace(bibhash('title'), ' ', '+', n = 100)
      url = 'https://scholar.google.com/scholar?as_q='+tstring
      red_append, urls, url
    endif
  endif
  
  
  
  ;; Start with a link to the bibitem itself
  file_mkdir, 'bibitems/'
  openw, lun, 'bibitems/'+bibhash['bibtag']+'.bib', /get_lun
  printf, lun, bibhash['bibitem'], format = '(a0)'
  free_lun, lun
  red_append, links, '<a href="bibitems/'+bibhash['bibtag']+'.bib"><span style="font-family: Arial; background-color:black; color:white; padding-left: 0.1em; padding-right: 0.1em">B&#x026A;&#x0299;</span></a>'
  
  if n_elements(urls) gt 0 then begin
    
;     hprint, urls
;     print
;     hprint, urls[uniq(urls, sort(urls))]
;     
;     stop
    ;; Remove duplicates from urls
    urls = urls[uniq(urls, sort(urls))]
    
    ;; Now construct the links to be added to the text fields
    undefine, urltags
    
    for iurl = 0, n_elements(urls)-1 do begin
      case 1 of
        strmatch(urls[iurl], '*doi.org*') : begin
          urltag = '<span style="font-family: Arial; background-color:#fbc02d; color: black; padding-left: 0.1em; padding-right: 0.1em">doi</span>' 
        end
        
        strmatch(urls[iurl], '*pdf') : begin
          case 1 of
            strmatch(urls[iurl], '*/arxiv.org/*') : urltag = '<span style="font-family: Arial; background-color:#c62828; color:white; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
            strmatch(urls[iurl], '*/www.aanda.org/articles/aa/pdf/forth/*') : urltag = '<span style="font-family: Arial; color: #81d4fa ; background-color: #0d47a1; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
            strmatch(urls[iurl], '*articles.adsabs.*') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
            strmatch(urls[iurl], '*mnras*') : urltag = '<span style="font-family: Arial; background-color:#f5f7fa; color:white; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
            else : urltag = '<span style="font-family: Arial;">pdf</span>'
          endcase
        end
;                  strmatch(url, '*/urn.kb.se/*') : urltag = 'KB'
;                  strmatch(url, '*/urn.nb.no/*') : urltag = 'NB'
;        strmatch(urls[iurl], '*scholar.google*') : urltag = 'Scholar'
        strmatch(urls[iurl], '*scholar.google*') : urltag = '<span style="font-family: Arial; background-color:#f4f6f7; padding-left: 0.1em; padding-right: 0.1em"><span style="color:blue">t</span><span style="color:red">i</span><span style="color: #f1c40f">t</span><span style="color:blue">l</span><span style="color:green">e</span><span style="color:red">?</span></span>'
        strmatch(urls[iurl], '*.adsabs.*search*author*') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">author?</span>'
        strmatch(urls[iurl], '*.adsabs.*search*title*') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">title?</span>'
        strmatch(urls[iurl], '*articles.adsabs.*pdf') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
        strmatch(urls[iurl], '*articles.adsabs.*ADS_PDF') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">pdf</span>'
        strmatch(urls[iurl], '*articles.adsabs.*ADS_SCAN') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">scan</span>'
        strmatch(urls[iurl], '*articles.adsabs*/full/*') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">scan</span>'
        strmatch(urls[iurl], '*.adsabs.*') : urltag = '<span style="font-family: Arial; background-color:#42a5f5; color:white; padding-left: 0.1em; padding-right: 0.1em">ads</span>'
        strmatch(urls[iurl], '*/zenodo.org/*') : urltag = 'Zenodo'
;                  strmatch(url, '*/stockholmuniversity.box.com/*') : urltag = 'SU'
        strmatch(urls[iurl], '*uio.no/*') : urltag = 'UiO'
        strmatch(urls[iurl], '*researchgate.net/*') : urltag = '<span style="font-family: Times; background-color: #45b39d; color:white; padding-left: 0.1em; padding-right: 0.1em">R<sup>&#x0262;</sup></span>'
;                  strmatch(url, '*su.se/*') : urltag = 'SU'
        strmatch(urls[iurl], '*/apod/*') : urltag = 'APOD'
        strmatch(urls[iurl], '*handle.net/*') : urltag = '<span style="font-family: Arial; color:white; background-color:red">hdl</span>'
        strmatch(urls[iurl], '*/github.com/*') : urltag = '<span style="font-family: Arial">GitHub</span>'
        strmatch(urls[iurl], '*/arxiv.org/html*') : urltag = '<span style="font-family: Arial; background-color:#c62828; color:white; padding-left: 0.1em; padding-right: 0.1em">html</span>'
        strmatch(urls[iurl], '*/arxiv.org/*') : urltag = '<span style="font-family: Arial; background-color:#c62828; color:white; padding-left: 0.1em; padding-right: 0.1em">arXiv</span>'
        else : begin
          urlsplt = strsplit(urls[iurl], '/', /extract)
          site = urlsplt[1]
          sitesplt = strsplit(site, '.', /extract)
          urltag = strupcase(sitesplt[-2])
          case site of
;                        'arxiv' : urltag = 'arXiv'
            'www.popularastronomi.se' : urltag = 'PopAst'
            'uio' : urltag = 'UiO'
            else : urltag = strupcase(sitesplt[-2])
                                ;                       urltag='URL'
          endcase 
        end
      endcase
      red_append, urltags, urltag
;      print, urls
;      print, urltags
    endfor                      ; iurl
    
    indx = sort(urltags)
    urls = urls[indx]
    urltags = urltags[indx]
    
    for iurl = 0, n_elements(urls)-1 do begin
      red_append, links, '<a href="'+urls[iurl]+'" target="_blank" rel="noopener noreferrer">'+urltags[iurl]+'</a>'
    endfor                      ; iurl
    
  endif
  
  links = strjoin(links, ' ')
  
  
  return, links
  
end                             ; make_links

function make_item, bibhash
  
  Nnam_max = 10
  
  textfield = ''
  UsedAuthor = 0
  UsedEditor = 0

  ;; The author/editor field
  ;; Should change "and others" to "et al."
  if bibhash.HasKey('author') then begin

    author = clean_names(bibhash['author'], names = author_names, Nnam_max = Nnam_max)
    
    textfield += author
    UsedAuthor = 1

  endif

  if bibhash.HasKey('editor') then begin

    editor = clean_names(bibhash['editor'], nnames = Nnames, names = editor_names)

    if ~UsedAuthor then begin
      if Nnames eq 1 then textfield += editor + ', ed.' else textfield += editor + ', eds.'
      UsedEditor = 1            ; Don't repeat the editor below
    endif
    
  endif                         ;else stop

  ;; At this point, we could loop author_names and editor_names,
  ;; adding bibhash['bibtag'] (avoiding duplicates!) to a file named
  ;; after the individual authors/editors. The so created lists of
  ;; bibtags for authors/editors could then be made available or even
  ;; turned into web pages and/or ADS search links.
  
  ;; The title field
  if bibhash.HasKey('title') then begin
    if textfield ne '' then  textfield += ', '
    textfield += '"<span style="color:#002F5F">'+bibhash['title']+'</span>"'
    ;;textfield += '&ldquo;<span style="color:#002F5F">'+bibhash['title']+'</span>&rdquo;'
  endif

  ;; How published
  case bibhash['bibtype'] of

    '@ARTICLE' : textfield += ', <i>' + bibhash['journal']+'</i>'

    '@PROCEEDINGS' : begin
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textfield += editor + ', ed.' else  textfield += editor + ', eds.'
          ;;textfield +=  ', ' + bibhash['editor']+ ', ed.'
        endif
        if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
        if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
      endif
    end

    '@CONFERENCE' : begin
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textfield += editor + ', ed.' else  textfield += editor + ', eds.'
          ;;textfield +=  ', ' + bibhash['editor']+ ', ed.'
        endif
        if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
        if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
      endif
    end

    '@INPROCEEDINGS' : begin
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textfield += ', in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textfield += editor + ', ed.' else  textfield += editor + ', eds.'
          ;;textfield +=  bibhash['editor']+ ', ed.'
          if bibhash.HasKey('booktitle') then  $
             textfield += ', <i>'+clean_string(bibhash['booktitle'])+'</i>'
          if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            textfield += ' <i>'+clean_string(bibhash['booktitle'])+'</i>'
            if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textfield += ' ' + bibhash['series']
          endelse 
        endelse
      endif
    end

    '@INCOLLECTION' : begin
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textfield += ', in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textfield += editor + ', ed.' else  textfield += editor + ', eds.'
          ;;textfield +=  bibhash['editor']+ ', ed.'
          if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
          if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            textfield += ' <i>'+bibhash['booktitle']+'</i>'
            if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textfield += ' ' + bibhash['series']
          endelse 
        endelse
;           if ~UsedEditor && bibhash.HasKey('editor') then textfield +=  bibhash['editor']+ ', ed.'
;           if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
;           if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
      endif
    end

    '@INBOOK' : begin
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textfield += ', in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textfield += editor + ', ed.' else  textfield += editor + ', eds.'
          ;;textfield +=  bibhash['editor']+ ', ed.'
          if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
          if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            textfield += ' <i>'+bibhash['booktitle']+'</i>'
            if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textfield += ' ' + bibhash['series']
          endelse 
        endelse
;           if ~UsedEditor && bibhash.HasKey('editor') then textfield +=  bibhash['editor']+ ', ed.'
;           if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
;           if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
      endif
    end

    '@MASTERSTHESIS' : begin
      if bibhash.HasKey('type') then thesistype = bibhash['type'] else thesistype = 'MSc thesis'
      textfield += ', ' + thesistype
      if bibhash.HasKey('school') then textfield += ', ' + bibhash['school'] 
    end

    '@PHDTHESIS' : begin
      if bibhash.HasKey('type') then thesistype = bibhash['type'] else thesistype = 'PhD thesis'
      textfield += ', ' + thesistype
      if bibhash.HasKey('school') then textfield += ', ' + bibhash['school'] 
    end

    '@TECHREPORT' : begin
      if bibhash.HasKey('institution') then textfield += ', ' + bibhash['institution'] 
      if bibhash.HasKey('type') then reporttype = bibhash['type'] else reporttype = 'Tech. report'
      textfield += ', ' + reporttype
    end

    '@BOOK' : begin
      if bibhash.HasKey('publisher') then textfield += ', ' + bibhash['publisher'] 
    end

    '@UNPUBLISHED' : 

    '@MISC' : begin
      if bibhash.HasKey('howpublished') then textfield += ', ' + bibhash['howpublished'] 
    end

    ;; ADS uses @Software for ASCL records; show them like @Misc.
    '@SOFTWARE' : begin
      if bibhash.HasKey('howpublished') then textfield += ', ' + bibhash['howpublished'] 
    end

    else : stop
    
  endcase

  ;; Volume(number):pages
  if bibhash.HasKey('volume') || bibhash.HasKey('number') || bibhash.HasKey('pages') then begin
    textfield += ', '
    if bibhash.HasKey('volume') then textfield += '<b>'+bibhash['volume']+'</b>'
    if bibhash.HasKey('number') then textfield += '('+bibhash['number']+')'
    if bibhash.HasKey('volume') || bibhash.HasKey('number') then begin
      if bibhash.HasKey('pages')  then textfield += ':'+bibhash['pages']
    endif else begin
      if bibhash.HasKey('pages')  then textfield += ' p. '+bibhash['pages']
    endelse
  endif
  
  ;; Year
  if bibhash.HasKey('year')  then textfield += ', '+bibhash['year']

  ;; The note field (sans urls removed in make_links)
  if bibhash.HasKey('note')  then textfield += '. '+bibhash['note']
  
  return, textfield + '.'

end                             ; make_item

function make_item2, bibhash

  ;; For VR report: TAB separated items:
  ;; author1; author2; ... author2; TAB title TAB year TAB journal or equivalent TAB bibtag 
  
  UsedAuthor = 0
  UsedEditor = 0
  
  ;; The author/editor field
  ;; Should change "and others" to "et al."
  if bibhash.HasKey('author') then begin

    author = clean_names(bibhash['author'], names = author_names, /report)
    
    red_append, textfield, author
    UsedAuthor = 1

  endif

  if bibhash.HasKey('editor') then begin

    editor = clean_names(bibhash['editor'], nnames = Nnames, names = editor_names, /report)

    if ~UsedAuthor then begin
      if Nnames eq 1 then red_append, textfield, editor + ', ed.' else red_append, textfield, editor + ', eds.'
      UsedEditor = 1            ; Don't repeat the editor below
    endif
    
  endif                         ;else stop

  if n_elements(textfield) eq 0 then textfield = ' ' 
  
  ;; The title field
  if bibhash.HasKey('title') then red_append, textfield, bibhash['title'] else red_append, textfield, ' ' 

  ;; Year
  if bibhash.HasKey('year')  then red_append, textfield, bibhash['year'] else red_append, textfield, ' ' 

  
  ;; How published
  case bibhash['bibtype'] of

    '@ARTICLE' : red_append, textfield, bibhash['journal']

    '@PROCEEDINGS' : begin
      textf = ''
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          ;; Fixed typo: append to textf instead of textfield
          if Nnames eq 1 then textf += editor + ', ed.' else textf += editor + ', eds.'
        endif
        if bibhash.HasKey('booktitle') then textf += ', '+bibhash['booktitle']
        if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
      endif
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@CONFERENCE' : begin
      textf = ''
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textf += editor + ', ed.' else  textf += editor + ', eds.'
          ;;textfield +=  ', ' + bibhash['editor']+ ', ed.'
        endif
        if bibhash.HasKey('booktitle') then textf += ', '+bibhash['booktitle']
        if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
      endif
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@INPROCEEDINGS' : begin
      textf = ''
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textf += 'in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textf += editor + ', ed.' else  textf += editor + ', eds.'
          ;;textfield +=  bibhash['editor']+ ', ed.'
          if bibhash.HasKey('booktitle') then  $
             textf += ', '+clean_string(bibhash['booktitle'])
          if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            textf += ' '+clean_string(bibhash['booktitle'])
            if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textf += ' ' + bibhash['series']
          endelse 
        endelse
      endif
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end 

    '@INCOLLECTION' : begin
      textf = ''
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textf += 'in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textf += editor + ', ed.' else  textf += editor + ', eds.'
          ;;textfield +=  bibhash['editor']+ ', ed.'
          if bibhash.HasKey('booktitle') then textf += ', '+bibhash['booktitle']
          if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            textf += ' '+bibhash['booktitle']
            if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textf += ' ' + bibhash['series']
          endelse 
        endelse
;           if ~UsedEditor && bibhash.HasKey('editor') then textfield +=  bibhash['editor']+ ', ed.'
;           if bibhash.HasKey('booktitle') then textfield += ', <i>'+bibhash['booktitle']+'</i>'
;           if bibhash.HasKey('series') then textfield += ', ' + bibhash['series']
      endif
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@INBOOK' : begin
      textf = ''
      if bibhash.HasKey('booktitle') || bibhash.HasKey('series') then begin
        textf += 'in '
        if ~UsedEditor && bibhash.HasKey('editor') then begin
          editor = clean_names(bibhash['editor'], nnames = Nnames)
          if Nnames eq 1 then textf += editor + ', ed.' else textf += editor + ', eds.'
          if bibhash.HasKey('booktitle') then textf += ', '+bibhash['booktitle']
          if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
        endif else begin
          if bibhash.HasKey('booktitle') then begin
            ;; Fixed typo: append to textf instead of textfield
            textf += ' '+bibhash['booktitle']
            if bibhash.HasKey('series') then textf += ', ' + bibhash['series']
          endif else begin
            if bibhash.HasKey('series') then textf += ' ' + bibhash['series']
          endelse 
        endelse
      endif
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end


    '@MASTERSTHESIS' : begin
      textf = ''
      if bibhash.HasKey('type') then thesistype = bibhash['type'] else thesistype = 'MSc thesis'
      textf += thesistype
      if bibhash.HasKey('school') then textf += ', ' + bibhash['school'] 
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@PHDTHESIS' : begin
      textf = ''
      if bibhash.HasKey('type') then thesistype = bibhash['type'] else thesistype = 'PhD thesis'
      textf += thesistype
      if bibhash.HasKey('school') then textf += ', ' + bibhash['school'] 
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@TECHREPORT' : begin
      textf = ''
      if bibhash.HasKey('type') then reporttype = bibhash['type'] else reporttype = 'Tech. report'
      textf += reporttype
      if bibhash.HasKey('institution') then textf += ', ' + bibhash['institution'] 
      if textf ne '' then red_append, textfield, textf else red_append, textfield, ' ' 
    end

    '@BOOK' : begin
      if bibhash.HasKey('publisher') then $
         red_append, textfield, bibhash['publisher'] else red_append, textfield, ' ' 
    end

    '@UNPUBLISHED' : 

    '@MISC' : begin
      if bibhash.HasKey('howpublished') then $
         red_append, textfield, bibhash['howpublished'] else red_append, textfield, ' ' 
    end

    ;; ADS uses @Software for ASCL records; show them like @Misc.
    '@SOFTWARE' : begin
      if bibhash.HasKey('howpublished') then $
         red_append, textfield, bibhash['howpublished'] else red_append, textfield, ' ' 
    end
  
    else : stop
    
  endcase

  red_append, textfield, bibhash['bibtag']

  if bibhash.HasKey('doi') then begin
    red_append, textfield, bibhash['doi']
  endif                         ;else stop

  ;; Convert HTML entities back to plain text one column at a time.
  for i = 0, n_elements(textfield)-1 do begin
    textfield[i] = strreplace(textfield[i], '&amp;', '&', n = 100)
    textfield[i] = strreplace(textfield[i], '&lt;', '<', n = 100)
    textfield[i] = strreplace(textfield[i], '&gt;', '>', n = 100)
  endfor

  return, strjoin(textfield, '	')

end                             ; make_item2


;files = file_search('svst-*.bib', count = Nfiles)
files = file_search(['svst-[12][0-9][0-9][0-9]' + ['', '-ref', '-sci'] $
                     , 'svst-unpublished' + ['', '-ref', '-sci']] $
                    +'.bib', count = Nfiles)

years = strmid(files, 5, 4)
years = years[uniq(years, sort(years))]
years = reverse(years)
Nyears = n_elements(years)

Nref = lonarr(Nyears)
Nsci = lonarr(Nyears)
Nother = lonarr(Nyears)

file_mkdir, 'html_parts/'
file_mkdir, 'reports/'

undefine, toc

openw, blun, 'all-bibs.bib', /get_lun

for iyear = 0, Nyears-1 do begin

  files = file_search('svst-'+years[iyear]+'*.bib', count = Nfiles)

  if years[iyear] eq 'unpu' then begin
    years[iyear] = 'Unpublished'
;    br = '<br>'
  endif else begin
;    br = ''
  endelse
  
;  id = years[iyear]

  tocstring = '<div>'
  if years[iyear] eq 'Unpublished' then begin
    tocstring += '<a href="#'+years[iyear]+'">TBP&nbsp;&nbsp;: </a>'
  endif else begin
    tocstring += '<a href="#'+years[iyear]+'">'+years[iyear]+' : </a>'
  end

  openw, ylun, 'html_parts/'+years[iyear]+'.html-part', /get_lun
  case years[iyear] of
    ;;    '0.6m' :        printf, ylun, '<h2 id="'+years[iyear]+'">Publications based on the 0.6 m telescope</h2>'
    'Unpublished' : printf, ylun, '<h2 id="'+years[iyear]+'">To be published</h2>'
    else :          printf, ylun, '<h2 id="'+years[iyear]+'">Publications from '+years[iyear]+'</h2>'
  endcase
  free_lun, ylun

  for ifile = 0, Nfiles-1 do begin

    file = files[ifile]
    hfile = 'html_parts/'+red_strreplace(file, '.bib', '.html-part')
    hfile2 = 'reports/'+red_strreplace(file, '.bib', '.txt')
    
    ;; Read the .bib file natively into a string array without spawning external cat processes
    n_lines = file_lines(file)
    bib = strarr(n_lines)
    openr, r_lun, file, /get_lun
    readf, r_lun, bib
    free_lun, r_lun
;    spawn, 'cat '+file, bib

;    ;; Skapa en temporär UTF-8-konverterad kopia av bib-filen
;    utf8_file = file + '-utf8'
;
;    ;; Låt Python konvertera alla TeX-accents och grekiska tecken till ren UTF-8
;    cmd = 'python3 -c "from pylatexenc.latex2text import LatexNodes2Text; ' + $
;          'tex = open(''' + file + ''', encoding=''utf-8'').read(); ' + $
;          'uni = LatexNodes2Text().latex_to_text(tex); ' + $
;          'open(''' + utf8_file + ''', ''w'', encoding=''utf-8'').write(uni)"'
;    spawn, cmd
;
;    ;; Läs in den färdigkonverterade UTF-8-filen istället
;    spawn, 'cat ' + utf8_file, bib
;    
;    ;; Ta bort den temporära filen så den inte skräpar ner
;    if file_test(utf8_file) then file_delete, utf8_file
;
;
    
    ipos = where(strmatch(bib, '@*'), Nitems)


    splitfile = strsplit(file, '-.', /extract)
    
    ;; The 0.6m file names will split differently
    if n_elements(splitfile) eq 5 then pubtyp = splitfile[3] else pubtyp = splitfile[2]

    if years[iyear] eq 'Unpublished' then begin
      tmp = 'TBP'
    endif else begin
      tmp = years[iyear]
    endelse

    case pubtyp of
      'ref' : begin
        Nref[iyear] = Nitems
        descstring = tmp + ' : Refereed journal articles ('+strtrim(Nitems, 2)+')'
        idlabel = 'R'
      end
      'sci' : begin
        Nsci[iyear] = Nitems
        descstring = tmp + ' : Other scientific publications ('+strtrim(Nitems, 2)+')'
        idlabel = 'S'
      end
      else  : begin
        Nother[iyear] = Nitems
        descstring = tmp + ' : Other publications ('+strtrim(Nitems, 2)+')'
        idlabel = 'O'
      end
    endcase

;    idd = id+idlabel
    tocstring += '<a href="#'+years[iyear]+idlabel+'"> '+idlabel+'</a>' 

    if Nitems eq 0 then continue ; No bib items in this file ; ; ; ; ; ; ;
        
    if file_modtime(file) lt file_modtime(hfile) then continue

    openw, hlun, hfile, /get_lun
    openw, hlun2, hfile2, /get_lun
    print, hfile


    printf, blun, bib, format = '(a0)'
    
    print, 'bib --> html: ', file

    printf, hlun, '<h3 id="'+years[iyear]+idlabel+'">'+descstring+'</h3>'

    red_append, ipos, n_elements(bib) ; Ending the last item

    undefine, texts, texts2, ids

    for iitem = 0, Nitems-1 do begin

      bibitem = bib[ipos[iitem]:ipos[iitem+1]-2]
      bibhash = parse_item(bibitem)

      if n_elements(bibhash) eq 0 then stop
      
      links = make_links(bibhash)

      text = make_item(bibhash) + ' ' + ' <span style="font-size:medium;color:#002F5F;font-family:''Courier New''">{' $
             + bibhash['bibtag'] + '}</span> <span style="font-size:medium">' + links + '</span>'

      red_append, texts, text
      red_append, ids, bibhash['bibtag']

      text2 = make_item2(bibhash)
      red_append, texts2, text2


    endfor                      ; iitem
    
    indx = sort(strupcase(texts))
    texts = texts[indx]
    ids = ids[indx]
    
    indx = sort(strupcase(texts2))
    texts2 = texts2[indx]
    
    for iitem = 0, Nitems-1 do begin

      printf, hlun, ' <p id="' + ids[iitem] + '">'              
      printf, hlun, ' '+texts[iitem]   
      printf, hlun, ' </p>'

      printf, hlun2, ' '+texts2[iitem]   
      
    endfor                      ; iitem

    free_lun, hlun, hlun2
    
  endfor                        ; ifile

  tocstring += '</div>'
  red_append, toc, tocstring

endfor                          ; iyear



free_lun, blun
;file_move, 'all-bibs.bib', 'svst.bib', /over
;spawn, 'cat svst-*bib > svst.bib'
spawn, 'cat svst-[12][0-9][0-9][0-9]*bib > svst.bib'
spawn, 'cp svst.bib ~/texmf/bibtex/bib/local/'


;; Sidebar with TOC
openw, tlun, 'html_parts/toc.html-part', /get_lun
printf, tlun, '<div class="sidebar">'
printf, tlun, '<b>Navigation</b><br>'
printf, tlun, '<div><a href="https://www.su.se/institute-for-solar-physics/">ISP</a></div>'
printf, tlun, '<div><a href="#top">Top</a></div>'
printf, tlun, toc, format = '(a0)'
printf, tlun, '<br>'
printf, tlun, '<br>'
printf, tlun, '</div>'
free_lun, tlun


openw, ulun, 'html_parts/updated.html-part', /get_lun
printf, ulun, ''
printf, ulun, '<p>This page was last updated on '+red_timestamp(/iso,/utc)+' UT.</p>'
free_lun, ulun


;; Assemble the parts
cmd = 'cd html_parts ; cat head.html-part toc.html-part body.html-part updated.html-part > svst-publications.html '
for iyear = 0, Nyears-1 do begin
  cmd += '; cat ' + years[iyear]+'.html-part '
  hfile = 'svst-' + strlowcase(years[iyear])+'-ref.html-part'
  if file_test('html_parts/'+hfile) then cmd += ' ' + hfile
  hfile = 'svst-' + strlowcase(years[iyear])+'-sci.html-part'
  if file_test('html_parts/'+hfile) then cmd += ' ' + hfile
  hfile = 'svst-' + strlowcase(years[iyear])+'.html-part'
  if file_test('html_parts/'+hfile) then cmd += ' ' + hfile
  cmd += ' >> svst-publications.html'
endfor                          ; iyear

cmd += '; cat ending.html-part >> svst-publications.html'
spawn, cmd
spawn, 'cp html_parts/svst-publications.html ./'


;; Make the plot

; openw, lun, 'svst_counts', /get_lun
; for iyear = 0, Nyears-1 do printf, lun, years[iyear], Nref[iyear], Nsci[iyear], Nother[iyear]
; free_lun, lun
; 
; openw, lun, 'svst_counts.ref', /get_lun
; for iyear = 0, Nyears-1 do printf, lun, years[iyear], Nref[iyear]
; free_lun, lun
; 
; openw, lun, 'svst_counts.all', /get_lun
; for iyear = 0, Nyears-1 do printf, lun, years[iyear], Nref[iyear] + Nsci[iyear] + Nother[iyear]
; free_lun, lun


colors = ['red', 'pink']
colors = ['dark green', 'green']
colors = [cgColor24([0, 47, 95]), cgColor24([155, 178, 206])] ; SU blå, Vatten
;colors = ['black', 'gray']
;colors = ['orange', 'yellow']

; ;; Read the data
; counts_all = rd_tfile("svst_counts.all",/auto,/convert)
; counts_ref = rd_tfile("svst_counts.ref",/auto,/convert)
; 
; ;; They are in reverse order
; counts_all = reverse(counts_all, 2)
; counts_ref = reverse(counts_ref, 2)
; 
; ;; Remove data from before 1985
; indx = where(counts_all[0, *] ge 1985)
; counts_all = counts_all[*, indx]
; counts_ref = counts_ref[*, indx]

;mxx = max([counts_all[0, *], counts_ref[0, *]])
;mnx = min([counts_all[0, *], counts_ref[0, *]])
;mxy = max(counts_all[1, *])
;mny = 0

date = red_timestamp(/iso, /ut)+' UT'

indx = where(years ne 'Unpublished' and years ne '0.6m', Npoints)
indx = reverse(indx)

years = years[indx]
Nref = Nref[indx]
Nsci = Nsci[indx]
Nother = Nother[indx]


;; Ensure no empty future years are padded onto the arrays
Npoints = n_elements(years)

;; Count only scientific publications (exclude Nother)
Nall = Nref + Nsci

;; Use actual calendar years as x-coordinates (1985.0 to 2026.0)
xyears = double(years)

;; Define major ticks strictly every 5 years (1985, 1990, ..., 2025)
n_ticks    = (max(long(years)) - 1985) / 5 + 1
tick_years = 1985.0d + dindgen(n_ticks) * 5.0d
tick_names = strtrim(string(long(tick_years)), 2)

cgPS_Open, 'svst_counts.png', /decomp

;; Use xminor = 5 for yearly sub-ticks and xticklen = -0.025 to make 5-year ticks clearly longer
cgPlot, [min(xyears), max(xyears)], [0, max(Nall) * 1.1], /nodata, $
        title = 'ISP/SST/SVST publications ' + date, charsize = 1.5, $
        xrange = [min(xyears) - 0.9, max(xyears) + 0.9], xstyle = 1, $
        yrange = [0, max(Nall) * 1.1], ystyle = 1, $
        xticks = n_ticks - 1, xtickv = tick_years, xtickname = tick_names, $
        xminor = 5, xticklen = -0.03;25

;; Draw each bar centered on its exact calendar year
hw = 0.4d
for i = 0, Npoints - 1 do begin
  x0 = xyears[i] - hw
  x1 = xyears[i] + hw
  if Nall[i] gt 0 then cgPolygon, [x0, x1, x1, x0], [0, 0, Nall[i], Nall[i]], /fill, fillcolor = colors[1], color = colors[1]
  if Nref[i] gt 0 then cgPolygon, [x0, x1, x1, x0], [0, 0, Nref[i], Nref[i]], /fill, fillcolor = colors[0], color = colors[0]
endfor


location = [0.15, 0.85]
cglegend, title = ['Refereed journal articles', 'Other scientific publications'] $
          , color = colors $ 
          , location = location $
          , vspace = 2.5 $
          , alignment = 0
cglegend, title = ['', ''] $
          , color = colors, thick = 30 $
          , location = location $
          , vspace = 2.5 $
          , alignment = 0

;; cgfixps didn't manage to rotate the seascape ps file to landscape
;; when I tested, so do it on the final png image instead.
cgPS_Close, /nofix, width = 1200
spawn, 'convert -trim -rotate "180" svst_counts.png svst_counts.png'
;spawn, 'convert -trim -rotate "180" svst_counts.ps svst_counts.ps'
spawn, 'convert svst_counts.png -resize 35% svst_counts_small.png'

;exit

;; Do the latex and github things below only if there are changes!
;; Maybe also for generating a new plot above.

;; Compile svst.tex cleanly and save full output to latex_debug.txt for troubleshooting
spawn, 'pdflatex -interaction=nonstopmode svst > latex_debug.txt 2>&1'
spawn, 'bibtex svst >> latex_debug.txt 2>&1'
spawn, 'pdflatex -interaction=nonstopmode svst >> latex_debug.txt 2>&1'
spawn, 'pdflatex -interaction=nonstopmode svst >> latex_debug.txt 2>&1'

no_git = !true                  ; Moved this part to deploy-publications.sh
;; Github
if ~keyword_set(no_git) then begin
  spawn, 'git commit kva60.bib svst.pdf svst.bib svst_counts.png -m "Automatic commit" ; git push'
endif

print

end
