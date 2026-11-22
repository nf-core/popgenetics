/*
 * F_ROH tables, length bins and plots from PLINK ROH segments.
 *
 * Detection runs in the nf-core module plink/homozyg; this module holds only the five
 * historical Python summary scripts (unchanged, staged from bin/), which were previously
 * run inside the same task as PLINK. Pipeline configuration supplies both genome
 * denominators from roh_genome_mb.
 */
process ROH_SUMMARY {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://community-cr-prod.seqera.io/docker/registry/v2/blobs/sha256/c9/c98c850acc75313b4663d9af4bd2575084215ee2c87b819ef287a41743f79146/data' :
        'community.wave.seqera.io/library/matplotlib_pandas_python_scipy_seaborn:da3aa9e50661d586' }"

    input:
    tuple val(meta), path(hom), path(fam)
    path summary_scripts

    output:
    tuple val(meta), path("F_ROH_estimates.csv")         , emit: froh_breed
    tuple val(meta), path("F_ROH_per_individual.csv")    , emit: froh_individual
    tuple val(meta), path("*_metadata.csv")              , emit: metadata
    tuple val(meta), path("ROH_bins_per_individual.csv") , emit: bins_individual
    tuple val(meta), path("ROH_bins_per_breed.csv")      , emit: bins_breed
    tuple val(meta), path("ROH_total_length_per_individual.csv"), emit: length_individual
    tuple val(meta), path("ROH_total_length_per_breed.csv"),      emit: length_breed
    tuple val(meta), path("*.png")                       , emit: plots
    tuple val("${task.process}"), val('python'), eval("python3 --version 2>&1 | sed 's/^Python //'"), emit: versions_python, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix      = task.ext.prefix ?: "${meta.id}"
    def genome_kb   = task.ext.genome_kb ?: 2500000
    def genome_mb   = task.ext.genome_mb ?: 2500
    """
    python3 ${summary_scripts}/2_calculate_froh.py  --roh ${hom} --genome_kb ${genome_kb} --out .
    python3 ${summary_scripts}/3_create_metadata.py --fam ${fam} --out . --name ${prefix}_ROH_metadata.csv
    python3 ${summary_scripts}/4_bin_roh_counts.py  --roh ${hom} --meta ${prefix}_ROH_metadata.csv --out .
    python3 ${summary_scripts}/5_bin_roh_lengths.py --roh ${hom} --meta ${prefix}_ROH_metadata.csv --out .
    python3 ${summary_scripts}/6_visualize_roh.py   --roh_counts ROH_bins_per_individual.csv --roh_lengths ROH_total_length_per_individual.csv --out . --genome_mb ${genome_mb}
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    touch F_ROH_estimates.csv F_ROH_per_individual.csv ${prefix}_ROH_metadata.csv
    touch ROH_bins_per_individual.csv ROH_bins_per_breed.csv
    touch ROH_total_length_per_individual.csv ROH_total_length_per_breed.csv
    touch plot.png
    """
}
