# Only for a disposable engineering build of the pinned TB-9707F vendor image.
# Linux drivers/usb/gadget/legacy/serial.c defines these CDC ACM IDs and language.
BEGIN { g = "/config/usb_gadget/tbdiag" }
function mark(stage) {
    print "    write " g "/strings/0x409/product TB9707F-" stage
    print "    write " g "/UDC a600000.dwc3"
}
/^on init$/ {
    print
    print "    mkdir " g " 0700 root root"
    print "    write " g "/idVendor 0x0525"
    print "    write " g "/idProduct 0xa4a7"
    print "    mkdir " g "/strings/0x409"
    print "    write " g "/strings/0x409/manufacturer Linux"
    print "    mkdir " g "/functions/acm.usb0"
    print "    mkdir " g "/configs/c.1"
    print "    symlink " g "/functions/acm.usb0 " g "/configs/c.1/f1"
    mark("init")
    next
}
/^on late-fs$/ {
    print
    print "    write " g "/UDC none"
    mark("late-fs")
    next
}
{ print }
/^    mount_all .* --late$/ {
    print "    write " g "/UDC none"
    mark("data-return")
}
END {
    print "\non zygote-start"
    print "    write " g "/UDC none"
    print "    rm " g "/configs/c.1/f1"
    print "    rmdir " g "/configs/c.1"
    print "    rmdir " g "/functions/acm.usb0"
    print "    rmdir " g "/strings/0x409"
    print "    rmdir " g
}
