process POPMAP_FROM_FAM {
    tag "$meta.id"
    label 'process_single'

    conda "conda-forge::coreutils=9.1"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/ubuntu:20.04' :
        'nf-core/ubuntu:20.04' }"

    input:
    tuple val(meta), path(fam)

    output:
    tuple val(meta), path("*.popmap.tsv"), emit: popmap
    // `awk` here is mawk, which has no --version and answers it on stderr with a string that
    // contains a colon. That string reaches the collated versions YAML unquoted and makes it
    // unparseable, which stops MultiQC. -W version is understood by both mawk and gawk, and the
    // sed guard keeps the value a valid YAML scalar whatever the tool prints.
    tuple val("${task.process}"), val('awk'), eval("awk -W version 2>&1 | head -n 1 | sed 's/:/ /g'"), emit: versions_awk, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix = task.ext.prefix ?: "${meta.id}"
    // The population QC step takes a three-column popmap (FID IID POP). With no population map of
    // their own, datasets use PLINK's own convention that the FID is the population, so the third
    // column repeats the first. A header is written because the QC step reads one, and `#` lines
    // are comments to it.
    """
    set -euo pipefail

    if [ ! -s ${fam} ]; then
        echo "ERROR: ${fam} is empty, so no populations can be derived from it" >&2
        exit 1
    fi

    {
        printf '#FID\\tIID\\tPOP\\n'
        awk 'NF >= 2 { print \$1 "\\t" \$2 "\\t" \$1 }' ${fam}
    } > ${prefix}.popmap.tsv

    n_animals=\$(awk 'NF >= 2' ${fam} | wc -l)
    n_written=\$(grep -vc '^#' ${prefix}.popmap.tsv)
    if [ "\$n_animals" -ne "\$n_written" ]; then
        echo "ERROR: ${fam} has \$n_animals animals but \$n_written were written to ${prefix}.popmap.tsv" >&2
        exit 1
    fi
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    printf '#FID\\tIID\\tPOP\\n' > ${prefix}.popmap.tsv
    """
}
