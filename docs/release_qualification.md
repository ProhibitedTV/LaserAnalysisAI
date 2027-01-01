# Native release qualification

The source tree builds LaserLab `0.11.1`. Check [GitHub Releases](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest) for the current stable download. Track public version, qualification artifacts and outstanding native field checks on the [Wiki release-status page](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Release-Status).

## Linux desktop

The Linux x86-64 release targets Debian 12 (glibc 2.36) and Ubuntu 24.04.
Check the runtime with `getconf GNU_LIBC_VERSION` and the unpacked CLI with
`./LaserLabCLI build-info`. If the loader reports a missing glibc version, check
the build and distribution before launching. Never replace files under `/lib`
or copy shared libraries from another distribution.

The dashboard requires a working graphical session with X11 or XWayland. On a
minimal Debian 12 system with that session available, these are the desktop
libraries used by the release check.

```sh
sudo apt-get install libgl1 libglib2.0-0 libdbus-1-3 libfontconfig1 fonts-dejavu-core \
  libxcomposite1 libxcb-image0 libxcb-shape0 libxcb-render-util0 libxcb-icccm4 \
  libxcb-keysyms1 libxcb-xinerama0 libxkbcommon-x11-0 libxcb-xkb1
```

CI builds inside the pinned Debian 12 Python image in `scripts/linux-release.Dockerfile`.
Keep the Linux PyQt5 binding at 5.15.11 until a replacement passes both X11 checks.
With 5.15.13 the Debian 12 test crashed in `QCoreApplication::arguments()` when
opening a minimal window, even though the offscreen checks passed.
It runs `scripts/check_linux_bundle.sh` against the extracted ZIP in a separate Debian
desktop image and on Ubuntu 24.04. The CLI test uses bare Debian slim and the Ubuntu
runner. It rejects a corrupt image, retries with a good one, checks that a second
failure preserves existing files, then analyzes, reports and exports a sealed bundle.
The X11 checks use virtual displays. Native WSL/WSLg acceptance remains a field check.

## Producing candidates

Run the Cross-platform Release workflow manually on the reviewed commit. The reusable Python 3.10/3.11 CI workflow must pass before the four native builds start. Leave **publish** disabled. Branch builds upload candidates. A tag build stages a draft.

For a local host build, install the declared build dependencies in a development environment, then run:

```text
python scripts/build_release.py --output-dir dist
```

The builder requires a clean Git source tree, uses the current host's target, and rechecks commit/tree identity during packaging. Default archives include `candidate-<source revision>` in the name. Existing work/output folders and archives are retained; repeat into a fresh ignored directory such as `dist/qualification-02`, or a directory outside the checkout.

Embedded and external sample resources use the same allow-list: declared redistributable fixtures and fixed attribution/manifest/benchmark metadata. Unexpected local media are omitted. The workflow records OpenCV's codec configuration and runs the complete source demo on every native host before freezing; packaged startup/resources/demo/diagnostics/benchmark checks must also pass. OpenCV is constrained below 4.13 after native-host Theora failures with 4.13/4.14; the 4.12.0.88 wheels decoded all four public fixtures across all four targets. Raising that bound requires requalifying source and frozen decoding on all four targets.

For a quick dependency diagnosis, run **Fixture Codec Compatibility** with an exact four-part wheel version. It decodes a frame from every redistributable fixture on the four native hosts and reports the selected video backend. The release workflow also accepts an optional `probe-opencv` input for this decode-only check; leaving it blank retains the full source/build gates. Codec probes produce no native archive or release and do not replace full demo, package or native UI qualification.

Linux uses the headless OpenCV wheel for image and video processing and PyQt for the desktop. Use a fresh Python environment when migrating from the standard OpenCV wheel, since both wheels provide the same `cv2` module. The release workflow extracts the Linux ZIP and checks for a dashboard window on a virtual X11 display with the Ubuntu runtime libraries installed. The packaged `--smoke-first-run` check drives the guide, one-frame practice run, sealed candidate review, review completion and canceled reveal in Qt. The packaged `--smoke-ocr-controls` check generates two local clips, checks sealing through review completion, confirms the reveal and verifies four frame previews. The builder checks the CLI `build-info` output against the embedded identity. The Linux build also checks startup with an unusable log directory. Interactive walkthroughs still use the native field checklist.

Each bundle records source commit/tree, version, channel, target and build environment in `BUILD-INFO.json`. `SHA256SUMS` covers the bundle files; the separate `.zip.sha256` identifies the complete archive. These identify the produced artifacts, not bit-for-bit reproducibility across machines or native usability.

## Qualification and publication

1. Identify the exact archive and source revision, and verify its checksum.
2. Record supported-version CI and headless package checks separately from actual native UI checks. Follow the canonical [Wiki first-user checklist](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/First-User-Check). Do not infer native or volunteer acceptance from an offscreen render or successful build.
3. Resolve release-blocking UI/integration failures. Record platform, artifact identity, steps, observations and limits without private footage or participant information. A tool/capture failure is an unverified check, not a pass or an application crash.
4. Prepare the intended version in both `laserlab/__init__.py` and `pyproject.toml` through the normal reviewed process. A tag must exactly match that version and point to the checkout being built. Tag builds retain the ordinary version/target archive name and stage a draft release after automated checks.
5. Qualify the actual draft assets before promoting that draft. Publishing must retain the verified bytes; rebuilding after acceptance would require requalification. Nonfinal version tags are marked prerelease. Do not publish while required native UI/integration/CI checks remain unresolved.

The workflow verifies archive checksums before draft creation. It cannot establish human comprehension, consent, optical validity, provider contribution authorization or interactive acceptance on unavailable platforms. Those remain explicit issue/field-review work, including #41 and #48.
