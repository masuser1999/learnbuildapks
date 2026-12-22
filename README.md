# learnbuildapks

> Based on the [FiorenMas template](https://github.com/FiorenMas/Revanced-And-Revanced-Extended-Non-Root), GPL-3.0. Build pattern inspired by that template; this project's scripts are an original implementation for a different, smaller app set.

A learning project by **masuser1999**: configuration and automation that patch 9 Android apps (non-root, **arm64-v8a only**, **default patches only**, **stable patch bundles only**) and publish the results to a **private** repository.

## Hybrid layout

- **This public repo** (`masuser1999/learnbuildapks`): code, configuration, documentation, credits, and a checker workflow that runs every 30 minutes. It contains **no APKs, no stock APKs, and no signing secrets**.
- **Private repo** (`masuser1999/learnbuildapks-private`): the build workflow and the patched APK releases. Only the owner can access it. The persistent signing key exists only as GitHub Actions secrets there.

**Downloads:** patched APKs are published only in the private repo's Releases. There are no public APK downloads here.

## Apps

Only **YouTube** is enabled right now (pilot). The other 8 apps are present in `config/apps.json` but disabled until the owner enables them.

### Reseam Official

| App | Package | Provider | Status |
|---|---|---|---|
| YouTube | `com.google.android.youtube` | Reseam official bundle | **Enabled (pilot)** |
| Instagram | `com.instagram.android` | Reseam official bundle | Disabled |
| Pinterest | `com.pinterest` | Reseam official bundle | Disabled |
| Reddit | `com.reddit.frontpage` | Reseam official bundle | Disabled |
| Twitter/X | `com.twitter.android` | Reseam official bundle | Disabled |
| YouTube Music | `com.google.android.apps.youtube.music` | Reseam official bundle | Disabled |

### Reseam Community

| App | Package | Provider | Status |
|---|---|---|---|
| Google Photos | `com.google.android.apps.photos` | reseam-community/madkarma-patches | Disabled |
| Proton VPN | `ch.protonvpn.android` | reseam-community/cossale-patches | Disabled |

### Morphe-JasonWu

| App | Package | Provider | Status |
|---|---|---|---|
| Gboard | `com.google.android.inputmethod.latin` | Morphe patcher + jasonwu1994/Gboard-patches | Disabled |

Patch providers are never swapped: no ReVanced, no Morphe for the Reseam apps, no other community bundles. Patch selection is always the bundle's own defaults; no individual patch is manually enabled or disabled.

## How it works

1. Every 30 minutes (`*/30 * * * *`), the checker in this repo reads the latest **stable** patch bundle metadata for each enabled app and works out the exact stock app version that bundle supports.
2. If that bundle version + stock version combination has not been built yet, it triggers the private repo's build workflow. If nothing changed, it does nothing — identical APKs are never rebuilt every 30 minutes.
3. The private build downloads the **exact bundle-pinned stock version** (never just "latest"), verifies it, patches it with default patches, signs it with the one persistent signing key, and uploads it to the private Releases. Each app is its own matrix job (`fail-fast: false`), so one failure never blocks the others, and a failed build never deletes the last successful APK.

Manual runs: the checker workflow supports `workflow_dispatch`; the private build workflow supports `workflow_dispatch` with all/single app choice and an optional `force_rebuild`.

## Stock APK sources

Exact fallback order, per app:

1. **Verified cache** — GitHub Actions cache in the private repo, keyed by package + exact version + arm64-v8a. A stock APK is cached only after verification. Stock APKs are never committed and never published.
2. **APKPure** (primary)
3. **APKMirror** (fallback 1)
4. **Uptodown** (fallback 2)
5. **APKCUBE** (fallback 3)

No Google Play (it cannot reliably fetch exact pinned old versions in GitHub Actions) and no F-Droid (it does not host 8 of the 9 apps). No other APK sites.

Rules that always apply:

- Only the exact version the patch bundle declares compatible is fetched. If a source does not have that exact version, that is logged and the next source is tried. A different version is never patched just because it downloaded.
- After download, and after merging split APKs (`.xapk` / `.apkm` / `.apks`), the APK is verified: exact package name, exact version, arm64-v8a native libraries only, valid APK. On any mismatch the download is deleted, the exact reason is logged, and the next source is tried.
- No Cloudflare/bot-check bypass tools. If a source blocks the request, the exact reason is logged and the next source is tried. More sources reduce failures; they do not guarantee success.
- App page URLs live in `config/apps.json` and were verified against the exact package name. If a URL could not be confirmed, it is marked as such and that source is skipped for that app (currently: APKCUBE for YouTube Music).

## GmsCore

Use [Reseam GmsCore](https://github.com/Reseam/gmscore/releases) where needed; do not mix it with MicroG RE. Per-app status, checked against the patch bundles' own documentation on 2026-12-22:

| App | GmsCore |
|---|---|
| YouTube | Optional. The official GmsCore support patch signs in through Reseam Keyring or through GmsCore; not required on phones with Google Play services. |
| YouTube Music | Optional, same as YouTube. |
| Pinterest | Optional. Official GmsCore support patch (Keyring or GmsCore); Google login works without GmsCore on phones with Google Play services. |
| Google Photos | Required for sign-in in the patched clone: madkarma-patches uses a separate Reseam GmsCore installation for sign-in. |
| Instagram | Not required / not confirmed — no GmsCore support patch listed in the official bundle checked. |
| Reddit | Not required / not confirmed — official Google sign-in patch uses Reseam Keyring; no GmsCore requirement stated. |
| Twitter/X | Not required / not confirmed — no GmsCore support patch listed in the official bundle checked. |
| Proton VPN | Not required / not confirmed — cossale-patches lists no GmsCore patch. |
| Gboard | Not required / not confirmed — jasonwu1994 patches list no GmsCore requirement. |

## Configuration

`config/apps.json` is the single file to edit to add/remove/enable/disable an app (keep the copy in the private repo in sync). It holds the 9 apps, their exact providers, enabled flags, GmsCore notes, and verified stock source URLs.

## Credits and license

See [CREDITS.md](CREDITS.md) and [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md). This project's code and configuration are licensed under **GPL-3.0** (see [LICENSE](LICENSE)), following the FiorenMas template. The Reseam official patch bundle is AGPL-3.0; other bundles keep their own licenses — see CREDITS.md.

## Disclaimer

Unofficial learning project. Not affiliated with, endorsed by, or connected to the original app developers or to the patch projects credited above. All app names and trademarks belong to their respective owners. Patched APKs are built and kept in a private repository for the owner's own learning and personal use.
