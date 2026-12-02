# Replacement for test.R — provenance-preserving AURN / Heathrow download.
# Run from the air_quality_resubmission project directory:
#   Rscript test.R
# On reruns, the downloaded source tables are reused from data/raw/*.csv.

options(repos = c(CRAN = "https://cloud.r-project.org"))
required <- c("openair", "worldmet", "dplyr", "readr")
missing_packages <- setdiff(required, rownames(installed.packages()))
if (length(missing_packages)) install.packages(missing_packages)
suppressPackageStartupMessages({
  library(openair)
  library(worldmet)
  library(dplyr)
  library(readr)
})

dir.create("data/raw", recursive = TRUE, showWarnings = FALSE)
aurn_cache <- "data/raw/aurn_source_original.csv"
heathrow_cache <- "data/raw/heathrow_source_original.csv"

# Cache the original downloaded data. This avoids a network download on each
# diagnostic run and preserves the input observations for reproducibility.
if (file.exists(aurn_cache) && file.exists(heathrow_cache)) {
  message("Loading previously downloaded source data from data/raw/ ...")
  aq <- read_csv(aurn_cache, show_col_types = FALSE)
  met <- read_csv(heathrow_cache, show_col_types = FALSE)
} else {
  message("Downloading AURN Marylebone Road and Heathrow ISD 2021-2024 ...")
  aq <- openair::importAURN(site = "my1", year = 2021:2024)
  met <- worldmet::import_isd_hourly(
    code = "037720-99999", year = 2021:2024, source = "fwf"
  )
  if (is.null(aq) || is.null(met)) {
    stop("A data source returned NULL. No joined dataset was written.")
  }
  write_csv(aq, aurn_cache, na = "")
  write_csv(met, heathrow_cache, na = "")
}

message("AURN columns: ", paste(names(aq), collapse = ", "))
message("ISD columns: ", paste(names(met), collapse = ", "))
needed_aq <- c("date", "pm2.5", "pm10", "o3", "no2")
needed_met <- c("date", "air_temp", "ws", "wd", "RH", "atmos_pres")
if (!all(needed_aq %in% names(aq))) {
  stop("Missing AURN columns: ", paste(setdiff(needed_aq, names(aq)), collapse = ", "))
}
if (!all(needed_met %in% names(met))) {
  stop("Missing ISD columns: ", paste(setdiff(needed_met, names(met)), collapse = ", "))
}

aq <- aq %>% select(date, pm25 = `pm2.5`, pm10, o3, no2)
met <- met %>% select(date,
  temperature = air_temp, wind_speed = ws, wind_direction = wd,
  humidity = RH, pressure = atmos_pres
)

# UTC is the research time convention. POSIXct source instants retain their
# absolute time when converted; do not interpret London local clock times as UTC.
aq$date <- as.POSIXct(aq$date, tz = "UTC")
met$date <- as.POSIXct(met$date, tz = "UTC")

# Only consolidate records that are genuinely compatible. At a repeated
# timestamp, a variable can be copied from its one unique non-missing value;
# conflicting values require human review and stop the script.
resolve_compatible_duplicates <- function(df, label) {
  if (anyNA(df$date)) stop(label, ": some source timestamps are missing")
  if (!all(vapply(df[setdiff(names(df), "date")], is.numeric, logical(1)))) {
    stop(label, ": expected numeric measurement columns; inspect source types")
  }

  dup <- duplicated(df$date) | duplicated(df$date, fromLast = TRUE)
  repeated_rows <- df[dup, , drop = FALSE]
  write_csv(repeated_rows,
    file.path("data/raw", paste0(label, "_duplicate_rows.csv")), na = "")
  message(label, ": ", nrow(df), " input rows, ",
    length(unique(df$date)), " distinct timestamps, ",
    sum(duplicated(df$date)), " extra timestamp rows (",
    sum(duplicated(df)), " exact duplicate rows).")

  if (!any(dup)) return(df)

  pieces <- split(repeated_rows, repeated_rows$date, drop = TRUE)
  measures <- setdiff(names(df), "date")
  summary_rows <- lapply(pieces, function(x) {
    counts <- vapply(x[measures], function(v) {
      length(unique(v[!is.na(v)]))
    }, integer(1))
    conflicts <- names(counts)[counts > 1L]
    data.frame(
      date = x$date[1],
      records = nrow(x),
      conflicting_columns = if (length(conflicts)) paste(conflicts, collapse = "; ") else "",
      stringsAsFactors = FALSE
    )
  })
  summary_df <- do.call(rbind, summary_rows)
  summary_path <- file.path("data/raw", paste0(label, "_duplicate_summary.csv"))
  write_csv(summary_df, summary_path, na = "")

  conflicts <- summary_df[summary_df$conflicting_columns != "", , drop = FALSE]
  if (nrow(conflicts)) {
    conflict_path <- file.path("data/raw", paste0(label, "_conflicts.csv"))
    write_csv(conflicts, conflict_path, na = "")
    print(utils::head(conflicts, 12))
    stop(label, ": found ", nrow(conflicts),
      " timestamps with disagreeing non-missing values. Review ",
      conflict_path, " and ", label, "_duplicate_rows.csv before selecting a policy.")
  }

  collapsed <- df %>%
    group_by(date) %>%
    summarise(across(all_of(measures), function(v) {
      observed <- unique(v[!is.na(v)])
      if (length(observed) == 0L) NA_real_ else observed[[1]]
    }), .groups = "drop")
  if (anyDuplicated(collapsed$date)) stop(label, ": deduplication failed")
  message(label, ": safely consolidated ", sum(duplicated(df$date)),
    " non-conflicting repeated records. Details saved in ", summary_path)
  collapsed
}

aq <- resolve_compatible_duplicates(aq, "aurn")
met <- resolve_compatible_duplicates(met, "heathrow")

# Full join keeps observations from either source. The Python loader then
# builds a continuous hourly UTC grid, preserving missing hours.
all_data <- full_join(aq, met, by = "date") %>%
  arrange(date) %>% rename(timestamp = date)
if (anyDuplicated(all_data$timestamp)) {
  stop("Duplicate timestamps remain after joining")
}
write_csv(all_data, "data/raw/london_heathrow_data.csv", na = "")
write_csv(data.frame(
  source = c("AURN Marylebone Road my1", "ISD Heathrow 037720-99999 (fwf)"),
  years = c("2021-2024", "2021-2024"),
  retrieved_at_utc = rep(format(Sys.time(), tz = "UTC", usetz = TRUE), 2)
), "data/raw/source_manifest.csv")
message("SUCCESS: wrote ", nrow(all_data),
  " unique timestamp rows to data/raw/london_heathrow_data.csv")
message("Next: python -m pytest -q; python -m src.audit; python -m src.run --stage qc")
