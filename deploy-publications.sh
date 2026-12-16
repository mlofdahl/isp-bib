#!/bin/bash
# ====================================================================
# Script to build Publication Database locally and push to gh-pages
# ====================================================================

# 1. Clear out any old HTML files from the temporary deployment folder
rm -rf out-html
mkdir -p out-html

# IDL does not return an error status when a program stops (a "stop"
# statement or a run-time error), so its output is saved and searched.
# tee shows the output as usual and also writes it to the log file.
# Usage: run_idl <program> <log file>
run_idl () {
    idl86 -e ".r $1" 2>&1 | tee "$2"
    if grep -q -E "^% (Stop encountered|Execution halted|Attempt to|Compiled module.*error)|^% .*[Ee]rror" "$2"; then
        echo "Error: IDL stopped or reported an error while running $1 (see $2). Aborting before anything is pushed."
        # bib2html_page only rebuilds an html part when its bib file is
        # newer, so remove the part that was being written when IDL
        # stopped; otherwise the next run would skip it and keep it
        # half-written. The parts are in html_parts/ next to the bib file
        # (svst-2024-ref.bib -> html_parts/svst-2024-ref.html-part,
        # staff/<orcid>/2024-ref.bib -> staff/<orcid>/html_parts/2024-ref.html-part).
        last_bib=$(grep "bib --> html:" "$2" | tail -1 | awk '{print $NF}')
        if [ -n "$last_bib" ]; then
            part="$(dirname "$last_bib")/html_parts/$(basename "${last_bib%.bib}").html-part"
            rm -f "$part"
            echo "Removed $part so that it is rebuilt next time."
        fi
        exit 1
    fi
}

# 2. Run your local IDL program using idl86
run_idl bib2html idl-bib2html.log

# 2b. Personal publication pages, <orcid>.html, for the ORCID iDs in
#     staff_pages.txt. First update the bib files in staff/<orcid>/ (so
#     that edits in the svst files are included); if that fails (e.g. ADS
#     is not reachable), go on with the files from the last run.
if ! python3 staff_publications.py > /dev/null; then
    echo "Warning: staff_publications.py failed; the personal pages are made from the existing staff/ files."
fi
run_idl staff2html idl-staff2html.log

# 3. Safety check: Ensure the program actually generated the main file
if [ ! -f "svst-publications.html" ]; then
    echo "Error: svst-publications.html was not found in the root directory. Aborting."
    exit 1
fi

# 4. Copy the generated main file and rename it to index.html for GitHub Pages
cp svst-publications.html out-html/index.html
cp svst_counts.png out-html/

# 4b. Copy the personal pages and their bib files (only for the iDs that
#     are listed in staff_pages.txt now)
for orcid in $(sed -e 's/#.*//' staff_pages.txt | awk 'NF {print $1}'); do
    if [ -f "$orcid.html" ]; then
        cp "$orcid.html" "$orcid.bib" out-html/
    else
        echo "Warning: $orcid.html was not found!"
    fi
done

# 5. Also copy the entire bibitems/ folder into the deployment directory
#    The -r flag ensures all subfolders and individual files follow along
if [ -d "bibitems" ]; then
    cp -r bibitems out-html/
else
    echo "Warning: bibitems/ directory was not found!"
fi

# 6. Jump into the deployment folder
pushd out-html > /dev/null

# 7. Initialize a clean, isolated Git space and target gh-pages
git init
git checkout -b gh-pages

# 8. Commit the fresh HTML files and bibitems locally
git add .
git commit -m "Automated local publication database update with bibitems"

# 9. Force-push the files directly to the hidden gh-pages branch
git push -f git@github.com:ISP-SST/publications.git gh-pages

# 10. Jump back to your project root folder and delete the local deployment folder
popd > /dev/null
rm -rf out-html

# 11. Git operations moved from bib2html.pro. Don't want to do this
# when we are only experimenting and running bib2html.pro directly
# instead of from this shell script.
git commit kva60.bib svst.pdf svst.bib svst_counts.png -m "Automatic commit"
git push



echo ""
echo "Your publication database and bibitems have been pushed to GitHub Pages."
