/*
 * Scientific report for one dataset, built only from that run's outputs.
 *
 * manifest_json (built by the workflow) says, per section, whether the analysis was enabled,
 * which parameter skipped it, and which staged file plays which role; a null file for an
 * enabled section means the expected output never arrived, and the report says so.
 * The Python package in bin/popgen_report is staged as `report_lib`; its plots/ functions
 * are pure and are meant to be reused by the publication-figure step.
 */
process POPGEN_REPORT {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://community-cr-prod.seqera.io/docker/registry/v2/blobs/sha256/c9/c98c850acc75313b4663d9af4bd2575084215ee2c87b819ef287a41743f79146/data' :
        'community.wave.seqera.io/library/matplotlib_pandas_python_scipy_seaborn:da3aa9e50661d586' }"

    input:
    tuple val(meta), val(manifest_json), path(report_inputs, stageAs: 'inputs/*')
    path report_lib, stageAs: 'report_lib'

    output:
    tuple val(meta), path("*.popgen_report.html"), emit: html
    tuple val(meta), path("*.report_data.json")  , emit: json
    tuple val(meta), path("figures/*.png")       , emit: figures, optional: true
    tuple val("${task.process}"), val('python'), eval("python3 --version 2>&1 | sed 's/^Python //'"), emit: versions_python, topic: versions
    tuple val("${task.process}"), val('matplotlib'), eval("python3 -c 'import matplotlib; print(matplotlib.__version__)'"), emit: versions_matplotlib, topic: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    mkdir -p inputs
    cat > manifest.json <<'POPGEN_MANIFEST_EOF'
    ${manifest_json}
    POPGEN_MANIFEST_EOF

    export MPLCONFIGDIR="\$PWD/.matplotlib"
    PYTHONPATH=report_lib python3 -m popgen_report \\
        --manifest manifest.json \\
        --inputs inputs \\
        --outdir . \\
        --prefix ${prefix}
    """

    stub:
    def prefix = task.ext.prefix ?: "${meta.id}"
    """
    mkdir -p figures
    echo '<!doctype html><title>${prefix}</title>' > ${prefix}.popgen_report.html
    echo '{"dataset": "${meta.id}", "sections": {}}' > ${prefix}.report_data.json
    """
}
