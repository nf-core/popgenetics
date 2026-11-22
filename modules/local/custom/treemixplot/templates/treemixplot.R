#!/usr/bin/env Rscript
# Plot one TreeMix run (tree with migration edges, residuals) and report f, using the
# plotting functions that come with TreeMix (src/plotting_funcs.R in the TreeMix source).
#
# Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
# script runs. The script never uses a dollar sign or a backslash itself.
#
# plotting_funcs.R: when the plotting_funcs input is empty ([]), the copy that the Bioconda TreeMix
#   package installs on the PATH is used. A file can be passed to use another version.
# The population order for the residual plot is the header of the run's .cov.gz.
#
# Outputs (PREFIX = task.ext.prefix, default meta.id):
#   PREFIX.tree.pdf / PREFIX.tree.png            plot_tree()
#   PREFIX.residuals.pdf / PREFIX.residuals.png  plot_resid()   (optional output)
#   PREFIX.f.tsv                                 get_f(): fraction of variance explained (optional)
#   PREFIX.poporder.txt                          population order used for the residuals

plotting_funcs <- "${plotting_funcs ?: ''}"
prefix         <- "${task.ext.prefix ?: meta.id}"
dataset        <- "${meta.id}"

TAB <- intToUtf8(9)

# versions.yml (template scripts cannot use eval() outputs)
writeLines(c('"${task.process}":',
    paste0("    r-base: ", as.character(getRversion())),
    paste0("    r-rcolorbrewer: ", as.character(packageVersion("RColorBrewer")))), "versions.yml")

suppressPackageStartupMessages(library(RColorBrewer))
if (!nzchar(plotting_funcs)) plotting_funcs <- unname(Sys.which("plotting_funcs.R"))
if (!nzchar(plotting_funcs)) stop("plotting_funcs.R is not on the PATH (it comes with the Bioconda TreeMix package); pass it as the plotting_funcs input")
writeLines(paste("Using plotting functions from", plotting_funcs))
source(plotting_funcs)
for (fn in c("plot_tree", "plot_resid", "get_f")) {
    if (!exists(fn)) stop(paste(plotting_funcs, "does not define", fn, "- pass TreeMix's src/plotting_funcs.R"))
}

files <- list.files("best", full.names = TRUE)
lliks <- files[endsWith(files, ".llik")]
if (length(lliks) != 1) stop(paste("expected one .llik file in best/, found", length(lliks)))
stem <- substr(lliks, 1, nchar(lliks) - nchar(".llik"))

con <- gzfile(paste0(stem, ".cov.gz"))
header <- readLines(con, n = 1)
close(con)
pops <- strsplit(header, " ")[[1]]
pops <- pops[nzchar(pops)]
writeLines(pops, paste0(prefix, ".poporder.txt"))

draw <- function(fun) {
    pdf(paste0(prefix, ".", fun, ".pdf"), width = 16, height = 14)
    if (fun == "tree") plot_tree(stem) else { op <- par(mar = c(18, 18, 4, 4)); plot_resid(stem, paste0(prefix, ".poporder.txt")); par(op) }
    dev.off()
    png(paste0(prefix, ".", fun, ".png"), width = 4800, height = 4200, res = 300)
    if (fun == "tree") plot_tree(stem) else { op <- par(mar = c(18, 18, 4, 4)); plot_resid(stem, paste0(prefix, ".poporder.txt")); par(op) }
    dev.off()
}

# The tree plot is required: an error here stops the task.
draw("tree")

# Residuals and f are reported when they work; a failure is printed but does not stop the run.
res_ok <- tryCatch({ draw("residuals"); TRUE }, error = function(e) {
    while (dev.cur() > 1) dev.off()
    unlink(paste0(prefix, ".residuals.", c("pdf", "png")))  # do not publish a half-drawn plot
    writeLines(paste("WARNING: plot_resid failed:", conditionMessage(e)))
    FALSE
})
f_value <- tryCatch(get_f(stem), error = function(e) {
    writeLines(paste("WARNING: get_f failed:", conditionMessage(e)))
    NA
})
if (!is.na(f_value[1])) {
    writeLines(c(paste("dataset", "f", sep = TAB), paste(dataset, f_value[1], sep = TAB)), paste0(prefix, ".f.tsv"))
}
writeLines(paste("TreeMix plots for", dataset, "- residuals:", res_ok, "- f:", f_value[1]))
