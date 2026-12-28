"""Add TB-9707F API 30 scheduler groups to the reviewed ColorOS system."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path


def checked(data: bytes, digest: str) -> str:
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected scheduler input")
    return data.decode()


def stage(etc: Path, control: Path, donor: str = "C09") -> None:
    """Keep donor CPU assignments and add the corresponding control memberships."""

    def reference(name: str, digest: str) -> str:
        result = subprocess.run(
            ["debugfs", "-R", f"cat /system/etc/{name}", str(control)],
            capture_output=True,
            check=True,
        )
        return checked(result.stdout, digest)

    groups = etc / "cgroups.json"
    tasks = etc / "task_profiles.json"
    init = etc / "init/hw/init.rc"
    for file in (groups, tasks, init):
        if file.is_symlink() or not file.is_file():
            raise ValueError(f"Expected regular file: {file}")
    config = json.loads(
        checked(
            groups.read_bytes(),
            "a6903cbef1321281c74fe007b29161aad136837908b222c424f141d86d4d67bd",
        )
    )
    profiles = json.loads(
        checked(
            tasks.read_bytes(),
            "a928742b8697cd78dece935dfc07238c5bbddde58764210e633c8332b95d5c1c",
        )
    )
    # C.01 uses the filtered init.rc, after removal of donor-only services.
    if donor == "EX01-C01":
        digest = "391d48467f97cbe1e86ecaf88c38f28bcbafcba280e5a9c482dbc72191ade294"
    elif donor == "C09":
        digest = "2c0cd7697334ce8bcbab02b113f50698baf49b61d0f748908c2548dcd6ff0b16"
    else:
        raise ValueError("Unsupported scheduler donor")
    rc = checked(init.read_bytes(), digest)
    # ro.vendor.api_level is 30 on the tablet. Only import this hardware profile.
    legacy = json.loads(
        reference(
            "task_profiles/cgroups_30.json",
            "161b4354ba862af4f24808d5ced6716bd20ee7af5ef76efe9efafc92879fce65",
        )
    )
    actions = json.loads(
        reference(
            "task_profiles/task_profiles_30.json",
            "5e601087c56c10205a8be25352e717325af72db4f442d290ca63fdd155d48299",
        )
    )
    source = reference(
        "init/hw/init.rc",
        "fbb9c80c87f31fd728c0657f30b38c68a5c02d5e066d2003dc7a1eaecfe49b3d",
    )
    config["Cgroups"].extend(legacy["Cgroups"])
    by_name = {profile["Name"]: profile for profile in profiles["Profiles"]}
    for profile in actions["Profiles"]:
        for action in profile["Actions"]:
            if action["Name"] == "JoinCgroup":
                by_name[profile["Name"]]["Actions"].append(action)
    commands = [
        line
        for line in source.splitlines()
        if "/dev/stune/" in line or line.endswith(" /dev/stune")
    ]
    marker = "    mkdir /dev/stune/audio-app"
    if rc.count(marker) != 1 or not commands:
        raise ValueError("Missing or ambiguous stune setup")
    rc = rc.replace(marker, "\n".join([*commands, marker]))
    # Write through existing inodes so the original SELinux labels survive.
    groups.write_text(json.dumps(config, indent=2) + "\n")
    tasks.write_text(json.dumps(profiles, indent=2) + "\n")
    init.write_text(rc)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
