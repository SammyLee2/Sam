# Direct predictions from two versioned R model files. Never reads the answer key.
args <- commandArgs(trailingOnly=TRUE)
if (length(args)!=2L) stop("Use Rscript score.R input.csv scores.csv")
x <- read.csv(args[1], na.strings=c("","NA"), stringsAsFactors=FALSE, colClasses=c(month="character"))
if (length(unique(x$release)) != 1L || length(unique(x$month))!=1L ||
    nrow(x)==0 || anyDuplicated(x[c("policy_id","term_id")])) stop("Invalid snapshot grain")
manifest <- read.csv("model_registry.csv", stringsAsFactors=FALSE)
meta <- subset(manifest, release==x$release[1])
if (nrow(meta)!=1L || x$month[1]<meta$first_month || x$month[1]>meta$last_month) stop("Unknown release or wrong evaluation month")
if (!"frequency_kind" %in% names(x)) x$frequency_kind <- "annual_rate"
if (!"score_window_py" %in% names(x)) x$score_window_py <- 1
if (!"period_match" %in% names(x)) x$period_match <- FALSE
if (!"severity_match" %in% names(x)) x$severity_match <- FALSE
if (!"window_fraction" %in% names(x)) x$window_fraction <- NA_real_
if (anyNA(x$score_window_py) || any(x$score_window_py<=0)) stop("Model requires a known scoring window in this fixture")
f <- readRDS(meta$frequency_rds)
s <- readRDS(meta$severity_rds)
x$raw_frequency <- as.numeric(predict(f, newdata=x,type="response"))
x$raw_severity <- as.numeric(predict(s, newdata=x,type="response"))
x$frequency_model <- meta$frequency_rds
x$severity_model <- meta$severity_rds
options(digits=16)
write.csv(x,args[2],row.names=FALSE,na="")
