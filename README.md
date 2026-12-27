# NHL 27 Be a Pro Editor

**[Download for Windows (64-bit)](https://github.com/VenomGames120/nhl27-be-a-pro-editor/releases/latest)** · [Release notes](CHANGELOG.md) · [Report a bug](https://github.com/VenomGames120/nhl27-be-a-pro-editor/issues/new)

Edit an offline NHL 27 goalie or skater career on Windows 10 or 11. Choose a save, review exactly what will change and keep a verified backup each time you write.

![Player profile with an example Seattle goalie](docs/profile.png)

## Getting started

1. Open the [latest release](https://github.com/VenomGames120/nhl27-be-a-pro-editor/releases/latest) and download the file ending in **-windows.zip** under Assets. The source code ZIP is for developers.
2. Extract the whole ZIP to a new folder. Run **NHL27-Be-a-Pro-Editor.exe**. Keep the `editor` and `runtime` folders beside it. No Python installation is needed.
3. Save your career in NHL and return to the main menu or close NHL. Keep a separate manual save before your first edit.
4. Click the career button in the top left, then **Choose save folder**. Select your Faceoff folder or the **PPSA34063** folder containing `BeAPro0`, `BeAPro1` and the other slots.
5. Confirm the player, date and slot. **Refresh** opens the most recently written regular save. The career list sorts by in-game date and hides automatic backup slots.
6. Make your changes. **Find** or **Ctrl+K** jumps to a setting. Click **Review edits**, check the folder and slot, then **Back up & save**.
7. In NHL, choose **Be a Pro → Load** and open the same slot. Continue can load a different autosave.

## What you can change

| Section | Controls |
| --- | --- |
| My Pro | Player details, appearance, existing face scans, equipment, energy, points, followers, relationships, supported salary fields and goalie feedback grades |
| Ratings | Current and base attributes, All 99, player presets and three X-Factor slots with individual tiers or Elite (red) for equipped abilities |
| League | Roster records, line swaps, captaincy, team tactics, draft pick ownership and supported NHL injuries |
| Gameplay | Career settings, simulation options and searchable CPU and human sliders |
| Backups | Create a checkpoint, open the backup folder or restore an earlier copy of the selected slot |

Available controls depend on the save, position and career stage. The editor works with the offline PPSA34063 save format. It runs independently of Faceoff and NHL Kit.

- **Relationships** — Set Teammates, Management and Brand individually. 10,000 is neutral. Max sets one bar to 20,000, which showed a full Trusted bar in NHL. Future events can change it.
- **Goalie grades** — Edit Saves, Positioning and Team Play individually or set all three to 100%. This changes the hub display only.
- **Face scans** — Choose hair and facial hair in NHL first. Licensed heads can change the available styles. Restore first saved face uses the earliest matching editor backup. The editor includes no game textures or face scans.
- **Ratings and lines** — All 99 also updates progression where supported. NHL can recalculate ratings, change lines and scratch players.
- **Draft** — Swap ownership of two picks in the same round before the draft. NHL still decides which player gets picked.
- **Salary and injury edits** are experimental. Try them on a spare career. Some controller settings can be overridden by global preferences.

## Backups and recovery

Backups are stored under `Editor Backups` beside the save directory. Restoring a backup rolls back the whole slot, including progress. The editor backs up the current slot before restoring.

If a write is interrupted, close NHL and keep the original, backup and any pending folder. If the slot is missing, copy the complete slot folder from the verified backup's `original` directory into `PPSA34063`. Never merge two slots.

## Updates and privacy

Use **Updates** to check GitHub, or turn on checks at startup. Downloads require a click. Extract each update into a fresh folder. Saves and backups stay in place.

The interface runs locally in Edge or your default browser. Your last folder is remembered on this PC. Update checks send no career data to GitHub. When reporting a problem, include the editor version, position, career stage and error message. Please leave saves and private details out of public issues.

Independent community project. No affiliation with EA, the NHL or Faceoff. See [launcher integration and build instructions](FACEOFF.md) for the optional Faceoff handoff.
