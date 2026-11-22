/*
 * Per-animal and per-variant missingness and allele frequencies of the input fileset, for the
 * QC section of the scientific report. One plink2 call with --missing and --freq, no filter.
 *
 * It reads the same fileset as the first QC filter (PLINK2_QC_GENO), with the same
 * --chr-set, --allow-extra-chr and --chr (chr_include) arguments, so the distributions
 * describe the variants the filters see. The filters themselves run in sequence
 * (geno, then mind, then maf); these tables describe the input before any of them.
 */
process QC_METRICS {
    tag "$meta.id"
    label 'process_low'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://community-cr-prod.seqera.io/docker/registry/v2/blobs/sha256/c7/c7dfbbefb7c4dccd8c211a1c8bf94988dcd6a58a147e5c22e2553e80af907569/data' :
        'community.wave.seqera.io/library/plink2:2.00a5.10--223badfc86e2b6e6' }"

    input:
    tuple val(meta), path(bed), path(bim), path(fam)

    output:
    tuple val(meta), path("*.smiss"), emit: smiss
    tuple val(meta), path("*.vmiss"), emit: vmiss
    tuple val(meta), path("*.afreq"), emit: afreq
    tuple val(meta), path("*.log")  , emit: log
    tuple val("${task.process}"), val('plink2'), eval("plink2 --version 2>&1 | sed 's/^PLINK v//; s/ 64.*\$//'"), topic: versions, emit: versions_plink2

    when:
    task.ext.when == null || task.ext.when

    script:
    def args   = task.ext.args ?: ''
    def prefix = task.ext.prefix ?: "${meta.id}.qc_metrics"
    """
    plink2 \\
        --bfile ${bed.baseName} \\
        ${args} \\
        --missing \\
        --freq \\
        --threads ${task.cpus} \\
        --out ${prefix}
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}.qc_metrics"
    """
    printf '#FID\\tIID\\tMISSING_CT\\tOBS_CT\\tF_MISS\\n' > ${prefix}.smiss
    printf '#CHROM\\tID\\tMISSING_CT\\tOBS_CT\\tF_MISS\\n' > ${prefix}.vmiss
    printf '#CHROM\\tID\\tREF\\tALT\\tPROVISIONAL_REF?\\tALT_FREQS\\tOBS_CT\\n' > ${prefix}.afreq
    touch ${prefix}.log
    """
}
