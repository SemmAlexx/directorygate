"""Download verified upstream tools into this repository's ignored directory."""

import hashlib
import os
import platform
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / ".artifacts"


def download(url, sha, target):
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == sha:
        return
    temporary = target.with_suffix(".download")
    urllib.request.urlretrieve(url, temporary)
    if hashlib.sha256(temporary.read_bytes()).hexdigest() != sha:
        temporary.unlink()
        raise RuntimeError("Upstream archive checksum mismatch.")
    temporary.replace(target)


def main():
    ARTIFACTS.mkdir(mode=0o700, exist_ok=True)
    ARTIFACTS.chmod(0o700)
    archive = ARTIFACTS / "keycloak.tar.gz"
    download(
        "https://github.com/keycloak/keycloak/releases/download/26.8.2/keycloak-26.8.2.tar.gz",
        "dd124787283918bc597628887168333465ee2a811a389e0003569e52be7e487f",
        archive,
    )
    if not (ARTIFACTS / "keycloak/keycloak-26.8.2/bin/kc.sh").exists():
        with tarfile.open(archive) as tar:
            tar.extractall(ARTIFACTS / "keycloak", filter="data")
    if (
        platform.system() == "Darwin"
        and platform.machine() == "arm64"
        and not os.environ.get("JAVA_HOME")
    ):
        jre = ARTIFACTS / "java.tar.gz"
        download(
            "https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jre_aarch64_mac_hotspot_25.0.5.1_2.tar.gz",
            "70adbb3ce5cf924c8b60dd84272fdd5fba6d021014aa0c1f5cf66a198bd270c5",
            jre,
        )
        if not (ARTIFACTS / "java/jdk-25.0.5.1+2-jre/Contents/Home/bin/java").exists():
            with tarfile.open(jre) as tar:
                tar.extractall(ARTIFACTS / "java", filter="data")
    elif not os.environ.get("JAVA_HOME"):
        raise SystemExit(
            "Set JAVA_HOME to an existing OpenJDK 25 installation; Keycloak is already downloaded."
        )
    print(
        "Keycloak archive verified. Tooling remains under .artifacts; no system installation changed."
    )


if __name__ == "__main__":
    main()
