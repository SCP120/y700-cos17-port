# EX01-C01 only. Use through build-export.sh with pinned inputs. Keep security and biometric imports.
BEGIN {
    split("oplus_sensor_fb qmi_master_stats_service ioscheduler_switch vnd_opex_postinstall wifidriverlog_on wifidriverlog_off wifidriverlog_always_on sensorAdspLogOn sensorSlpiLogOn ssrSlpiDump", names)
    for (i in names) unsupported[names[i]] = 1
}
# Delay action headers until a surviving command or the next section.
function flush() {
    if (header && !removed) printf "%s", header
    printf "%s", comments
    comments = header = ""
    removed = 0
}
$1 == "on" || $1 == "service" || $1 == "import" {
    flush()
    skip = ($1 == "service" && $2 in unsupported) ||
        ($1 == "on" && $0 ~ /property:ro\.boot\.cust=(6|8)[[:space:]]*$/)
}
!NF || $1 ~ /^#/ {
    if (header) comments = comments $0 ORS
    else print
    next
}
skip { next }
$1 == "on" { header = $0 ORS; next }
$1 == "import" && $2 ~ /^\/odm\/(etc\/init\/(occe_create|hw\/init\.explorer|hw\/init\.oplus\.video)\.rc)$/ { next }
$1 ~ /^(start|stop|restart|exec_start)$/ && $2 in unsupported { removed = 1; next }
# The original Lenovo stack owns calibration. Do not expose persist through
# shared storage, relabel it or grant donor services access to its files.
$1 ~ /^(chown|chmod|symlink|mkdir)$/ && /\/mnt\/vendor\/persist([\/[:space:]]|$)/ { removed = 1; next }
{ removed = 0; flush(); print }
END { flush() }
