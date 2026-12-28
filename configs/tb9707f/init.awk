# Only used on the pinned C.09 init trees. The TB-9707F control lacks these
# donor-only executables and the two OPPO customization partitions.
BEGIN {
    split("oplus_sensor_fb qmi_master_stats_service ioscheduler_switch vnd_opex_postinstall wifidriverlog_on wifidriverlog_off wifidriverlog_always_on sensorAdspLogOn sensorSlpiLogOn ssrSlpiDump", names)
    for (i in names) unsupported[names[i]] = 1
}
$1 == "on" || $1 == "service" || $1 == "import" {
    skip = ($1 == "service" && $2 in unsupported) ||
        ($1 == "on" && $0 ~ /property:ro\.boot\.cust=(6|8)[[:space:]]*$/)
}
skip { next }
$1 == "import" && $2 ~ /^\/odm\/(init\.oplus\.(seccommon|face)\.rc|etc\/init\/(occe_create|hw\/init\.explorer|hw\/init\.oplus\.video)\.rc)$/ { next }
$1 ~ /^(start|stop|restart|exec_start)$/ && $2 in unsupported { next }
# The original Lenovo stack owns calibration. Do not expose persist through
# shared storage, relabel it or grant donor services access to its files.
$1 ~ /^(chown|chmod|symlink|mkdir)$/ && /\/mnt\/vendor\/persist([\/[:space:]]|$)/ { next }
{ print }
