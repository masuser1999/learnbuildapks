# Setup (one-time, after both repos exist)

1. Create **public** `masuser1999/learnbuildapks` and push this `public/` folder to it.
2. Create **private** `masuser1999/learnbuildapks-private` and push the `private/` folder to it.
3. In the **private** repo, add Actions secrets for the one persistent signing keystore (PKCS#12 with exactly one key):
   - `SIGNING_KEYSTORE_BASE64` — base64 of the `.p12` file
   - `SIGNING_KEYSTORE_PASSWORD`
   - `SIGNING_KEY_ALIAS` — alias of the single key (used by Morphe; Reseam signs with the first key in the keystore)
4. In this **public** repo, add one Actions secret so the checker can trigger private builds:
   - `PRIVATE_REPO_TOKEN` — a fine-grained personal access token scoped **only** to `masuser1999/learnbuildapks-private` with Actions read/write (and contents read, to check existing releases). Nothing else.
   Without this token the checker still runs and records what it sees in `state/last-built.json`, but it cannot dispatch builds.
5. Run the private **Build patched APKs** workflow manually once with `app: youtube` (pilot). Check the private Releases, then stop. The other 8 apps stay disabled until the owner says "CONFIRMED, ENABLE ALL", at which point flip their `enabled` flags in `config/apps.json` in **both** repos.

Never commit APKs, stock APKs, keystores, or passwords to either repo. `.gitignore` blocks the obvious file types, but check before pushing anyway.
