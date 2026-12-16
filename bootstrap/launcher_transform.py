#!/usr/bin/env python3
"""Rebrands and retargets the upstream DorkNet WPF launcher for Zeneon
(Rec Room 2021.01.15 / build 20210107).

Run from the repository root. Expects ./launcher from the upstream main
branch (DorkNet.Launcher.csproj) and overwrites ./versions.json.
"""
import pathlib
import sys

root = pathlib.Path('.')
launcher = root / 'launcher'
if not launcher.is_dir():
    sys.exit('launcher_transform: ./launcher directory is missing')

TEXT_SUFFIXES = {'.cs', '.xaml', '.csproj', '.md', '.json', '.manifest', '.config', '.props', '.targets'}

def replace_all(s, old, new):
    return s.replace(old, new)

# 1. Rename the project file first.
old_csproj = launcher / 'DorkNet.Launcher.csproj'
new_csproj = launcher / 'Zeneon.Launcher.csproj'
if old_csproj.exists():
    old_csproj.rename(new_csproj)

# 2. Mechanical rebrand of every text file in the launcher tree.
for path in sorted(launcher.rglob('*')):
    if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
        continue
    s = path.read_text(encoding='utf-8-sig')
    orig = s
    s = s.replace('raw.githubusercontent.com/DorkSquadRR/DorkNet/main/versions.json',
                  'raw.githubusercontent.com/yellowworldtotmu/zeneon/january-2021-01-15/versions.json')
    s = s.replace('DorkSquadRR/DorkNet', 'yellowworldtotmu/zeneon')
    s = s.replace('DorkNet.Launcher', 'Zeneon.Launcher')
    s = s.replace('DorkNet', 'Zeneon')
    s = s.replace('DORKNET', 'ZENEON')
    s = s.replace('dorknet', 'zeneon')
    if s != orig:
        path.write_text(s, encoding='utf-8')
        print('rebranded', path)

# 3. Targeted functional retargeting.
def edit(path, subs):
    p = root / path
    s = p.read_text(encoding='utf-8-sig')
    for old, new in subs:
        if old not in s:
            sys.exit(f'launcher_transform: missing text in {path}: {old[:90]!r}')
        s = s.replace(old, new)
    p.write_text(s, encoding='utf-8')
    print('retargeted', path)

edit('launcher/Backend/RecRoomVersionDetector.cs', [(
'''        // 2020.12.18 exe is ~700-800 KB.
        (700_000, 850_000, "2020.12.18"),
''',
'''        // 2020.12.18 exe is ~700-800 KB.
        (700_000, 850_000, "2020.12.18"),
        // 2021.01.15 (Zeneon): Recroom_Release.exe is 1,372,304 bytes and
        // ships beside RecRoom_Data/ instead of Recroom_Release_Data/.
        (1_300_000, 1_450_000, "2021.01.15"),
''')])

edit('launcher/Backend/RecRoomPicker.cs', [
(
'''            Title = "Select your Rec Room install's *_Data folder " +
                    "(e.g. Recroom_Release_Data inside the install).",''',
'''            Title = "Select your Rec Room install's *_Data folder " +
                    "(e.g. RecRoom_Data or Recroom_Release_Data inside the install).",'''),
(
'''                foreach (var dir in Directory.EnumerateDirectories(root))
                {
                    var data = Path.Combine(dir, "Recroom_Release_Data");
                    if (!Directory.Exists(data)) continue;
                    if (!Validate(data).ok) continue;
                    candidates.Add((data, Directory.GetLastWriteTimeUtc(data)));
                }
                var directData = Path.Combine(root, "Recroom_Release_Data");
                if (Directory.Exists(directData) && Validate(directData).ok)
                    candidates.Add((directData, Directory.GetLastWriteTimeUtc(directData)));
''',
'''                foreach (var dir in Directory.EnumerateDirectories(root))
                {
                    foreach (var dataName in new[] { "RecRoom_Data", "Recroom_Release_Data" })
                    {
                        var data = Path.Combine(dir, dataName);
                        if (!Directory.Exists(data)) continue;
                        if (!Validate(data).ok) continue;
                        candidates.Add((data, Directory.GetLastWriteTimeUtc(data)));
                    }
                }
                foreach (var dataName in new[] { "RecRoom_Data", "Recroom_Release_Data" })
                {
                    var directData = Path.Combine(root, dataName);
                    if (Directory.Exists(directData) && Validate(directData).ok)
                        candidates.Add((directData, Directory.GetLastWriteTimeUtc(directData)));
                }
'''),
(
'''        // Recroom_Release_Data/StreamingAssets is the consistent
        // checkable subfolder across all Rec Room builds we target.''',
'''        // <RecRoom>_Data/StreamingAssets is the consistent checkable
        // subfolder across all Rec Room builds we target (2021.01.15 uses
        // RecRoom_Data, older builds use Recroom_Release_Data).'''),
])

edit('launcher/Backend/ClientPatcher.cs', [
(
'''        "BepInEx/plugins/Zeneon.ClientPatch.dll",
        "MelonLoader/Mods/Zeneon.ClientMod.dll",
''',
'''        "BepInEx/plugins/Zeneon.ClientPatch.dll",
        "MelonLoader/Mods/Zeneon.ClientMod.dll",
        "BepInEx/plugins/DorkNet.ClientPatch.dll",
        "MelonLoader/Mods/DorkNet.ClientMod.dll",
'''),
(
'''                var dllTarget = Path.Combine(recRoomRoot, stub.ApiDest.Replace('/', Path.DirectorySeparatorChar));''',
'''                var apiDestRel = stub.ApiDest.Replace('\\\\', '/');
                // Release manifests written for the December 2020 build use
                // Recroom_Release_Data; the 2021.01.15 build renamed the folder
                // to RecRoom_Data. Rewrite transparently when only the new
                // folder exists.
                if (apiDestRel.StartsWith("Recroom_Release_Data/", StringComparison.OrdinalIgnoreCase) &&
                    !Directory.Exists(Path.Combine(recRoomRoot, "Recroom_Release_Data")) &&
                    Directory.Exists(Path.Combine(recRoomRoot, "RecRoom_Data")))
                {
                    apiDestRel = "RecRoom_Data/" + apiDestRel["Recroom_Release_Data/".Length..];
                    log.AppendLine($"[patch] steam stub path remapped to {apiDestRel}");
                }
                var dllTarget = Path.Combine(recRoomRoot, apiDestRel.Replace('/', Path.DirectorySeparatorChar));'''),
(
'''        var metadata = Path.Combine(recRoomRoot,
            "Recroom_Release_Data", "il2cpp_data", "Metadata", "global-metadata.dat");
        if (!File.Exists(metadata))
        {
            log.AppendLine("[patch] namespace bootstrap skipped: global-metadata.dat not found");
            return;
        }
''',
'''        string? metadata = null;
        foreach (var dataDir in new[] { "RecRoom_Data", "Recroom_Release_Data" })
        {
            var candidate = Path.Combine(recRoomRoot, dataDir, "il2cpp_data", "Metadata", "global-metadata.dat");
            if (File.Exists(candidate)) { metadata = candidate; break; }
        }
        if (metadata is null)
        {
            log.AppendLine("[patch] namespace bootstrap skipped: global-metadata.dat not found");
            return;
        }
'''),
(
'''                var zipPath = Path.Combine(patcherDir, manifest.LoaderArchive);''',
'''                var zipPath = Path.Combine(patcherDir, manifest.LoaderArchive);'''),
])

# 4. Zeneon versions manifest.
(root / 'versions.json').write_text('''{
  "$schema_version": 1,
  "$comment": "Zeneon branch-to-client-build manifest. Zeneon targets Rec Room 2021.01.15 (build ID 20210107, IL2CPP metadata 24.3).",
  "branches": [
    {
      "branch": "january-2021-01-15",
      "client_build": "2021.01.15",
      "alt_builds": ["2021.01.07"],
      "version_key": "january_2021_01_15",
      "release_tag_prefix": "v1-january",
      "supported": true
    }
  ]
}
''', encoding='utf-8')
print('wrote versions.json')
print('launcher transform complete')
