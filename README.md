# InsulinAbaccus 14.2

A private, manual glucose and injection diary with optional read-only Libre 3 history. Use the official CGM app for alarms and treatment. This experimental diary does not recommend doses.

- [Android phone setup and demo](bridge/README.md) · Termux hosts the diary. Live history uses a US LibreLinkUp follower account and internet access.
- [Standalone diary](v14/InsulinAbaccus-14.html) · download and open locally for offline logging.
- [Backup, migration, sensors and analysis](v14/README.md) · export a private JSON backup before changing browser origins.

## Upgrade an existing phone installation

Stop the bridge with Ctrl+C. In the original Termux checkout run

```sh
cd "$HOME/ia-phone" &&
git pull --ff-only &&
python bridge/phone.py --demo
```

Open the new private link on the same phone. Demo data is synthetic. For live history follow the phone setup guide. Update Python code and HTML together. The browser storage key, ports and SQLite archive are unchanged. Older v14 synced readings are normalized on load, including during backup import.

The legacy 13.3 HTML remains available for local log export. Remote CGM polling and credential entry were removed from both versions. Previously saved 13.3 settings may remain in old browser storage. Back up logs before clearing old site data.
