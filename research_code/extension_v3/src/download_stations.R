# Run from the ORIGINAL air_quality_resubmission project root:
# Rscript extension_v3/src/download_stations.R
# Downloads only 2021-2024 AURN monitoring data. No models are fitted.

required <- c('openair', 'readr')
not_installed <- required[!vapply(required, requireNamespace, logical(1), quietly = TRUE)]
if (length(not_installed)) {
  stop('Install missing R packages first: ', paste(not_installed, collapse = ', '))
}

sites <- c(CLL2 = 'London Bloomsbury',
           KC1 = 'London N. Kensington',
           CA1 = 'Camden Kerbside')
output_dir <- file.path('extension_v3', 'data', 'monitoring_raw')
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

for (code in names(sites)) {
  path <- file.path(output_dir, paste0('aurn_', tolower(code), '_2021_2024.csv'))
  if (file.exists(path)) stop('Refusing to overwrite existing file: ', path)
}

message('Importing independent AURN sites, 2021–2024; METEO=FALSE to avoid mixing weather sources.')
for (code in names(sites)) {
  message('Downloading ', code, ' (', sites[[code]], ')...')
  # Preserve raw observations and QC information. Do not apply filtering or interpolation here.
  dat <- tryCatch(
    openair::importAURN(site = tolower(code), year = 2021:2024,
                        data_type = 'hourly', pollutant = 'all',
                        meteo = FALSE, ratified = TRUE,
                        verbose = TRUE, progress = TRUE),
    error = function(e) stop('Import failed for ', code, ': ', conditionMessage(e))
  )
  if (is.null(dat) || nrow(dat) == 0L || !('date' %in% names(dat))) {
    stop('Site ', code, ' yielded no timestamped observations. Stop and inspect downloader output.')
  }
  if (!inherits(dat$date, 'POSIXt')) {
    stop('Site ', code, ' date is not POSIXt. Inspect before joining or guessing the time zone.')
  }
  # POSIXt stores instants; format to unambiguous UTC before CSV export.
  dat$timestamp_utc <- format(dat$date, '%Y-%m-%dT%H:%M:%SZ', tz = 'UTC')
  dat$site_requested <- code
  dat$site_description_requested <- sites[[code]]
  # Raw import columns (including *_qc) are retained, even if some are entirely NA.
  target <- file.path(output_dir, paste0('aurn_', tolower(code), '_2021_2024.csv'))
  readr::write_csv(dat, target, na = '')
  message('Saved ', nrow(dat), ' rows to ', target)
  message('Columns: ', paste(names(dat), collapse = ', '))
  message('Duplicates not resolved here: the Python audit reports and resolves only non-conflicting duplicates.')
}
message('Download stage complete; now run: python extension_v3/src/audit_station_coverage.py')
