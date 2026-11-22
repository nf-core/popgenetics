#!/usr/bin/env Rscript
# Choose the number of TreeMix migration edges (m) from a sweep of TreeMix runs with OptM.
#
# Nextflow template. Values in dollar-brace form are filled in by Nextflow before the
# script runs. The script never uses a dollar sign or a backslash itself (list items are
# read with [[ ]], tab and newline are intToUtf8(9) and intToUtf8(10)).
#
# Input: the .llik, .cov.gz and .modelcov.gz files of every sweep run, staged in sweep/.
#   The number of migration edges of each run is read from the "Exiting ln(likelihood)
#   with N migration events" line of its .llik file, so file names do not matter.
#   The files are linked into optm_input/ as treemix.<m>.<replicate>.* for OptM.
#
# method / thresh: passed to OptM::optM only when given. When empty, OptM's own
#   defaults are used (read from the function, not hard-coded here).
#
# How m is picked from the OptM result:
#   Evanno: m with the largest Deltam (rows with NA Deltam are skipped).
#   linear: the model with the lowest AIC (delta.aic = 0); m = its ChangePoints, rounded.
#   other methods: no automatic pick; the run reports this and the user sets treemix_m.
#
# The script exits 0 even when OptM fails. It always writes PREFIX.optm_status.json; it
# writes PREFIX.m_opt.txt only when an m was picked. The calling workflow stops with the
# message and guidance from the JSON when m_opt.txt is missing.

method_in <- "${method ?: ''}"
thresh_in <- "${thresh ?: ''}"
prefix    <- "${task.ext.prefix ?: meta.id}"
dataset   <- "${meta.id}"

TAB <- intToUtf8(9)

# versions.yml (template scripts cannot use eval() outputs)
writeLines(c('"${task.process}":',
    paste0("    r-base: ", as.character(getRversion())),
    paste0("    r-optm: ", as.character(packageVersion("OptM")))), "versions.yml")

suppressPackageStartupMessages(library(OptM))

json_value <- function(x) {
    if (is.null(x) || length(x) == 0) return("null")
    if (length(x) > 1) return(paste0("[", paste(vapply(x, json_value, ""), collapse = ", "), "]"))
    if (is.na(x)) return("null")
    if (is.numeric(x)) return(as.character(x))
    if (is.logical(x)) return(if (x) "true" else "false")
    paste0('"', gsub('"', "'", as.character(x)), '"')
}

write_status <- function(fields) {
    keys <- names(fields)
    body <- vapply(seq_along(fields), function(i) paste0('  "', keys[i], '": ', json_value(fields[[i]])), "")
    writeLines(c("{", paste(body, collapse = paste0(",", intToUtf8(10))), "}"), paste0(prefix, ".optm_status.json"))
}

# ------------------------------------------------------------------ link the sweep files
files <- list.files("sweep", full.names = TRUE)
lliks <- sort(files[endsWith(files, ".llik")])
if (length(lliks) == 0) stop("no .llik files were staged in sweep/")

read_m <- function(f) {
    lines <- readLines(f, warn = FALSE)
    ex <- lines[startsWith(lines, "Exiting")]
    if (length(ex) == 0) stop(paste("no 'Exiting ln(likelihood)' line in", f))
    tok <- strsplit(ex[length(ex)], " ")[[1]]
    as.integer(tok[which(tok == "with")[1] + 1])
}

stems <- substr(lliks, 1, nchar(lliks) - nchar(".llik"))
ms <- vapply(lliks, read_m, 1L)
dir.create("optm_input", showWarnings = FALSE)
replicate <- integer(length(ms))
for (m in sort(unique(ms))) {
    idx <- which(ms == m)
    replicate[idx] <- seq_along(idx)
}
for (i in seq_along(stems)) {
    for (ext in c(".llik", ".cov.gz", ".modelcov.gz")) {
        src <- paste0(stems[i], ext)
        if (!file.exists(src)) stop(paste("missing", src, "- every sweep run needs .llik, .cov.gz and .modelcov.gz"))
        dst <- file.path("optm_input", paste0("treemix.", ms[i], ".", replicate[i], ext))
        file.symlink(normalizePath(src), dst)
    }
}
runs_per_m <- as.vector(table(ms))
m_values <- sort(unique(ms))

# ------------------------------------------------------------------ run OptM
default_method <- eval(formals(optM)[["method"]])
default_thresh <- eval(formals(optM)[["thresh"]])
eff_method <- if (nzchar(method_in)) method_in else default_method
eff_thresh <- if (nzchar(thresh_in)) as.numeric(thresh_in) else default_thresh

call_args <- list(folder = "optm_input")
if (nzchar(method_in)) call_args[["method"]] <- method_in
if (nzchar(thresh_in)) call_args[["thresh"]] <- as.numeric(thresh_in)

res <- tryCatch(do.call(optM, call_args), error = function(e) e)

status <- list(
    dataset = dataset,
    status = "ok",
    method = eff_method,
    method_source = if (nzchar(method_in)) "user" else "OptM default",
    thresh = eff_thresh,
    thresh_source = if (nzchar(thresh_in)) "user" else "OptM default",
    m_values = m_values,
    runs_per_m = runs_per_m,
    m_opt = NULL,
    message = NULL,
    guidance = NULL,
    note = NULL,
    optm_version = as.character(packageVersion("OptM"))
)

if (length(unique(runs_per_m)) > 1) {
    status[["note"]] <- paste("runs per m differ:", paste(paste0("m", m_values, "=", runs_per_m), collapse = ", "))
}

table_out <- NULL
if (inherits(res, "error")) {
    msg <- conditionMessage(res)
    status[["status"]] <- "error"
    status[["message"]] <- paste("OptM failed:", msg)
    if (grepl("SD is zero", msg, fixed = TRUE)) {
        status[["guidance"]] <- paste(
            "The Evanno method needs replicate runs that differ. Here at least one m had identical likelihoods",
            "in every replicate. Set treemix_bootstrap (for example 5) so the sweep runs differ,",
            "or set optm_method: linear, or set treemix_m yourself."
        )
    } else {
        status[["guidance"]] <- "Check the sweep runs, or set treemix_m yourself."
    }
} else if (eff_method == "Evanno") {
    dm <- res[["Deltam"]]
    mm <- res[["m"]]
    if (is.null(dm) || is.null(mm)) {
        status[["status"]] <- "error"
        status[["message"]] <- paste("unexpected OptM Evanno output; columns:", paste(names(res), collapse = ", "))
        status[["guidance"]] <- "Set treemix_m yourself."
    } else {
        ok <- !is.na(dm) & is.finite(dm)
        if (!any(ok)) {
            status[["status"]] <- "error"
            status[["message"]] <- "Deltam is NA for every m (Evanno needs at least three m values and replicates)"
            status[["guidance"]] <- "Widen the sweep (treemix_m_min .. treemix_m_max), set optm_method: linear, or set treemix_m."
        } else {
            status[["m_opt"]] <- as.integer(mm[ok][which.max(dm[ok])])
        }
        table_out <- as.data.frame(res)
    }
} else if (eff_method == "linear") {
    out <- res[["out"]]
    if (is.null(out)) {
        status[["status"]] <- "error"
        status[["message"]] <- paste("unexpected OptM linear output; elements:", paste(names(res), collapse = ", "))
        status[["guidance"]] <- "Set treemix_m yourself."
    } else {
        best <- which.min(out[["delta.aic"]])
        status[["m_opt"]] <- as.integer(round(out[["ChangePoints"]][best]))
        status[["linear_model"]] <- rownames(out)[best]
        table_out <- cbind(model = rownames(out), as.data.frame(out))
    }
} else {
    status[["status"]] <- "no_pick"
    status[["message"]] <- paste("OptM ran with method", eff_method, "but this module only picks m automatically for Evanno and linear")
    status[["guidance"]] <- "Look at the OptM plot and set treemix_m yourself, or use optm_method Evanno or linear."
}

if (!is.null(status[["m_opt"]])) {
    m_opt <- status[["m_opt"]]
    if (m_opt >= max(m_values)) {
        status[["note"]] <- paste(c(status[["note"]], paste0(
            "chosen m (", m_opt, ") is the largest m in the sweep; the best m may be larger. Consider a larger treemix_m_max."
        )), collapse = " ")
    }
    writeLines(as.character(m_opt), paste0(prefix, ".m_opt.txt"))
}

if (!is.null(table_out)) {
    write.table(table_out, paste0(prefix, ".optm.tsv"), sep = TAB, quote = FALSE, row.names = FALSE)
}

if (!inherits(res, "error")) {
    plot_ok <- tryCatch({
        plot_optM(res, method = eff_method, pdf = paste0(prefix, ".optm.pdf"))
        TRUE
    }, error = function(e) {
        status[["plot_message"]] <<- paste("plot_optM failed:", conditionMessage(e))
        FALSE
    })
}

write_status(status)
writeLines(paste("OptM for", dataset, ":", status[["status"]], "- method", eff_method, "- m_opt",
    if (is.null(status[["m_opt"]])) "none" else status[["m_opt"]]))
