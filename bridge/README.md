# Libre 3 phone bridge · InsulinAbaccus 14.1

This optional US-only reader hosts the diary and its small, read-only Nightscout-compatible feed on your Android phone. You do not need to deploy a full Nightscout server. The bridge does **not** pair to your sensor. Abbott's app uploads to LibreLinkUp over the internet. Termux checks the follower account and Chrome reads the local history.

**Use the Abbott app or meter for monitoring and treatment.** This unofficial bridge is for retrospective review. It has no glucose alarms, dosing controls or guaranteed delivery. A successful sync can return an old reading. The private LibreLinkUp interface can change or refuse access.

## 1. Install and try the demo

Install [Termux from F-Droid](https://f-droid.org/packages/com.termux/) on Android. Use Termux's own home directory, not shared Downloads. Run these commands inside Termux.

```sh
pkg update
pkg install python git
git clone --depth 1 --branch feat/libre3-phone-bridge https://github.com/flamehead300/InsulinAbaccus.git "$HOME/ia-phone"
cd "$HOME/ia-phone"
python bridge/phone.py --demo
```

Open the full private localhost link printed in Termux in Chrome on the same phone. The demo uses port 17842 and shows a synthetic chart, with no login, cloud traffic or saved history. It does not test Abbott access. Press Ctrl+C in Termux to stop it. The install command targets this feature branch. After it is merged into main, use main for a fresh installation.

## 2. Verify sharing first

1. Keep the existing Libre 3 sensor paired to the Abbott app and leave its alarms enabled.
2. In the Abbott app, open Connected Apps or Connections and choose LibreLinkUp. Invite a separate email account you control. Use the US region for this version.
3. In [LibreLinkUp](https://www.freestyle.abbott/en-us/support/faq/apps/connecting-with-a-freestyle-libre-user-using-the-librelinkup-app.html), sign into that dedicated follower account, complete any required terms and accept the invitation. Verify that exactly one person is connected and that the glucose history is yours. Do not use a shared caregiver account.
4. If you have entries in the standalone diary, export a private JSON backup first. Chrome treats a file and a local server as different storage locations.

## 3. Start live history

```sh
cd "$HOME/ia-phone"
python bridge/phone.py
```

Enter the follower email and hidden password at the terminal prompts only. Never paste them into chat, commands or GitHub. The client sends them over HTTPS to the US LibreLinkUp login endpoint. The bridge stores no credential file. It uses an in-memory session until it expires or you exit.

Open the **entire** new link on port 17841 in Chrome. Protect it like a password. The fragment carries the random key and is removed from the address bar on load. Reopen the terminal link after reload. If you stop and restart the server use the newest link. Do not share screenshots of the terminal.

- **Sync** shows last successful upstream check and the newest saved reading's separate timestamp. Match several timestamps and mg/dL readings with the official app. If they disagree, disconnect, stop the process and investigate before using the history. For a login failure, check the official follower app, region, terms and connection count. Stop if access is denied. Do not disable TLS or bypass an access check.
- **Backup** imports your own trusted v12–14 JSON diary. Inspect History for overlapping manual and synced CGM data. The chart prioritizes a fingerstick at identical times. No suggested insulin is imported as an actual injection.
- **Disconnect** pauses the browser only. **Ctrl+C** in Termux stops the server and cloud checks. Restart it after reboot, session expiration or Android closing Termux. For persistent collection, allow Termux background use if appropriate. Android can still suspend or kill it.
- Never forward the port or expose Termux through a tunnel. The HTML binds to no external service in bridge mode. Only the Python client contacts Abbott. Avoid running other local servers on the same port because browser data is origin-scoped.

## Limits and storage

- Only the US region and explicit mg/dL values with UTC factory times are supported. The bridge ignores malformed, ambiguous or future data. Conflicts stop the affected batch. Reads the shared graph every five minutes with backoff. A cloud session failure may require restarting the server. Gaps during outages may not be recoverable. The app checks the local cache about once per visible minute. It does not automatically fill log forms.
- Local GET /api/v1/entries/sgv.json?count=288 requires the per-run bearer key. No write endpoints. The app can fetch up to 2,000 available samples. The server checks Host and Origin, sets no cross-origin grants, and binds to IPv4 loopback only.
- The private Termux database at ~/.insulinabaccus/history.sqlite stores a connection fingerprint and timestamp/value pairs. It prunes data older than seven days on startup and successful writes. The browser keeps its own unencrypted diary until you remove it. Protect your phone and backups. Browser removal does not erase the Termux copy. Stop the server before managing files. Do not switch people in one browser profile.
- The optional remote Nightscout workflow in the downloaded HTML still works separately. The special localhost workflow is restricted to this bundled server and ports.
- The protocol is based on community interoperability reports, including [nightscout-librelink-up](https://github.com/timoschlueter/nightscout-librelink-up). This project is independent of Abbott and Nightscout. This version has not been validated with a live account or physical sensor.

## Offline checks

```sh
python bridge/test_phone.py -v
```

For the browser test, use desktop Python with Playwright and Chromium, then run `TEST_BROWSER=1 python bridge/test_phone.py -v` with ports 17841 and 17842 available. Set CHROME_BIN if using a custom Chromium executable. Tests use synthetic data only.
