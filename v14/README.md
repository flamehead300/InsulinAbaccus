# InsulinAbaccus v14

Download **InsulinAbaccus-14.html** from this folder, then open the downloaded file in a browser. The GitHub file preview does not run the application. No build, account or CDN is required. The manual diary works offline. This is an experimental diary with no dose calculator, insulin-on-board estimate, live prediction, alarm service or automated delivery. Use the original CGM and your care plan for treatment decisions.

## Moving data

1. Keep the old file. Export JSON from InsulinTrack 12/13 or CSV from InsulinAbaccus 13.3 or InsulinTrack 11.1.
2. Open Backup in v14 and choose that file. Confirm the count and check History. All old CSV dose suggestions are excluded, including overrides that the old format cannot distinguish. No legacy profile settings or credentials transfer. Only import your own trusted backups.
3. Use JSON for future backups. CSV is for review. Browser storage is local, unencrypted, origin-dependent and limited. Clearing storage or moving files can lose access. Save regular private copies. Use one tab. Avoid mixing multiple people's data.

## Sync

Use your own HTTPS Nightscout origin and a dedicated read-only token in Sync. The app only sends GET requests to /api/v1/entries/sgv.json with count and optional token. Nightscout servers and proxies may log token-bearing URLs. Never enter a master secret. No token is written to the diary or exports. Disconnect or reload to clear the app's in-memory connection. Browser password managers are separate.

The uploader must already be sending mg/dL SGV records. File previews and CORS may prevent connections. Use a trusted HTTPS origin permitted by your server if necessary. Do not make a private site public to enable sync. Connect imports up to 1,000 recent samples. Further visible-tab refreshes request 288 every 5 minutes. Longer offline gaps may remain. Timestamps must be valid, neither future nor older than 90 days for new syncs. SGV must be an integer from 20 to 600. Conflicting samples at one timestamp do not overwrite stored values. Readings older than 15 minutes are flagged stale. Reconnect after reloading. No background service or direct Libre integration.

## Capture and review

- Log each injection separately, only after taking it. The time defaults to now. Use the time control for past events. Confirm the actual insulin type, units and timestamp. A glucose entry alone never adds insulin.
- Sensors needs a visible tab and supported permissions. Review and save summaries explicitly. Motion counts sampled seconds with at least 5 events and at least 20% above a 1 m/s² threshold. Movement includes handling and vehicles. Bluetooth uses the standard heart rate service. Camera estimates use only local frames and are unvalidated.
- History preserves individual timestamps, meal and injection markers, and gaps. Matching prioritizes fingerstick over CGM for the chart line. Accuracy scoring uses CGM alone.
- Review compares two-hour changes following activity or motion. Pearson correlation needs five varied paired motion sessions. Response analysis groups four-hour changes by recorded correction size and recent activity. It excludes nearby logged food and overlapping rapid insulin. Missing events can invalidate conclusions. No personal dosing factor is inferred.
- Historical scoring compares a slope baseline, a fixed resting v13.3 model and carry-forward at 30, 60 and 120 minutes. Model inputs omit meals and injection history. These are retrospective comparisons, not prospective validation. The separate interactive lab uses fictional fixtures only.

## Source and checks

Adapted from InsulinAbaccus c44c2f7 and the InsulinTrack v13 sensor diary. The earlier v13.3 release remains intact. Install Python Playwright and Chromium and run the checks from this folder.

```sh
python -m pip install playwright
python -m playwright install chromium
python check_v14.py
python check_sensors.py
```

Set CHROME_BIN to a compatible local Chromium executable if needed. Tests use isolated browser storage, mock Nightscout, synthetic data and simulated sensor inputs. Real devices, real servers, clinical accuracy and treatment safety are outside these checks.
