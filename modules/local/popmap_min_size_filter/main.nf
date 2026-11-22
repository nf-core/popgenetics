process POPMAP_MIN_SIZE_FILTER {
    tag "$meta.id"
    label 'process_single'

    conda "conda-forge::coreutils=9.1"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/ubuntu:20.04' :
        'nf-core/ubuntu:20.04' }"

    input:
    tuple val(meta), path(within), path(keep)
    val min_pop_size

    output:
    tuple val(meta), path("*.within.txt")                 , emit: within
    tuple val(meta), path("*.keep.txt")                   , emit: keep
    tuple val(meta), path("*.min_pop_size_report.tsv")    , emit: report
    // `awk` here is mawk, which has no --version and answers it on stderr with a string that
    // contains a colon. That string reaches the collated versions YAML unquoted and makes it
    // unparseable, which stops MultiQC. -W version is understood by both mawk and gawk, and the
    // sed guard keeps the value a valid YAML scalar whatever the tool prints.
    tuple val("${task.process}"), val('awk'), eval("awk -W version 2>&1 | head -n 1 | sed 's/:/ /g'"), emit: versions_awk, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix = task.ext.prefix ?: "${meta.id}"
    // The population QC step always includes every population with two or more animals. When the
    // pipeline asks for a higher floor, the smaller populations are dropped here instead. Both
    // files are rewritten from the same retained set of animals, so they cannot disagree.
    """
    set -euo pipefail

    if [ "${min_pop_size}" -lt 2 ]; then
        echo "ERROR: min_pop_size is ${min_pop_size}; it must be 2 or more" >&2
        exit 1
    fi

    # The two inputs must describe the same animals, otherwise the filter would silently resolve a
    # disagreement it cannot see the cause of.
    awk '{ print \$1, \$2 }' ${within} | sort > within_animals.txt
    awk '{ print \$1, \$2 }' ${keep}   | sort > keep_animals.txt
    if ! cmp -s within_animals.txt keep_animals.txt; then
        echo "ERROR: ${within} and ${keep} do not list the same animals" >&2
        exit 1
    fi

    # populations that reach the threshold
    awk '{ n[\$3]++ } END { for (p in n) if (n[p] >= ${min_pop_size}) print p }' ${within} | sort > retained_pops.txt

    awk 'NR == FNR { keep_pop[\$1] = 1; next } \$3 in keep_pop { print \$1, \$2, \$3 }' \\
        retained_pops.txt ${within} > ${prefix}.within.txt
    awk '{ print \$1, \$2 }' ${prefix}.within.txt > ${prefix}.keep.txt

    {
        printf 'POP\\tn_animals\\tstatus\\n'
        awk -v floor=${min_pop_size} '{ n[\$3]++ } END {
            for (p in n) printf "%s\\t%d\\t%s\\n", p, n[p], (n[p] >= floor ? "retained" : "dropped")
        }' ${within} | sort
    } > ${prefix}.min_pop_size_report.tsv

    n_dropped=\$(awk 'NR > 1 && \$3 == "dropped"' ${prefix}.min_pop_size_report.tsv | wc -l)
    echo "min_pop_size ${min_pop_size}: \$(wc -l < retained_pops.txt) population(s) retained, \$n_dropped dropped"

    if [ ! -s ${prefix}.within.txt ]; then
        echo "ERROR: no population has at least ${min_pop_size} animals, so nothing is left for population-level analyses" >&2
        exit 1
    fi
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    touch ${prefix}.within.txt
    touch ${prefix}.keep.txt
    printf 'POP\\tn_animals\\tstatus\\n' > ${prefix}.min_pop_size_report.tsv
    """
}
