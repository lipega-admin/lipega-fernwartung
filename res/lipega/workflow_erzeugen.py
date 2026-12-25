#!/usr/bin/env python3
"""Erzeugt .github/workflows/lipega-build.yml aus dem Upstream-Workflow flutter-build.yml.

Nur Windows x64 (portable EXE) und macOS (nur Apple-Chip), unsigniert, Ergebnisse als Artefakte.
Nach jedem Upstream-Merge neu ausführen:  python3 res/lipega/workflow_erzeugen.py
"""
import re
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
QUELLE = WURZEL / ".github/workflows/flutter-build.yml"
ZIEL = WURZEL / ".github/workflows/lipega-build.yml"

JOBS = ["generate-bridge", "build-RustDeskTempTopMostWindow", "build-for-windows-flutter", "build-for-macOS"]

# Schritte, die signieren, MSI bauen, Update-Metadaten oder Releases veröffentlichen
SCHRITTE_WEG = {
    "Upload unsigned", "Sign rustdesk files", "Verify Windows Flutter version",
    "Verify template payload signatures", "Build template packer", "Upload unsigned template packer",
    "Add MSBuild to PATH", "Build MSI custom actions", "Sign MSI custom actions", "Build msi",
    "Build pre-built MSI template", "Verify embedded MSI custom action signatures",
    "Upload unsigned msi template", "Sign rustdesk self-extracted file",
    "Upload signed Windows Flutter EXE", "Upload signed Windows Flutter MSI", "Publish Release",
    "Import the codesign cert", "Check sign and import sign key", "Import notarize key",
    "Install rcodesign tool", "Codesign app and create signed dmg", "Rename rustdesk",
    "Test verified updates", "Upload signed macOS DMG", "Publish DMG package",
}

WINDOWS_HOCHLADEN = """      - name: LIPEGA - Windows-EXE hochladen
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1
        with:
          name: LIPEGA-Fernwartung-windows-x64
          path: ./SignOutput/LIPEGA-Fernwartung.exe
          if-no-files-found: error

"""


def bloecke(zeilen, praefix):
    """Teilt Zeilen in Blöcke, die jeweils mit einer Zeile beginnen, die auf `praefix` passt."""
    teile, aktuell = [], []
    for z in zeilen:
        if re.match(praefix, z) and aktuell:
            teile.append(aktuell)
            aktuell = []
        aktuell.append(z)
    if aktuell:
        teile.append(aktuell)
    return teile


def main():
    text = QUELLE.read_text()
    kopf, rumpf = text.split("\njobs:\n", 1)

    kopf = re.sub(r"^on:\n(?:  .*\n|\n)*?(?=\S)", "on:\n  workflow_dispatch:\n\n", kopf + "\n", flags=re.M)
    kopf = kopf.replace("name: Build the flutter version of the RustDesk", "name: LIPEGA Fernwartung bauen")
    kopf = re.sub(r'SIGN_BASE_URL: ".*"', 'SIGN_BASE_URL: "-2"', kopf)

    jobs = {}
    for b in bloecke(rumpf.splitlines(keepends=True), r"^  [A-Za-z0-9_-]+:\s*$"):
        name = b[0].strip().rstrip(":")
        jobs[name] = b

    aus = []
    for name in JOBS:
        if name not in jobs:
            sys.exit(f"Job fehlt im Upstream-Workflow: {name}")
        job = "".join(jobs[name])
        job = job.replace("needs: [validate-update-metadata-keys]\n    ", "")
        # nur x64 unter Windows
        job = re.sub(r"\n          - \{\n              target: windows-11-arm,.*?\}\n", "\n", job, flags=re.S)
        job = re.sub(r"\n          - \{\n              target: aarch64-pc-windows-msvc,.*?\}\n", "\n", job, flags=re.S)
        # Schritte filtern
        kopf_job, *schritte = bloecke(job.splitlines(keepends=True), r"^      - name: ")
        behalten = []
        for s in schritte:
            titel = s[0].split("- name:", 1)[1].strip()
            if titel in SCHRITTE_WEG:
                continue
            behalten.append("".join(s))
            if titel == "Build self-extracted executable":
                behalten.append(WINDOWS_HOCHLADEN)
        aus.append("".join(kopf_job) + "".join(behalten))

    neu = kopf.rstrip() + "\n\njobs:\n" + "".join(aus)
    neu = neu.replace("${{ inputs.upload-artifact }}", "true")
    neu = neu.replace("!inputs.upload-artifact", "false")
    neu = neu.replace("inputs.upload-artifact", "true")
    neu = neu.replace("${{ inputs.publish-update-metadata }}", "false")
    neu = neu.replace("${{ inputs.upload-tag }}", "lipega")
    neu = neu.replace("env.MACOS_P12_BASE64 != null", "env.MACOS_P12_BASE64 != ''")
    # macOS: DMG und App umbenennen
    neu = neu.replace('create-dmg --icon "RustDesk.app" 200 190 --hide-extension "RustDesk.app"',
                      'mv "./flutter/build/macos/Build/Products/Release/RustDesk.app" "./flutter/build/macos/Build/Products/Release/LIPEGA Fernwartung.app"\n'
                      '          create-dmg --volname "LIPEGA Fernwartung" --icon "LIPEGA Fernwartung.app" 200 190 --hide-extension "LIPEGA Fernwartung.app"')
    neu = neu.replace("./flutter/build/macos/Build/Products/Release/RustDesk.app\n",
                      '"./flutter/build/macos/Build/Products/Release/LIPEGA Fernwartung.app"\n')
    neu = neu.replace("name: rustdesk-unsigned-macos-${{ matrix.job.arch }}", "name: LIPEGA-Fernwartung-macos-${{ matrix.job.arch }}")
    # Kein Intel-Mac: Runner macos-26-intel oft nicht verfügbar, GitHub stellt ihn 2027 ein
    intel = re.compile(r"\n          - \{\n              target: x86_64-apple-darwin,.*?\n            \}", re.S)
    assert len(intel.findall(neu)) == 1, "Intel-Mac-Eintrag nicht eindeutig"
    neu = intel.sub("", neu)
    # Apple-Chip: eigener Runner auf dem Mac des Admins. Gehostete arm64-Runner (macos-26, macos-15)
    # bekamen im Dez. 2026 wiederholt keine Maschine, macos-14 ist abgeschaltet.
    # Eigener Runner: kein sudo, kein wget → NASM nach $RUNNER_TEMP/bin statt /usr/local/bin
    # Dateinamen wie im HelpDesk-Dienst (clients/): LIPEGA-Fernwartung.exe, LIPEGA-Fernwartung-macos-<arch>.dmg
    neu = neu.replace("./SignOutput/rustdesk-${{ env.VERSION }}-${{ matrix.job.arch }}.exe", "./SignOutput/LIPEGA-Fernwartung.exe")
    neu = neu.replace("rustdesk-${{ env.VERSION }}-${{ matrix.job.arch }}.dmg", "LIPEGA-Fernwartung-macos-${{ matrix.job.arch }}.dmg")
    assert neu.count("os: macos-26,") == 1, "Runner-Zeile für aarch64 nicht eindeutig"
    neu = neu.replace("os: macos-26,", "os: [self-hosted, macOS, ARM64],")
    nasm_alt = (
        "          wget https://www.nasm.us/pub/nasm/releasebuilds/2.16.03/macosx/nasm-2.16.03-macosx.zip\n"
        "          echo \"0d29bcd8a5fc617333f4549c7c1f93d1866a4a0915c40359e0a8585bb1a5aa75  nasm-2.16.03-macosx.zip\" | shasum -a 256 -c -\n"
        "          unzip nasm-2.16.03-macosx.zip\n"
        "          sudo cp nasm-2.16.03/nasm /usr/local/bin/nasm\n"
        "          nasm --version\n")
    nasm_neu = (
        "          curl -fsSLO https://www.nasm.us/pub/nasm/releasebuilds/2.16.03/macosx/nasm-2.16.03-macosx.zip\n"
        "          echo \"0d29bcd8a5fc617333f4549c7c1f93d1866a4a0915c40359e0a8585bb1a5aa75  nasm-2.16.03-macosx.zip\" | shasum -a 256 -c -\n"
        "          unzip -o nasm-2.16.03-macosx.zip\n"
        "          mkdir -p \"$RUNNER_TEMP/bin\"\n"
        "          cp nasm-2.16.03/nasm \"$RUNNER_TEMP/bin/nasm\"\n"
        "          echo \"$RUNNER_TEMP/bin\" >> \"$GITHUB_PATH\"\n"
        "          \"$RUNNER_TEMP/bin/nasm\" --version\n")
    assert neu.count(nasm_alt) == 1, "NASM-Schritt nicht eindeutig"
    neu = neu.replace(nasm_alt, nasm_neu)

    ZIEL.write_text("# Erzeugt von res/lipega/workflow_erzeugen.py – nicht von Hand ändern\n" + neu)
    print(f"geschrieben: {ZIEL.relative_to(WURZEL)}")


if __name__ == "__main__":
    main()
