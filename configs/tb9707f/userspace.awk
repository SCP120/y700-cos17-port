# TB-9707F physical density from stock wm density. The control's vendor
# properties also report 400 dpi, SM8250 hardware and first API level 30.
BEGIN { FS = "=" }
FILENAME ~ /my_product\/build.prop$/ {
    if ($1 == "ro.sf.lcd_density") { print "ro.sf.lcd_density=400"; next }
    if ($1 == "ro.product.oplus.cpuinfo") { print "ro.product.oplus.cpuinfo=SM8250"; next }
    if ($1 ~ /^ro\.(oplus\.)?lcd\.display\.screen\.underlightsensor\.region$/ ||
        $1 ~ /^ro\.display\.underscreen\.lightsensor\./ ||
        $1 ~ /^ro\.oplus\.display\.screen(hole\.positon|\.heteromorphism)$/) next
}
FILENAME ~ /my_manifest\/build.prop$/ {
    # The matching hardware images supply these values. Donor OTA lists
    # describe a different partition layout and must not be inherited.
    if ($1 ~ /^ro\.(vendor|odm|bootimage)\.build\./ ||
        $1 ~ /^ro\.product\.(vendor|bootimage|odm)\./ ||
        $1 ~ /^ro\.(product\.ab_ota_partitions|build\.oplus_ext_partitions|vendor\.oplus\.market\.name)$/) next
    if ($1 == "ro.product.first_api_level") { print $1 "=30"; next }
    if ($1 == "ro.product.manufacturer") { print $1 "=Lenovo"; next }
    if ($1 == "ro.product.model") { print $1 "=TB-9707F"; next }
    if ($1 ~ /^ro\.(product\.(device|name)|build\.product)$/) { print $1 "=tb9707f"; next }
}
{ print }
