;; Make the main ISP/SST/SVST page. The formatting routines and the
;; page-building code are in bib2html_page.pro, which is shared with
;; staff2html.pro (personal pages).
bib2html_page, 'svst-publications.html', bibdir = '', nameprefix = 'svst-' $
               , partsdir = 'html_parts/', reportdir = 'reports/' $
               , allbib = 'all-bibs.bib' $
               , years = years, Nref = Nref, Nsci = Nsci, Nother = Nother

;file_move, 'all-bibs.bib', 'svst.bib', /over
;spawn, 'cat svst-*bib > svst.bib'
spawn, 'cat svst-[12][0-9][0-9][0-9]*bib > svst.bib'
spawn, 'cp svst.bib ~/texmf/bibtex/bib/local/'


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
