# Input is a typed, mapped projection of one SAS snapshot. No package installation.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 4L) stop("Usage: score_model.R spec-directory model.rds source.csv scores.csv")
spec <- args[1]
read_spec <- function(name) {
  read.csv(file.path(spec, name), colClasses = "character", check.names = FALSE,
           stringsAsFactors = FALSE, na.strings = NULL, fileEncoding = "UTF-8")
}
opts <- read_spec("options.csv")
opt <- setNames(opts$value, opts$name)
packages <- read_spec("packages.csv")
local_library <- opt[["library"]]
if (nzchar(local_library)) .libPaths(c(local_library, .libPaths()))
for (i in seq_len(nrow(packages))) {
  name <- packages$name[i]
  if (!requireNamespace(name, quietly = TRUE)) stop("Missing offline R package: ", name)
  if (nzchar(packages$version[i]) && packageVersion(name) != packages$version[i])
    stop("R package version mismatch: ", name, " requires ", packages$version[i])
}
model <- readRDS(args[2])
columns <- read_spec("columns.csv")
levels_spec <- read_spec("levels.csv")
data <- read.csv(args[3], colClasses = "character", check.names = FALSE,
                 stringsAsFactors = FALSE, na.strings = NULL, fileEncoding = "UTF-8")
for (i in seq_len(nrow(columns))) {
  nm <- columns$name[i]
  kind <- columns$type[i]
  x <- data[[nm]]
  if (is.null(x) || anyNA(x) || any(x == "")) stop("Missing or blank model input: ", nm)
  if (kind %in% c("numeric", "integer")) {
    x <- suppressWarnings(as.numeric(x))
    if (any(!is.finite(x)) || (kind == "integer" && any(x != trunc(x)))) stop("Invalid ", kind, " in ", nm)
    if (kind == "integer") x <- as.integer(x)
  } else if (kind %in% c("factor", "ordered")) {
    lev <- levels_spec$value[levels_spec$name == nm]
    fitted <- if (is.list(model)) model$xlevels[[nm]] else NULL
    if (!length(lev)) lev <- fitted
    if (!length(lev) || (!is.null(fitted) && !identical(lev, fitted))) stop("Unresolved or mismatched factor levels: ", nm)
    bad <- setdiff(unique(x), lev)
    if (length(bad)) stop("Unknown factor level in ", nm, ": ", paste(head(bad, 3), collapse = ", "))
    x <- factor(x, levels = lev, ordered = kind == "ordered")
  } else if (kind == "date") {
    x <- as.Date(x, format = "%Y-%m-%d")
    if (anyNA(x)) stop("Invalid ISO date: ", nm)
  } else if (kind != "character") stop("Unsupported type ", kind, " in ", nm)
  data[[nm]] <- x
}
if (nzchar(opt[["adapter"]])) {
  env <- new.env(parent = globalenv())
  sys.source(opt[["adapter"]], envir = env)
  result <- env$predict_model(model, data, as.list(opt))
} else {
  params <- list(object = model, newdata = data)
  if (nzchar(opt[["predictType"]])) params$type <- opt[["predictType"]]
  result <- do.call(stats::predict, params)
}
if (!is.numeric(result) || !is.null(dim(result)) || length(result) != nrow(data))
  stop("predict must return one numeric value per input row")
if (opt[["inverse"]] == "exp") result <- exp(result)
if (opt[["inverse"]] == "model_linkinv") result <- family(model)$linkinv(result)
if (any(!is.finite(result) | result < 0)) stop("Prediction contains non-finite or negative values")
writeLines(sprintf("%.17g", as.numeric(result)), args[4])
