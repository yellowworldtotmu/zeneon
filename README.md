# Zeneon

Zeneon is a full source revival stack for **Rec Room build 2021.01.15** (Steam depot 471711, raw client build ID `20210107`, IL2CPP metadata 24.3). It is a fork of [DorkNet](https://github.com/Alexa-RR/Dorknet) by Alexa, retargeted from the December 2020 build to January 2021 and licensed AGPL-3.0 (see `NOTICE` and `LICENSE`).

Zeneon does **not** include Rec Room game files. Supply your own legally acquired 2021.01.15 install.

## What is in this repo

| Path | What it is |
|---|---|
| `DorkNet.Server/` | ASP.NET Core (.NET 9) private server: auth, profiles, rooms, match, chat, clubs, commerce, storage, version check. SQLite or PostgreSQL. Single-origin mode serves every service under `/__dn/{service}/...`. |
| `DorkNet.ClientMod/` | MelonLoader 0.6.6 client mod, built as `Zeneon.ClientMod.dll`. Rewrites `*.rec.net` calls to the Zeneon server, hooks Jan 2021 chat RPCs, and writes `UserData/zeneon-diagnostics.log`. |
| `launcher/` | Windows WPF launcher (`Zeneon.Launcher`, output `zeneon.exe`): finds a 2021.01.15 install, downloads server + client patch, patches the client, starts server + name server, launches the game. |
| `tools/patch-zeneon-client.ps1` | Manual client patcher: MelonLoader, mod DLL, Steam API stub, config, and the `ns.rec.net` bootstrap literal in `global-metadata.dat`. |
| `tools/zeneon-name-server.py` | Tiny HTTP name server that returns the Zeneon single-origin service map. |
| `.devcontainer/` | GitHub Codespaces setup: builds the server, starts server on port 8080 and name server on 8081. |
| `.github/workflows/client-smoke.yml` | Windows CI job that downloads the real 2021.01.15 client, patches it, starts server + name server, launches `RecRoom.exe`, and uploads logs and a screenshot. |
| `.github/workflows/release.yml` | Builds the release zips on a `v1-january-*` tag. |

Retarget facts used throughout: version key `january_2021_01_15`, raw build ID `20210107` -> `january_2021_01_15`, version plugin `Late2020VersionPlugin`, install folder `RecRoom_Data/`, real game exe `RecRoom.exe`, launcher stub `Recroom_Release.exe`.

## Run the server in GitHub Codespaces

1. Open <https://github.com/yellowworldtotmu/zeneon>, select branch `january-2021-01-15`, then **Code -> Codespaces -> Create codespace on january-2021-01-15**. CLI equivalent: `gh codespace create -R yellowworldtotmu/zeneon -b january-2021-01-15`.
2. The devcontainer builds `DorkNet.Server` (`.devcontainer/post-create.sh`) and then runs `.devcontainer/start-zeneon.sh` on every start.
3. Ports: **8080** = Zeneon server (API), **8081** = name server. Both are auto-forwarded. Codespaces starts forwarded ports as private and resets them to private on each restart, so `start-zeneon.sh` and `postAttachCommand` run `gh codespace ports visibility 8080:public 8081:public -c "$CODESPACE_NAME"`. If a port still answers 404, open the **Ports** tab, right-click the port, set **Port Visibility -> Public** (or run `gh codespace ports visibility 8080:public 8081:public -c <codespace-name>` from your machine).
4. Check the deployment:
   - `https://<codespace-name>-8080.app.github.dev/healthz` returns `{"status":"ok"}`.
   - `https://<codespace-name>-8080.app.github.dev/__dn/ns/` returns the service map JSON. Every service URL is `<codespace-url>/__dn/{service}/`.
5. Optional secrets: set `PHOTON_APP_ID` (and optionally `PHOTON_VOICE_APP_ID`, `PHOTON_CLOUD_REGION`) as Codespace secrets at <https://github.com/settings/codespaces>, then stop and start the Codespace (a newly added secret is not injected by `start-zeneon.sh` alone; rebuild the Codespace if it still does not appear). Without a real Photon Realtime AppId the server still starts and serves HTTP APIs, but Photon rooms cannot be joined.
6. Restart: `bash .devcontainer/start-zeneon.sh`. Logs: `~/.zeneon/server.log` and `~/.zeneon/nameserver.log`. The SQLite database is `~/.zeneon/zeneon.db`.

The server advertises its own public URL from `CODESPACE_NAME` (via `Domain__SingleOriginBaseUrl`). A free Codespace stops after its idle timeout; start it again from GitHub to bring Zeneon back.

## Run the server locally

```bash
dotnet build DorkNet.Server/DorkNet.Server.csproj -c Release
export ASPNETCORE_ENVIRONMENT=Development
export ASPNETCORE_URLS=http://0.0.0.0:8080
export Domain__Apex=localhost
export Domain__Scheme=http
export Domain__SingleOriginBaseUrl=http://127.0.0.1:8080
export Database__Provider=sqlite
export Database__SqlitePath=/tmp/zeneon.db
export Jwt__Secret="$(head -c 64 /dev/urandom | base64 | tr -d '\n')"
export Photon__AppId='<your Photon Realtime AppId>'
cd DorkNet.Server/bin/Release/net9.0 && dotnet DorkNet.Server.dll
```

In a second terminal, start the name server for local single-origin clients:

```bash
python3 tools/zeneon-name-server.py --server http://127.0.0.1:8080 --port 80
```

`curl http://127.0.0.1:8080/__dn/ns/` shows the service map. `Domain__Apex` is used for legacy subdomain-style hosts while `Domain__SingleOriginBaseUrl` enables the `/__dn/{service}/...` routes.

## Use the Windows client (2021.01.15)

You must supply your own legally acquired install. A 2021.01.15 install has `Recroom_Release.exe` (~1.37 MB, launcher stub), the real game `RecRoom.exe` (~650 KB), and `RecRoom_Data/` with `il2cpp_data/Metadata/global-metadata.dat` (IL2CPP metadata 24.3).

### Option A: Zeneon launcher

1. Download `zeneon-launcher-win-x64.zip` from the latest **Releases** entry with tag prefix `v1-january-`. Unzip it and run `zeneon.exe` (Windows x64, .NET 9 self-contained).
2. Select your Rec Room 2021.01.15 folder. The launcher detects `Recroom_Release.exe` by size (1.30-1.45 MB) and accepts both `RecRoom_Data` and `Recroom_Release_Data`.
3. Host mode downloads `zeneon-server-january_2021_01_15-win-x64.zip` and `zeneon-clientpatch-january_2021_01_15.zip`, installs MelonLoader 0.6.6, the mod, the Steam API stub (appid 471710), the mod config, and the metadata bootstrap literal, then starts the server (port 8080) and local name server (port 80) and launches `RecRoom.exe`.
4. Set a real Photon Realtime AppId when prompted. Without it, rooms cannot join.

### Option B: manual patch (local server or Codespaces server)

Build or unzip `MelonLoader.x64.zip` (v0.6.6) and `Zeneon.ClientMod.dll`, then run from this repo:

```powershell
.\tools\patch-zeneon-client.ps1 `
  -RecRoomDir 'C:\Games\RecRoom-2021.01.15' `
  -MelonLoaderZip '.\MelonLoader.x64.zip' `
  -ModDll '.\DorkNet.ClientMod\bin\Release\Zeneon.ClientMod.dll' `
  -PhotonAppId '<your Photon Realtime AppId>' `
  -SingleOriginBaseUrl 'https://<codespace-name>-8080.app.github.dev' `
  -NameServerPort 8080 -PatchNameServer
```

Then start the name server against the same server URL and launch the game:

```powershell
python tools\zeneon-name-server.py --server https://<codespace-name>-8080.app.github.dev --port 8080
& 'C:\Games\RecRoom-2021.01.15\RecRoom.exe'
```

For a local server, use `-SingleOriginBaseUrl http://127.0.0.1:8080 -PatchNameServer` (default name-server port 80; start `tools/zeneon-name-server.py --port 80`) and launch `RecRoom.exe`, not `Recroom_Release.exe`.

Notes:
- MelonLoader 0.6.6 needs the .NET 6 runtime. Install it, or set `DOTNET_ROOT` to a .NET 6 runtime folder before launch.
- Mod config: `UserData/zeneon-clientmod.json` (the patcher also writes a copy to `MelonLoader/UserData/zeneon-clientmod.json`). `SingleOriginBaseUrl` rewrites every `*.rec.net` request to `<base>/__dn/{service}/...`; `ServerHost` is the fallback wildcard-DNS host.
- The script backs up changed files (`*.zeneon-original`, `*.steam-original`). Delete those and re-verify in Steam to restore an unpatched install.

## How the client connects

1. The 2021.01.15 client stores its name-server address in `RecRoom_Data/il2cpp_data/Metadata/global-metadata.dat` as the literal `https://ns.rec.net/?v=2`. The patcher replaces it with `http://127.0.0.1:0080/#` (or `http://127.0.0.1:<port>/#`).
2. The local name server answers with the Zeneon service map: every service (`api`, `auth`, `www`, `rooms`, `match`, `chat`, `clubs`, `commerce`, `storage`, `cdn`, ...) lives under `<SingleOriginBaseUrl>/__dn/{service}`. The server also serves this map directly at `/__dn/ns/`.
3. The mod rewrites `*.rec.net` strings and `Uri` objects to the single-origin URL (or to `*.<ServerHost>` when no single-origin base is set).
4. Version check: `/api/versioncheck/v4?v=20210107` maps build ID `20210107` to version key `january_2021_01_15`; other unknown build IDs get Update Required.

## Build from source

```bash
# Server (.NET 9)
dotnet build DorkNet.Server/DorkNet.Server.csproj -c Release

# Client mod (MelonLoader 0.6.6 reference assemblies; add -p:MelonLoaderDir=<path> for offline builds)
dotnet build DorkNet.ClientMod/DorkNet.ClientMod.csproj -c Release

# Launcher (WPF, can cross-build on Linux with EnableWindowsTargeting)
dotnet build launcher/Zeneon.Launcher.csproj -c Release -p:EnableWindowsTargeting=true
```

## Releases

Push a tag starting with `v1-january-` (for example `v1-january-2026.12.16`), or run **Actions -> Release (january-2021-01-15) -> Run workflow**. The workflow uploads:

- `zeneon-server-january_2021_01_15-win-x64.zip` (self-contained, single-file)
- `zeneon-server-january_2021_01_15-linux-x64.zip`
- `zeneon-clientpatch-january_2021_01_15.zip` (manifest, MelonLoader 0.6.6, `Zeneon.ClientMod.dll`, config template, Steam API stub with appid 471710)
- `zeneon-launcher-win-x64.zip` (`zeneon.exe` + `versions.json`)

Client-patch `manifest.json` layout: `plugin_dll` -> `Mods/`, `config_template` -> `UserData/zeneon-clientmod.json`, `loader_archive` -> install root, Steam stub -> `RecRoom_Data/Plugins/x86_64/steam_api64.dll` (backup `.steam-original`).

## Verification and limits

`client-smoke` on `windows-latest` downloads the 2021.01.15 archive, installs MelonLoader 0.6.6 and the .NET 6 runtime, runs `tools/patch-zeneon-client.ps1`, starts the Zeneon server and name server on the runner, launches `RecRoom.exe` for about two and a half minutes, captures a screenshot, and uploads all logs and server request lines as the `client-smoke-logs` artifact. Run it from **Actions -> client-smoke -> Run workflow**. To use your own Photon AppId in CI, add a repository Actions secret named `PHOTON_APP_ID` (<https://github.com/yellowworldtotmu/zeneon/settings/secrets/actions>); without it the workflow uses a placeholder ID. Repository Actions secrets are not passed to Codespaces: to use the AppId in the hosted Codespace, also add a Codespaces secret with the same name at <https://github.com/settings/codespaces>, then stop and start the Codespace.

- Verified in CI on a Windows runner (green run `49897159487`): the 2021.01.15 build is downloaded and patched (MelonLoader 0.6.6, `Zeneon.ClientMod.dll`, Steam API stub, metadata bootstrap literal). MelonLoader reads `UserData/zeneon-clientmod.json`, loads the mod, and installs its patches (39 `patch-ok`, 7 `patch-miss`, 2 `patch-fail`; the failures are `PlayerEmotes.LocalSendChatMessage(String,Boolean)` and `RpcChatMessage(String)`, so those two chat send paths are not hooked yet). The real client asks the local name server for the service map (`127.0.0.1 / -> service map`) and then calls the Zeneon server: `/api/config/v1/amplitude`, `/api/gameconfigs/v1/all`, `/api/roomkeys/v1/room?roomId=-1`, `/api/versioncheck/v4?v=20210107&p=0` (server resolves `20210107` to `january_2021_01_15`, status `0 ValidForPlay`), and `/cachedlogin/forplatformid/0/...` (HTTP 200). The client reaches the `ScreenAccountSelection` scene.
- With the placeholder Photon AppId, Photon logs `OperationResponse 230 ... ApplicationNotFound` from `ns.exitgames.com:5058`. With the real Photon Realtime AppId in the repository Actions secret `PHOTON_APP_ID`, green run `49907353729` reaches Photon: the mod log shows `[photon-state] state=PeerCreated ...` and then `state=ConnectedToMasterServer IsConnected=True IsConnectedAndReady=True CloudRegion=eu`, and the `ApplicationNotFound` response no longer appears. The smoke workflow passes the AppId to the game process as `Photon__AppId` / `Photon__VoiceAppId`; in CI the patch script writes an empty AppId to the on-disk config, and the mod masks AppId values in logs, so the uploaded config and log artifacts contain no AppId. `RegionPing: Failed to connect to NameServer` still appears in `player.log`.
- Verified by build: `DorkNet.Server`, `Zeneon.ClientMod.dll` and the Zeneon WPF launcher compile for `.NET 9` (`net9.0` / `net9.0-windows`). Server version-check tests pass. The release `v1-january-2026.12.16-r3` contains the four server, client-patch and launcher zip assets, including the client mod that masks AppId values in logs and reads `Photon__AppId` / `Photon__VoiceAppId` from the environment.
- Not verified: a full gameplay session (account login, dorm, rooms, multiplayer). The smoke run has no account login step, and the GitHub runner has no GPU, so the game window stays blank and graphics shaders are unsupported; check the `client-smoke-logs` artifact for the exact result of the latest run.

## Credits and license

Based on DorkNet (<https://github.com/Alexa-RR/Dorknet>) by Alexa, licensed AGPL-3.0. Zeneon is released under the same license; see `LICENSE` and `NOTICE`. The 2021.01.15 archive URL in the smoke workflow is a third-party archive and is not part of Zeneon.
