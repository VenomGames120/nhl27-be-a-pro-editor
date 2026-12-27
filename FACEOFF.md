# Faceoff integration proposal

The standalone Windows build runs without a launcher. No registration or install is needed. This is a proposed handoff for the Faceoff author, not a registered Mods entry.

| Item | Value |
| --- | --- |
| Display name | NHL 27 Be a Pro Editor |
| Scope | Offline Be A Pro careers for PPSA34063 |
| Release | Latest public stable GitHub release |
| Asset pattern | NHL27-Be-a-Pro-Editor-*-windows.zip |
| Entry point at ZIP root | NHL27-Be-a-Pro-Editor.exe |
| Preferred argument | --save-dir "absolute path to the active PPSA34063 folder" |
| Alternate argument | --faceoff-dir "absolute path to the launcher folder" |
| Working directory | Any |
| Installation | Extract the entire ZIP to a fresh directory. Keep runtime and editor alongside the EXE. |
| Network | Manual update checks or opt-in startup checks. No telemetry. |
| Uninstall | Remove the extracted editor folder. Backups stay beside the saves. |

Launch as the normal desktop user. Pass paths as argument array entries. The launcher does not need to pass tokens, profile names or credentials. Without arguments the editor checks its parent directories for _SaveData/PPSA34063, then the user's last folder. It falls back to a picker. If Faceoff manages more than one save root please use --save-dir explicitly. Do not run silently or write to loaded careers.

For unattended packaging checks, add --self-test. This reads regular saves in the supplied test directory without starting a window or applying edits. Exit code zero means the check finished. For explicit folders, include a known test slot and check its hash afterwards.

## Maintainer release procedure

Use Python 3.12 x64 with requirements.txt on Windows. Run python -B -m unittest discover -s tests -v and python -B build.py. The local build is a preview unless GITHUB_REPOSITORY contains the actual owner/repository. Update editor/VERSION, then create the matching stable tag, for example v1.0.0. The GitHub Actions workflow builds the portable ZIP and checksum, then stages a draft release. Review the changes and test the extracted package on spare careers before publishing the draft. GitHub Releases is the update feed. Keep the asset name format and launch arguments stable.

The public repository should contain only this source tree. Never add saves, fixtures from the game, personal settings, dumps or logs to the repository.
