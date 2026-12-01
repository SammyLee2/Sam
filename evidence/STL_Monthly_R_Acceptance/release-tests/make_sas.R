# Optional fixture rebuild (only this command requires haven). Run from the acceptance root.
# Text month identity and numeric missing values must survive SAS encoding.
library(haven)
read_source <- function(path) read.csv(path, colClasses=c(month="character"), na.strings="", stringsAsFactors=FALSE)
emit <- function(frame, path) {
  frame$review_start <- ifelse(frame$release == "Liability 2025", "202501", "202701")
  for (k in c("period_match", "severity_match")) frame[[k]] <- as.numeric(frame[[k]])
  for (k in c("annual_exposure","period_py","claims","units","actual_loss","score_window_py","window_fraction")) {
    if (k %in% names(frame)) frame[[k]] <- as.numeric(frame[[k]])
  }
  attr(frame$review_start, "label") <- "Effective first month of the registered rate review"
  dir.create(dirname(path), recursive=TRUE, showWarnings=FALSE)
  write_sas(frame, path)
  stopifnot(nrow(read_sas(path))==nrow(frame))
}
for (path in list.files("inputs", pattern="^[0-9]{6}\\.csv$", full.names=TRUE)) {
  emit(read_source(path), file.path("sas", sub("\\.csv$","_scoring.sas7bdat",basename(path))))
}
edges <- read_source("inputs/basis_cases.csv")
for (i in seq_len(nrow(edges))) {
  emit(edges[i,], file.path("sas","cases",paste0(edges$case_id[i],".sas7bdat")))
}
