# NHL 27 Be a Pro Editor

[**Download for Windows x64**](https://github.com/VenomGames120/nhl27-be-a-pro-editor/releases/latest) · [Release notes](CHANGELOG.md) · [Report a problem](https://github.com/VenomGames120/nhl27-be-a-pro-editor/issues/new)

Edit offline NHL 27 goalie and skater careers on Windows 10 or 11. Review your changes before saving. The editor backs up the selected slot and checks the edited files before replacing it.

![Example goalie profile in the editor](docs/profile.png)

## First edit

1. Open **[Releases](https://github.com/VenomGames120/nhl27-be-a-pro-editor/releases/latest)** and download the asset ending in **-windows.zip**. Extract the entire ZIP. Keep the `editor` and `runtime` folders beside **NHL27-Be-a-Pro-Editor.exe**. Python is included.
2. In NHL, make a spare manual save. Return to the main menu or close NHL so the game can't overwrite your edit.
3. Run **NHL27-Be-a-Pro-Editor.exe**. If your careers don't appear, click **Choose save folder**. Select `_SaveData/PPSA34063`, the folder that contains `BeAPro0`, `BeAPro1` and the other slots.
4. Check the player, team, date and slot. Click the career name to switch saves. The list sorts regular saves by career date and hides automatic backups. **Refresh** opens the most recently written regular save.
5. Make an edit. Use **Find** or **Ctrl+K** to jump to a setting. Choose **Review edits**, confirm the slot and folder, then click **Back up & save**.
6. In NHL, choose **Be a Pro → Load** and open the same slot. **Continue** can load a different autosave.

The editor looks for a nearby save folder or remembers the one you select. The list updates a few seconds after NHL finishes saving. Your selection stays put. Reopen a slot if NHL changes it while you have edits pending.

## What you can change

| Section | Controls |
| --- | --- |
| My Pro | Player details, appearance, existing face scans, player card photos, commentary IDs (experimental), equipment, energy, points, followers, relationships, contracts (experimental) and goalie feedback grades |
| Ratings | Current and base attributes, All 99, player presets and three X-Factor slots with individual tiers or Elite (red) for equipped abilities |
| League | Roster records, one-for-one NHL trades (experimental), line swaps, captaincy, team tactics, draft pick ownership and injury clearing (experimental) |
| Gameplay | Career settings, simulation options and searchable CPU and human sliders |
| Backups | Create a checkpoint, open the backup folder or restore an earlier copy of the selected slot |

Available controls depend on the save, position and career stage. The editor reads offline `PPSA34063` saves. If a slot is unreadable, use a fresh manual save and check the folder before retrying.

## Before you edit

- **Relationships** — Set Teammates, Management and Brand individually. 10,000 is neutral. Max sets one bar to 20,000, which showed a full Trusted bar in NHL. Future events can change it.
- **Goalie grades** — Edit Saves, Positioning and Team Play individually or set all three to 100%. This changes the hub display only.
- **Measurements** — Use **Units** in My Pro → Profile or in a roster player’s details. Choose Imperial (feet, inches and pounds) or Metric (centimetres and kilograms). Type a height like `6'1` or choose one from the dropdown. The editor remembers your choice of units. NHL stores whole inches and pounds, so the metric menu shows the equivalent values to one decimal place. Switching units leaves your save unchanged.
- **Player card** — Search by name or ID on My Pro → Profile to use an existing photo. The photo, face scan and commentary name are separate choices.
- **Face scans** — Choose hair and facial hair in NHL first. Licensed heads can change the available styles. Restore first saved face uses the earliest matching editor backup. The editor includes no game textures or face scans.
- **Ratings and lines** — All 99 also updates progression where supported. NHL can recalculate ratings, change lines and scratch players.
- **Draft** — Swap ownership of two picks in the same round before the draft. NHL still decides which player gets picked.
## Experimental features

Keep a separate manual save before trying these. You can review changes and restore a previous copy under **Backups**.

| Feature | How it works | Limits |
| --- | --- | --- |
| Commentary names | Choose a player under My Pro → Profile to use their audio ID. | The ID survives a reload. Spoken names have not been confirmed in a broadcast. |
| Injury clearing | League → Injuries shows supported NHL injuries. | Your own injuries and pending decisions are read-only. Clearing an injury won't guarantee a lineup spot. |
| Contracts | Edit annual salary and remaining seasons under My Pro → Coach & career or League → Roster. The current season counts. | The estimate assumes a constant salary. Past earnings stay unchanged. Future negotiations and renewals are unverified. |
| Trades | League → Trades swaps two dressed NHL players in the same position group. Your Pro needs a matching lineup spot. Each player takes the other’s line and special-team assignments. | Injuries, captaincy and duplicate jerseys can block a swap. Check cap space and retired numbers yourself. Direct swaps skip negotiation, clauses and trade history. |

## Restore a save

Open the career, go to **Backups** and choose a copy by date. Restoring rolls back the entire slot, including any progress made since that backup. The editor saves a copy of the current slot first.

If an interrupted write leaves your slot missing, close NHL. Keep any pending files. Find the verified backup in `Editor Backups` beside `PPSA34063`. Copy the whole slot from its `original` folder back into `PPSA34063`. Never merge two slots.

## Updates and privacy

Open **Updates** to check GitHub, or enable startup checks. Downloads require a click. Extract each update into a fresh folder. Your saves and backups stay in place.

The editor runs locally in Edge or your default browser. Update checks send no career data to GitHub. When [reporting a problem](https://github.com/VenomGames120/nhl27-be-a-pro-editor/issues/new), include the editor version, position, career stage and error message. Keep saves and personal information out of public issues.

Independent community project. No affiliation with EA or the NHL.
