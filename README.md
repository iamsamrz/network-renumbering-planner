# Network Renumbering Planner

[![Tests](https://github.com/iamsamrz/network-renumbering-planner/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/iamsamrz/network-renumbering-planner/actions/workflows/tests.yml) [![Latest release](https://img.shields.io/github/v/release/iamsamrz/network-renumbering-planner?label=release)](https://github.com/iamsamrz/network-renumbering-planner/releases/latest) [![MIT license](https://img.shields.io/github/license/iamsamrz/network-renumbering-planner)](LICENSE) [![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB)](#quick-start) [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fiamsamrz%2Fnetwork-renumbering-planner%2Frefs%2Fheads%2Fcoverage-badge%2Fcoverage-badge.json)](https://github.com/iamsamrz/network-renumbering-planner/actions/workflows/tests.yml)

Generate a reviewable IPv4 migration map from current assignments and proposed subnets. The planner preserves each address's offset from the old subnet's network address. It writes CSV to standard output and makes no network changes.

See [CONTRIBUTING.md](CONTRIBUTING.md) for local tests, coverage, and pull request requirements.

## Quick start

Requires Python 3.9 or later. No third-party dependencies.

```sh
python3 planner.py examples/sites.csv examples/assignments.csv > renumbering-map.csv
```

The fictional two-site sample deliberately proposes overlapping destination ranges so you can see a collision. The command still writes the complete map and exits with status 1 because some rows require review.

| Device | Old IP | New IP candidate | Result |
| --- | --- | --- | --- |
| east-access-01 | 192.0.2.20 | 198.51.100.20 | Ready |
| east-core-01 | 192.0.2.12 | 198.51.100.12 | Collision with west-core-01 |
| east-gateway | 192.0.2.1 | 198.51.100.1 | Explicitly reserved |
| east-sensor | 192.0.2.63 | 198.51.100.63 | Destination broadcast address |
| east-camera | 192.0.2.80 | | Host offset does not fit in the new /26 |
| west-core-01 | 203.0.113.12 | 198.51.100.12 | Collision with east-core-01 |
| west-access-01 | 203.0.113.30 | 198.51.100.30 | Ready |

Only rows with status `ready` are free of the checks this CLI performs. A blocked row can still show its proposed address for review.

## Input CSVs

- **Sites** requires `site,old_subnet,new_subnet,reserved_ips`. Use one row per site with network-aligned IPv4 CIDRs. Leave `reserved_ips` empty or use a semicolon-separated list of IPv4 addresses in that site's destination subnet.
- **Assignments** requires `site,device,old_ip`. Use one row per address and a site present in the sites CSV.
- Use UTF-8 and a comma delimiter. Headers can be in any order. Input whitespace around fields is trimmed.

The output contains `site,device,old_ip,new_ip,status,issues`. Duplicate proposed addresses are flagged across all submitted sites. Run distinct address spaces, such as separate VRFs with intentional address reuse, separately. The planner checks the submitted assignments and reservations. Include any existing destination addresses you need to keep in the relevant site's `reserved_ips`.

The planner flags old IPs outside their source subnet, reserved source network and broadcast addresses, offsets outside the destination subnet, reserved destination addresses, and collisions. Both addresses in a /31 and the single address in a /32 can be used unless explicitly reserved. It leaves out-of-range assignments for manual review.

## Exit codes

- **0** Every row is ready.
- **1** The map was written and at least one row is blocked.
- **2** Input could not be parsed or the site configuration is invalid. Details go to standard error.

## Tests

```sh
python3 -m unittest discover -s tests -v
```
