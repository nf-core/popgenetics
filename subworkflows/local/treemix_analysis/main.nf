// Consume the population frequencies already prepared by popmap; do not repeat genotype QC.
include { CUSTOM_TREEMIXPREP } from '../../../modules/local/custom/treemixprep/main'
include { TREEMIX_MIGRATION } from '../../../modules/local/custom/treemix_migration/main'

workflow TREEMIX_ANALYSIS {
    take:
    ch_frq_strat // [ meta, frq.strat ]
    settings    // execution settings; enabled=false emits empty channels

    main:
    def ch_prep_json = channel.empty()
    def ch_treemix = channel.empty()
    def ch_validate_report = channel.empty()
    def ch_validate_json = channel.empty()
    def ch_m = channel.empty()
    def ch_sweep_llik = channel.empty()
    def ch_optm_status = channel.empty()
    def ch_optm_tsv = channel.empty()
    def ch_optm_pdf = channel.empty()
    def ch_final_llik = channel.empty()
    def ch_likelihoods = channel.empty()
    def ch_selection = channel.empty()
    def ch_newick = channel.empty()
    def ch_migration_edges = channel.empty()
    def ch_best = channel.empty()
    def ch_tree_pdf = channel.empty()
    def ch_tree_png = channel.empty()
    def ch_residuals_pdf = channel.empty()
    def ch_residuals_png = channel.empty()
    def ch_f = channel.empty()

    if (settings.enabled) {
        CUSTOM_TREEMIXPREP(ch_frq_strat)
        TREEMIX_MIGRATION(
            CUSTOM_TREEMIXPREP.out.treemix,
            settings.m,
            settings.m_min,
            settings.m_max,
            settings.reps,
            settings.bootstrap,
            settings.seed,
            settings.root,
            settings.block_size,
            settings.optm_method,
            settings.optm_thresh,
            settings.plotting_funcs,
            settings.drop_positive_llik
        )
        ch_prep_json = CUSTOM_TREEMIXPREP.out.json
        ch_treemix = TREEMIX_MIGRATION.out.treemix
        ch_validate_report = TREEMIX_MIGRATION.out.validate_report
        ch_validate_json = TREEMIX_MIGRATION.out.validate_json
        ch_m = TREEMIX_MIGRATION.out.m
        ch_sweep_llik = TREEMIX_MIGRATION.out.sweep_llik
        ch_optm_status = TREEMIX_MIGRATION.out.optm_status
        ch_optm_tsv = TREEMIX_MIGRATION.out.optm_tsv
        ch_optm_pdf = TREEMIX_MIGRATION.out.optm_pdf
        ch_final_llik = TREEMIX_MIGRATION.out.final_llik
        ch_likelihoods = TREEMIX_MIGRATION.out.likelihoods
        ch_selection = TREEMIX_MIGRATION.out.selection
        ch_newick = TREEMIX_MIGRATION.out.newick
        ch_migration_edges = TREEMIX_MIGRATION.out.migration_edges
        ch_best = TREEMIX_MIGRATION.out.best
        ch_tree_pdf = TREEMIX_MIGRATION.out.tree_pdf
        ch_tree_png = TREEMIX_MIGRATION.out.tree_png
        ch_residuals_pdf = TREEMIX_MIGRATION.out.residuals_pdf
        ch_residuals_png = TREEMIX_MIGRATION.out.residuals_png
        ch_f = TREEMIX_MIGRATION.out.f
    }

    emit:
    prep_json = ch_prep_json
    treemix = ch_treemix
    validate_report = ch_validate_report
    validate_json = ch_validate_json
    m = ch_m
    sweep_llik = ch_sweep_llik
    optm_status = ch_optm_status
    optm_tsv = ch_optm_tsv
    optm_pdf = ch_optm_pdf
    final_llik = ch_final_llik
    likelihoods = ch_likelihoods
    selection = ch_selection
    newick = ch_newick
    migration_edges = ch_migration_edges
    best = ch_best
    tree_pdf = ch_tree_pdf
    tree_png = ch_tree_png
    residuals_pdf = ch_residuals_pdf
    residuals_png = ch_residuals_png
    f = ch_f
}
