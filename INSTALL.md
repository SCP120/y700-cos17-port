# Verify the private archive

**Stop before flashing.** This ZIP contains ten engineering images. Recovery, local update and fastboot update cannot install it as a ROM package.

Use Python 3.11 or newer from the source directory. Keep the trusted source copy and checksum separate from the archive. Check the outer digest against the maintainer record, then verify the member list, embedded manifest and every image without extraction.

### macOS or Linux

```sh
python3 installer/beta.py /path/to/archive.zip
```

### Windows PowerShell

```powershell
py -3 installer/beta.py C:\ROM\archive.zip
```

Expect ten OK lines and exit code zero. Stop on any failure. Do not edit the manifest to make an image pass.

### Optional stock property check

Only after owner clearance for USB, install Android platform-tools and append `--preflight` to the verification command. This reads one authorized ADB device. It checks the model, slot A, unlocked state and recorded 15.0.418 build string. Missing or unexpected properties stop the check. A match does not establish recovery readiness or authorize an installation.

No partition writes, reboots, unlocking or erases are implemented. See [recovery status](RECOVERY.md).
