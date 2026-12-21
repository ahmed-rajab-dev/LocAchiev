# Archived Older Goldberg Emulator DLLs

This directory stores the previous Goldberg Steam Emulator (GSE) binaries that were originally bundled in `gbe_settings_generator/_DEFAULT/0/` before upgrading `_DEFAULT/0/` to the newer `regular` build from `emu-win-release`.

## Archived Files

| File | Size (Bytes) | Original Timestamp | Source Location |
| :--- | :--- | :--- | :--- |
| `steam_api.dll` | `16,284,584` | `2026-02-16` | `gbe_settings_generator/_DEFAULT/0/steam_api.dll` |
| `steam_api64.dll` | `18,231,208` | `2026-02-16` | `gbe_settings_generator/_DEFAULT/0/steam_api64.dll` |

## Why They Were Archived

- `gbe_settings_generator/_DEFAULT/0/` was updated to use the newer `regular` DLLs (`steam_api.dll` at `9,189,288` bytes and `steam_api64.dll` at `11,429,288` bytes) from `emu-win-release/release/regular/`.
- These older binaries are preserved here for rollback, compatibility testing with legacy games, or comparing deployed file sizes in previously prepared games (`api_new/`).
