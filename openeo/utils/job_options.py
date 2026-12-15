# as advised by the openEO team at Vito.
# these openEO `job_options` raise the executor memory cap.
# to accomodate the process `sar_backscatter`.
SAR_BACKSCATTER = {
    "executor-memory": "4G",
    "executor-memoryOverhead": "4G",
    "python-memory": "disable",
}
