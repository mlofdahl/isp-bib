;; staff2html.pro -- Make personal publication pages, <orcid>.html.
;;
;; For each ORCID iD in staff_pages.txt, make the page <orcid>.html
;; and the single bib file <orcid>.bib from the bib files in
;; staff/<orcid>/. Those files are written by staff_publications.py
;; (run that first), in the same layout as the svst-*.bib files:
;; <year>-ref.bib, <year>-sci.bib, <year>.bib and unpublished-ref.bib.
;; The person's name is read from staff/<orcid>/name.txt.
;;
;; The pages are made by bib2html_page (in bib2html_page.pro), the
;; same code that makes the main page, so they look the same. The
;; html parts are kept in staff/<orcid>/html_parts/.
;;
;; Run with: idl86 -e ".r staff2html"

;; Read the ORCID iDs: the first word of each line that is not empty
;; or a comment.
openr, lun, 'staff_pages.txt', /get_lun
line = ''
undefine, orcids
while ~eof(lun) do begin
  readf, lun, line
  line = strtrim((strsplit(line, '#', /extract, /preserve_null))[0], 2)
  if line eq '' then continue
  red_append, orcids, (strsplit(line, /extract))[0]
endwhile
free_lun, lun

;; The head and ending of the main page, used for all pages.
mainhead = rd_tfile('html_parts/head.html-part')
mainending = rd_tfile('html_parts/ending.html-part')

for iorcid = 0, n_elements(orcids)-1 do begin

  orcid = orcids[iorcid]
  bibdir = 'staff/' + orcid + '/'
  partsdir = bibdir + 'html_parts/'

  if ~file_test(bibdir + 'name.txt') then begin
    print, 'staff2html: no ' + bibdir + 'name.txt, run staff_publications.py first. Skipping ' + orcid
    continue
  endif
  name = strtrim((rd_tfile(bibdir + 'name.txt'))[0], 2)
  title = 'Publications by ' + name

  file_mkdir, partsdir

  ;; Head: the main page's head with the title changed.
  head = mainhead
  for i = 0, n_elements(head)-1 do $
     head[i] = red_strreplace(head[i], 'ISP and SST/SVST publications', title, n = 10)
  openw, lun, partsdir + 'head.html-part', /get_lun
  printf, lun, head, format = '(a0)'
  free_lun, lun

  ;; Body: banner and a short introduction.
  openw, lun, partsdir + 'body.html-part', /get_lun
  printf, lun, '<div style="font-family:arial;text-align: center;background-color:#002F5F;color:white;margin-left: 150px">'
  printf, lun, '<h1>   ' + title + '</h1>'
  printf, lun, '</div>'
  printf, lun, '<div class="body-text">'
  printf, lun, '<p>Publications with the ORCID iD <a href="https://orcid.org/' + orcid $
          + '" target="_blank" rel="noopener noreferrer">' + orcid + '</a>,'
  printf, lun, 'collected automatically from'
  printf, lun, '<a href="https://scixplorer.org/" target="_blank" rel="noopener noreferrer">SciX/ADS</a>'
  printf, lun, 'and from the public ORCID record. Publications that are also in the'
  printf, lun, '<a href="index.html">list of ISP and SST/SVST publications</a>'
  printf, lun, 'are shown with the curated records from that list.'
  printf, lun, 'See the'
  printf, lun, ' <small><span style="font-family: Arial; display: inline-block; padding:'
  printf, lun, '               0.05em 0.3em; border: 1px solid transparent;'
  printf, lun, '               border-radius: 3px; line-height: 1.2;'
  printf, lun, '               background-color: black; color:'
  printf, lun, '               white;">B&#x026A;&#x0299;</span></small>'
  printf, lun, 'links below for the individual bibliographic records or the single bibtex'
  printf, lun, 'file <tt><small><a href="' + orcid + '.bib">' + orcid + '.bib</a></small></tt>'
  printf, lun, 'with all the records.'
  printf, lun, ''
  free_lun, lun

  ;; Ending: same as the main page.
  openw, lun, partsdir + 'ending.html-part', /get_lun
  printf, lun, mainending, format = '(a0)'
  free_lun, lun

  bib2html_page, orcid + '.html', bibdir = bibdir, nameprefix = '' $
                 , partsdir = partsdir $
                 , sidebar = '<div><a href="index.html">All ISP/SST</a></div>'

  ;; The single bib file, in the same order as svst.bib.
  spawn, 'cat ' + bibdir + '[12][0-9][0-9][0-9]*.bib ' $
         + bibdir + 'unpublished*.bib > ' + orcid + '.bib 2> /dev/null'

  print, 'staff2html: wrote ' + orcid + '.html and ' + orcid + '.bib'

endfor                          ; iorcid

end
