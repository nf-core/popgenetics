process QC_SUMMARY {
    tag "$meta.id"
    label 'process_single'

    conda "conda-forge::coreutils=9.1"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/ubuntu:20.04' :
        'nf-core/ubuntu:20.04' }"

    input:
    tuple val(meta), val(stages), path(bims), path(fams), path(prune_lists)

    output:
    tuple val(meta), path("*.qc_summary.tsv"), emit: summary
    tuple val("${task.process}"), val('coreutils'), eval("wc --version | head -n 1 | sed 's/^wc (GNU coreutils) //'"), emit: versions_coreutils, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def args   = task.ext.args ?: ''
    def prefix = task.ext.prefix ?: "${meta.id}"
    // `stages` labels the filesets in the order they were produced, and `bims` and `fams` are
    // staged in that same order, so the attrition is read off the filesets themselves rather than
    // parsed out of a PLINK log. That matters because three of the modules in this chain do not
    // declare their log as an output, so no log reaches the results directory for them
    // Counting lines is exact for PLINK filesets: one variant
    // per .bim line, one animal per .fam line.
    """
    set -euo pipefail

    STAGES=( ${stages.join(' ')} )
    BIMS=( ${bims.join(' ')} )
    FAMS=( ${fams.join(' ')} )

    if [ "\${#STAGES[@]}" -ne "\${#BIMS[@]}" ] || [ "\${#STAGES[@]}" -ne "\${#FAMS[@]}" ]; then
        echo "ERROR: \${#STAGES[@]} stage labels for \${#BIMS[@]} bim and \${#FAMS[@]} fam files" >&2
        exit 1
    fi

    {
        printf '# nf-core/popgenetics genotype QC and LD pruning summary\\n'
        printf '# dataset\\t%s\\n' '${meta.id}'
        printf '# options\\t%s\\n' '${args}'
        printf '# variants_removed and animals_removed are relative to the row above\\n'
        printf 'stage\\tfileset\\tvariants\\tanimals\\tvariants_removed\\tanimals_removed\\n'

        prev_v=''
        prev_a=''
        for i in "\${!STAGES[@]}"; do
            v=\$(wc -l < "\${BIMS[\$i]}")
            a=\$(wc -l < "\${FAMS[\$i]}")
            fileset=\$(basename "\${BIMS[\$i]}" .bim)
            if [ -z "\$prev_v" ]; then
                dv='NA'
                da='NA'
            else
                dv=\$(( prev_v - v ))
                da=\$(( prev_a - a ))
            fi
            printf '%s\\t%s\\t%s\\t%s\\t%s\\t%s\\n' "\${STAGES[\$i]}" "\$fileset" "\$v" "\$a" "\$dv" "\$da"
            prev_v=\$v
            prev_a=\$a
        done

        # With LD pruning skipped the list is empty and this becomes `for f in ; do`, which
        # bash accepts as a no-op loop even under `set -u`. It is not a missing argument.
        for f in ${prune_lists ? prune_lists.join(' ') : ''}; do
            case "\$f" in
                *.prune.in)  label='ld_prune_in'  ;;
                *.prune.out) label='ld_prune_out' ;;
                *)           label='ld_other'     ;;
            esac
            printf '%s\\t%s\\t%s\\tNA\\tNA\\tNA\\n' "\$label" "\$(basename "\$f")" "\$(wc -l < "\$f")"
        done
    } > ${prefix}.qc_summary.tsv

    n_rows=\$(grep -vc '^#' ${prefix}.qc_summary.tsv)
    if [ "\$n_rows" -lt 2 ]; then
        echo "ERROR: ${prefix}.qc_summary.tsv has no data rows" >&2
        exit 1
    fi
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    printf 'stage\\tfileset\\tvariants\\tanimals\\tvariants_removed\\tanimals_removed\\n' > ${prefix}.qc_summary.tsv
    printf 'raw\\t${prefix}\\t0\\t0\\tNA\\tNA\\n' >> ${prefix}.qc_summary.tsv
    """
}
