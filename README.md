<p align="center">
  <img src="frappe_box_app/public/images/frappe-box-logo.png" alt="Frappe Box" height="72">
</p>

<h1 align="center">Frappe Box</h1>

<p align="center">
  <strong>Provision and manage a Frappe Box device from Desk</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-%3E=_3.14-green.svg" alt="Python >= 3.14">
  <img src="https://img.shields.io/badge/frappe-v16-blue.svg" alt="Frappe v16">
  <a href="https://github.com/iamclintgeorge/box/actions/workflows/ci.yml">
    <img src="https://github.com/iamclintgeorge/box/actions/workflows/ci.yml/badge.svg" alt="CI">
  </a>
  <img src="https://img.shields.io/badge/license-MIT-lightgrey.svg" alt="License: MIT">
</p>

Frappe Box (v0.1) is the Frappe app that runs on a Frappe Box device. It pairs the box with its companion setup flow, marks the box provisioned when the site's setup wizard finishes, and gives the owner a Desk workspace to watch system health, manage Wi-Fi, and turn on remote access.

## Key Features

- **Box Dashboard**: box name, provisioning status, and live CPU temperature, memory, and storage readings that refresh every 5 seconds
- **Box Settings**: box identity (name, serial number, IP address, ready-to-copy SSH command), saved Wi-Fi networks, and remote access
- **Wi-Fi management**: list saved networks, see which one is connected, add a network, or forget one
- **Remote access**: reach the box from anywhere through an encrypted relay. Custom domains are added in Pilot
- **Pairing**: a loopback-only endpoint that records the box identity and issues API credentials for the `Administrator` user
- **Provisioning tracking**: completing the Frappe setup wizard marks the box provisioned and stamps `provisioned_on` exactly once

## Requirements

- Frappe v16 (`>=16.0.0,<17.0.0`)
- Python 3.14+
- Node.js 24 (to build assets)
- For the device features, the Frappe Box OS image, which provides:
  - `/usr/local/bin/frappe-box-wifi-networks` (`list`, `add`, `remove`)
  - `/usr/local/bin/frappe-box-remote-access` (`enable`, `disable`, `status`, `public-key`)
  - passwordless `sudo` for the site user to run both helpers
  - `systemd-networkd` (`networkctl`) for the connected SSID and `/sys/class/thermal` for CPU temperature

On a regular development machine the app installs and the Desk pages load, but the Wi-Fi and remote access sections show a "Couldn't reach the box's … service" message because the helpers above are missing.

## Installation

Install the app on a site with the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/iamclintgeorge/box --branch develop
bench --site <your-site> install-app frappe_box_app
bench build --app frappe_box_app
```

## Usage

Open Desk and pick **Frappe Box** from the apps screen, or go straight to a page:

| Page | Route | Purpose |
|---|---|---|
| Box Dashboard | `/desk/frappe-box/box-dashboard` | Box name, provisioning badge, live system readings |
| Box Settings | `/desk/frappe-box/box-settings` | Box identity, Wi-Fi networks, remote access, a link to Pilot's domain settings |

For a local site such as `site2.localhost`, the dashboard is at <http://site2.localhost:8000/desk/frappe-box/box-dashboard>.

## Configuration

Box state lives in the **Frappe Box Settings** single DocType:

| Field | Set by |
|---|---|
| `box_name`, `serial_number` | `pair` |
| `provisioning_complete`, `provisioned_on` | Setup wizard completion (`setup_wizard_success` hook) |
| `relay_token`, `relay_subdomain`, `relay_tunnel_address`, `relay_address`, `relay_public_key`, `relay_endpoint` | First remote access enable (relay registration) |

Remote access needs the relay URL in `site_config.json`:

```bash
bench --site <your-site> set-config frappe_box_relay_url https://relay.example.com
```

The app calls `POST {frappe_box_relay_url}/register` to register the box's WireGuard public key. Registration is stored and reused, so turning remote access off and on again does not re-register.

Turning remote access on also hands the relay URL and the box's relay token to the box image (`frappe-box-remote-access enable`), for Pilot's domain provider (`bench-domain-provider`).

### Custom domains

The app does not manage custom domains. Pilot does, as on Frappe Cloud:

1. Add the domain in Pilot: Site → Settings → Domains (`remote_access_status` returns the link as `domains_url`).
2. Pilot shows the DNS records from the relay: a CNAME to the box's relay subdomain (or an A record to the relay for an apex domain), plus a TXT record at `_frappe-box.<domain>` that proves the domain is meant for this box.
3. Once DNS is set, Pilot registers the domain with the relay, which checks the records and routes the domain to the box.
4. TLS passes through the relay. The box holds the certificate, which Pilot issues with Let's Encrypt.

## API

All methods live in `frappe_box_app.api` and are called as `/api/method/frappe_box_app.api.<name>`.

| Method | Access | Purpose |
|---|---|---|
| `ping` | Guest, `GET` | Health check with `box_name` and `provisioning_complete` |
| `pair` | Guest, `POST` | Verify the `Administrator` password, store `box_name` and `serial_number`, return `api_key` and `api_secret` |
| `box_info` | Logged in | Box identity, provisioning state, `provisioned_on`, and IP address |
| `system_stats` | Logged in | CPU temperature, memory, and storage usage |
| `list_wifi_networks` | Logged in | Saved networks and the connected SSID |
| `add_wifi_network` | Logged in | Save a network (`ssid`, `password`) |
| `remove_wifi_network` | Logged in | Forget a network (`ssid`) |
| `remote_access_status` | Logged in | Tunnel state, relay subdomain, and `domains_url` (Pilot's domain settings for the site) |
| `set_remote_access_enabled` | Logged in | Turn the relay tunnel on or off (`enabled`) |

`pair` has no session to rely on, so the box's nginx is expected to allow it only from loopback. Pairing is idempotent: calling it again returns the existing API key and secret instead of rotating them.

## Project Layout

```text
frappe_box_app/
├── api.py                  # Whitelisted endpoints (thin)
├── api_keys.py             # Idempotent API key/secret issuing
├── box_cli.py              # sudo wrapper for device helpers
├── box_identity.py         # Stores box name and serial number
├── box_info.py             # IP address lookup
├── relay_client.py         # HTTP client for the remote access relay
├── remote_access.py        # Tunnel enable/disable/status
├── setup.py                # setup_wizard_success hook
├── system_stats.py         # CPU temperature, memory, storage
├── wifi_networks.py        # Saved networks and connected SSID
├── frappe_box/
│   ├── doctype/frappe_box_settings/
│   ├── page/box_dashboard/
│   ├── page/box_settings/
│   └── sidebar/frappe_box/
├── public/css/box_pages.bundle.css
└── tests/
```

## Development

<details>
<summary>Development setup and checks</summary>

Enable pre-commit for formatting and linting (ruff, eslint, prettier, and standard file checks):

```bash
cd apps/frappe_box_app
pre-commit install
```

Run the tests on a site with tests enabled:

```bash
bench --site <your-site> set-config allow_tests true
bench --site <your-site> run-tests --app frappe_box_app
```

Tests mock the device helpers and the relay, so they run on any machine.

</details>

## CI

- **CI** (`.github/workflows/ci.yml`): installs the app on a fresh bench with MariaDB 11.8 and Redis, then runs the unit tests on pushes to `develop` and on pull requests.
- **Linters** (`.github/workflows/linter.yml`): runs pre-commit and [Frappe Semgrep Rules](https://github.com/frappe/semgrep-rules) on pull requests, and [pip-audit](https://pypi.org/project/pip-audit/) for vulnerable dependencies.

## License

MIT. See [license.txt](license.txt).
