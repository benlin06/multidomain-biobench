# DepMap two-choice benchmark

Which of two cancer cell lines depends more on a gene (CRISPR gene effect), or is
more sensitive to a compound (PRISM Repurposing)? The model sees only the gene or
compound name and each line's name, lineage and disease. One line is drawn from the
most dependent 5%, the other from the least dependent half. Chance is 50%.

    pip install pandas
    python3 depmap/run_depmap.py build --data FOLDER_WITH_DEPMAP_FILES
    export OPENAI_API_KEY=...
    python3 depmap/run_depmap.py run --model MODEL --base-url URL

Data: Broad Institute DepMap (https://depmap.org/portal/data_page/). The files used
are listed in items.json. Raw data files are not included here.

Limits: widely separated pairs only; one run per question; DepMap is public, so
models may have seen it. AI (Claude) wrote this code.
