# PowerShades UDP protocol reference

This is a reference for the UDP protocol `pyowershades` speaks to PowerShades PoE shades and RF gateways. It exists so contributors can see the full picture of what the protocol supports, not just what this library currently implements, and to give anyone reverse-engineering compatibility (or writing a new client) a single place to check field layouts before capturing packets themselves.

## Provenance and scope

This isn't guesswork. It comes from four sources, cross-checked against each other:

1. **Live packet captures and interoperability testing** against real PowerShades hardware, done by this project's maintainer.
2. **PowerShades Config.NET**, the vendor's own official Windows configuration app, decompiled for research purposes to confirm field names and to find protocol surface this library didn't implement yet.
3. **`PowershadesCommon.dll`**, the shared library the app itself depends on, also decompiled — this is what actually defines each message's wire layout (field types, order, and packing), as opposed to just how the app happens to use them.
4. **[`developer-powershades/savant-powershades-profile`](https://github.com/developer-powershades/savant-powershades-profile)**, the vendor's own published driver for the Savant home-automation platform, which contains working reference code for the same protocol.

Struct layouts sourced from #3 have been cross-validated against real capture data (see the Debug/Extended Status and Get Device ID rows below) — every byte decoded to a self-consistent, physically sensible picture (battery voltage, position, hall-sensor counts, active firmware bank), which is the strongest confirmation this document has for anything.

The library only ever *sends and parses this protocol locally on your own network to control devices you own* — this project has no affiliation with PowerShades. The one exception worth calling out: Cloud Update Check/Trigger (`0x44`) is still sent locally like everything else here, but it asks the *device itself* to reach out to PowerShades' own cloud dashboard on your behalf (to check for or install newer firmware) - `pyowershades` never talks to that cloud directly, but the command it sends does cause the device to. Documenting the full command set (including commands this library doesn't use) is standard practice for interoperability libraries in this space; see projects like `python-kasa`, `pychromecast`, or any Home Assistant custom component for similar vendor-protocol references.

**A safety note on the commands below marked "destructive" or "admin-gated":** these exist in the vendor's own app and are being documented for completeness and transparency, not encouragement to use them. Some of them (factory reset, serial number rewrite, firmware image revert) can put real hardware into a bad state. `pyowershades` does not implement or expose any of them today, and there's no plan to add them to the Home Assistant integration.

## Packet format

All packets are a single UDP datagram to/from port 42, little-endian:

| Bytes | Field | Notes |
| --- | --- | --- |
| 0–1 | Length | length of `Op` + `Sequence` + `Channel` + `Reserved` + payload |
| 2–3 | CRC16 (XMODEM) | covers the same range as Length |
| 4 | Op | command/opcode, see table below |
| 5 | Sequence | rolling counter, wraps before 255 |
| 6 | Channel | device index — which paired shade on an RF gateway a command targets; `0` for PoE shades and gateway-wide commands |
| 7 | `UseChannelMask` | confirmed named field (not just reserved padding); presumably turns `Channel` into a channel-bitmask for RF-gateway group-broadcast commands. Currently always sent as `0` — worth revisiting for RF hub support |
| 8+ | Payload | shape depends on `Op`, see per-command notes |

Replies use the same envelope, echoed back with data appended after the header.

## Device models

The model byte in a Get Serial Number reply has exactly two real values (confirmed against both official sources — there's no third, "Wi-Fi," model despite that claim circulating in some secondhand PowerShades documentation):

| Value | Model |
| --- | --- |
| `1` | PoE Shade |
| `100` | RF Gateway |

## Command reference

"Implemented" means `pyowershades` builds/parses this command today. "Implemented (raw)" means it can send the command and/or return the reply's raw bytes, but doesn't parse a typed result yet — usually because the exact field layout lives in a shared library that wasn't available to decompile, so it needs verifying against a real device first. "Candidate" means it's real, confirmed protocol surface that isn't wired up yet but could become a future feature. "Destructive/admin-gated" is called out separately below the table.

| Op (hex / dec) | Name | Status | Notes |
| --- | --- | --- | --- |
| `0x00` / 0 | Get Serial Number | Implemented | returns model, serial, direction, DHCP flag, and a trailing `server_hostname` field - the DNS hostname the device resolves for its own outbound "server" connections (see the Set Server Hostname / `0x0B` note below). Confirmed against a real capture (2026-09-14) that returned a live, non-empty value: `dashboard.powershades.com`, PowerShades' actual cloud dashboard domain |
| `0x01` / 1 | Set Limit | Implemented | sets the upper or lower travel limit to the current position |
| `0x03` / 3 | Jog Up | Implemented | |
| `0x04` / 4 | Jog Down | Implemented | |
| `0x05` / 5 | Jog Stop | Implemented | |
| `0x06` / 6 | Pair Device | Candidate | RF only |
| `0x07` / 7 | Unpair Device | Candidate | RF only; not wired to a visible button in the vendor app, may be legacy |
| `0x08` / 8 | Indicate / Beep | Implemented | |
| `0x0B` / 11 | Set Server Hostname | Implemented | confirmed from the vendor app's own field label ("DNS Hostname") and its confirmation dialog ("You are about to set the device DNS HostName to: ... Are you sure?") to configure a DNS hostname the device itself resolves for its own outbound connections - not a self-advertised name for others to discover it by (no mDNS/Bonjour/Zeroconf/DNS-SD evidence exists anywhere in the decompiled source). This is unauthenticated like every other command here, so anyone on the LAN could redirect it; Get Serial Number's `server_hostname` field (see above) reads back the configured value. Payload is 120 bytes, ASCII, null-padded, no leading flag byte - confirmed from `UdpPayload`'s actual 120-byte fixed buffer size; the vendor app's own handler copies 122 bytes into that same 120-byte buffer (an off-by-2 overflow bug, not a real 122-byte wire format) which `build_set_server_hostname_payload` deliberately does not reproduce. Like Cloud Update's trigger, the vendor app doesn't read a reply after sending this, but a real Gen 1 shade does send the normal generic ack (see Known gaps below for what was tested). The device looks the value up through its normal DNS server even when it's an IP address or a `.local` name, so only a name your DNS server can answer works (see [KNOWN_BEHAVIORS.md](KNOWN_BEHAVIORS.md)) |
| `0x0C` / 12 | Set IP Settings | Candidate | DHCP vs. static, IP/subnet/gateway |
| `0x0E` / 14 | Set Serial Number | Destructive/admin-gated | overwrites the device's own identity |
| `0x13` / 19 | IP Whitelisting | Candidate | get/set up to 4 allowed controller IPv4 addresses plus an enable flag; separate access-control feature from Set IP Settings |
| `0x16` / 22 | RF Program Button | Candidate | RF only, simulates the physical remote's pairing button |
| `0x18` / 24 | Reboot | Implemented | On a Gen 1 shade (2026-11-27, once) the device rebooted but no ack arrived before the timeout, so a caller waiting for one will report a failure even though the reboot happened |
| `0x1A` / 26 | Set Position | Implemented | move to a 0–100% target; also has an RF-gateway group-broadcast form addressing multiple paired channels at once |
| `0x1D` / 29 | Get Status | Implemented | position, moving state, and voltage (about 12.2-12.4 V on the PoE shades checked, which doesn't prove a shade has a battery, see [KNOWN_BEHAVIORS.md](KNOWN_BEHAVIORS.md#battery-in-poe-shades-confirmed-on-15-gen-1-shades)); several fields the vendor's own source marks reserved/future (memory, time, cycles, stalls, temperature) aren't populated on current firmware |
| `0x1E` / 30 | Clear Limits | Implemented | |
| `0x1F` / 31 | Save Limits | Implemented | |
| `0x21` / 33 | RF Link Feedback (pair, 2-way ack) | Candidate | RF only; distinct from Pair Device — the RF pairing state machine isn't fully mapped out yet |
| `0x23` / 35 | Step Up | Implemented | |
| `0x24` / 36 | Step Down | Implemented | |
| `0x25` / 37 | Reverse Direction | Candidate | side effect: clears travel limits when sent |
| `0x26` / 38 | Debug/Extended Status | Implemented | full struct confirmed from `PowershadesCommon.dll` and validated against a real capture — hall-sensor counts, both end stops, motor RPM/duty-cycle, a watchdog field the vendor source calls a trip count (it reads exactly 175 on all 15 shades checked on 2026-12-29, the same as a September capture, so it looks like a fixed value rather than a real count), PoE/dry-contact/LED status booleans, and a decoded error list (comma-separated `PoEErrorCode` values, see `POE_ERROR_CODES`) |
| `0x27` / 39 | PoE Motor Parameters (get/set) | Implemented (Gen 1 set only) | 46-byte struct, admin-gated — see below. Get (empty payload) works the same on both generations. **Set behaves completely differently by hardware generation** (confirmed byte-for-byte from `frmMain.cs`'s `SetPoeParametersCommand`): the vendor app's Gen 1 path sends a fixed template, hardcoding every field except `MotorPowerUP`/`MotorPowerDOWN` (`SpeedControlEnable=0`, `DesiredRpmUP/DOWN=75`, `MotorPowerUpDECEL/DownDECEL=50`, `SoftStopEnable=0`, etc.); Gen 2 preserves the currently-read struct and only overwrites `MotorPowerUP`/`DOWN`, scaled ×10. The Gen 1 firmware stores every field it's sent, so the template overwrites the shade's installed config: on real hardware (2026-10-28) a shade sent the template held `MotorPowerUpDECEL/DownDECEL=50` where 14 untouched shades held 100, which made it crawl through the last stretch past `SlowDownTargetInput` (99). `build_set_motor_speed_payload_gen1` therefore takes the shade's current config from a Get and writes it back with only the speed fields changed, like the Gen 2 path. Gen 2's ×10 scaling is unverified against real hardware, so it isn't implemented rather than guessed at |
| `0x28` / 40 | Broadcast Status Request | Candidate | status query sent to the broadcast address rather than a specific device |
| `0x2A` / 42 | RF Unlink Feedback | Candidate | RF only, disables 2-way ack; distinct from Unpair Device |
| `0x2D` / 45 | Set System Clock | Candidate | timezone offset, DST flag, and a Unix timestamp — the device keeps its own clock |
| `0x2E` / 46 | Get Device ID | Implemented | full struct confirmed from `PowershadesCommon.dll` and validated against a real capture — two firmware bank revisions plus a status bitmask saying which is active, a model-version byte (reads `0` on the tested PoE shade - confirmed by the shade's owner to be Gen 1 PoE hardware, so `0 = Gen 1` is a real data point; `2 = Gen 2` is still unverified against an actual Gen 2 unit), DHCP/IP/hostname fields (the hostname read back empty on all 15 of the maintainer's Gen 1 shades in November 2026, while Get Serial Number's `server_hostname` returned `dashboard.powershades.com` for the same shades, so read the hostname from Get Serial Number), and two fields (`serial_raw`, `end_stop_raw`) whose exact purpose is still unconfirmed (both read as zero on real hardware) |
| `0x2F` / 47 | PoE Cycle Test | Candidate | repeatedly runs the shade for a set dwell period and cycle count; a manufacturing/QA burn-in feature, not part of normal operation |
| `0x30` / 48 | Firmware Update | Destructive/admin-gated | flashes new firmware over UDP in 64-byte chunks with an address/ack handshake; a botched transfer can require vendor support to recover |
| `0x34` / 52 | Get/Set Shade Name (PoE) | Implemented | |
| `0x35` / 53 | Feature Disables | Implemented (TCP/cloud bit only) | bitfield: PCB button, PCB "special" behavior, dry-contact input, dry-contact "special" behavior, TCP/cloud connectivity, and PCB-button-triggered IP change can each be independently disabled. Get (empty payload) and Set (1-byte payload) share the same reply shape - confirmed from `frmMain.cs`'s separate Get/Set button handlers (`Len=0` vs a full payload) and its receive-side decode of the reply into the same bit layout. `parse_disables_reply`/`build_set_disables_payload` only expose the TCP/cloud bit (bit 6) so far - the set builder requires the caller pass in the just-read current byte, so it only flips that one bit and can't silently clear whichever other bits the device already has set |
| `0x36` / 54 | Auto-Set Limits | Candidate | computes travel limits from a target height in inches |
| `0x3A` / 58 | Get Device Name (generic/gateway) | Implemented | |
| `0x3B` / 59 | Set Device Name | Candidate | |
| `0x3C` / 60 | Admin Access | Destructive/admin-gated | privileged-access handshake required before other admin-gated commands are accepted — see below |
| `0x3D` / 61 | Revert to Alternate Firmware Image | Destructive/admin-gated | the vendor app itself shows a warning dialog before sending this |
| `0x3E` / 62 | Add Remote | Candidate | RF only, not wired to a visible button in the vendor app, possibly legacy |
| `0x40` / 64 | JSON Test Message | Implemented (raw send) | an alternate JSON envelope over the same UDP port; `pyowershades` can frame and send an arbitrary payload in the wire format the vendor app uses, but the JSON schema the firmware actually accepts is undocumented anywhere, so this is a raw exploration tool rather than a defined feature |
| `0x41` / 65 | Factory Reset | Destructive/admin-gated | |
| `0x44` / 68 | Cloud Update Check/Trigger | Implemented | payload flag 1 = check for a newer version (device replies with a result field after querying its cloud dashboard), 2 = trigger an install; the device does its own fetch, so this fits the same "device-initiated update" pattern used by many local-first integrations (WLED, Reolink) — not gated behind Admin Access. The reply's `Result` field is confirmed from `PowershadesCommon.dll`'s `UdpGenericResponse` as a plain 4-byte unsigned int, and the vendor app's own "Check Latest From Server" button shows it, unmodified, in a dialog titled "Latest Firmware on Server" - evidence it's a firmware build/revision number, in the same raw-integer style Get Device ID's `low_rev`/`high_rev` already use for the installed firmware. Whether it's on the *same numeric scale* as those (and therefore directly comparable) is not confirmed - the vendor app never compares the two anywhere. The trigger (flag 2) request itself is confirmed from the vendor app's own button handler, but that handler doesn't wait for or read a reply, so what (if anything) comes back for a trigger isn't confirmed |
| `0x83` / 131 | Raw Test Command | Candidate | generic debug/test op with an arbitrary payload |

## Admin access and the factory key

Several commands above — most notably PoE Motor Parameters (speed/motor tuning) — are rejected unless an Admin Access (`0x3C`) command was sent to the device immediately beforehand, unlocking a privileged window for the commands that follow. The vendor's own app sends these as a fixed pair every time (admin-access command, then the actual privileged command), never separately.

The key the vendor's app sends is a fixed numeric constant baked into every published copy of the software: `179097173`. This isn't real authentication — it's identical for every device and every install of the app, and it also happens to be the same mechanism gating the app's own local "Advanced" settings panel (itself protected by a plain hardcoded password, not tied to your device at all). It reads as a dealer/installer footgun-prevention gate rather than a security boundary, so replicating it here for interoperability is reasonable — the same reasoning that applies to every other command in this reference.

If `pyowershades` ever implements a command that needs this, it should send both operations as a single atomic call (e.g. one `async_set_motor_speed()` helper) rather than exposing the admin-access step separately, so callers can't forget it and have the device silently ignore their command.

## Known gaps and uncertainties

- The RF pairing model (Pair Device, RF Link Feedback, RF Unlink Feedback, Unpair Device, Add Remote) is not fully disambiguated — some of these may be legacy paths not reachable from the current app UI. This needs real RF hardware to verify.
- The Get Serial Number reply's IP/Subnet/Gateway/ServerHostname fields sit 4 bytes later than an earlier version of this doc claimed - a real capture (2026-09-14) revealed an unconfirmed 4-byte field between DhcpEnabled and IP that isn't accounted for anywhere in the vendor's own source (which itself contains a comment questioning whether its own documentation matches its sample data). Only `server_hostname` is actually parsed by `parse_serial_reply` today; IP/Subnet/Gateway's exact field boundaries are now correctly positioned in the docstring but still unexposed as parsed fields, since nothing in this library needs them yet.
- Fields in the Get Status reply marked reserved/future by the vendor (memory, time, cycle count, stall count, temperature) should not be assumed populated on real firmware without checking first.
- `DeviceIdReply`'s `serial_raw` and `end_stop_raw` fields have confirmed types/sizes but unconfirmed meaning — read as zero on the one real device tested so far.
- `DebugInfoReply`'s `error_list` **is now decoded** (as of `parse_error_list`): the field is ASCII text, not a raw byte array — a comma-separated list of decimal `PoEErrorCode` values (e.g. `"9,21,33,"`), null-padded to 50 bytes. Confirmed by reading `PowershadesConfig.NET/frmTest.cs`'s own decoding of this field, which matches the 33-member `PoEErrorCode` enum in `PowershadesCommon/PoEErrorCode.cs` (`POE_ERROR_CODES` in `const.py`). Only ever observed empty (no logged errors) on real hardware so far, so the non-empty parsing path is unverified against a real device, only against the vendor's own decoding logic.
- Anything on this page not already implemented in `pyowershades` should be verified against a real packet capture before being relied on in code — decompiled/vendor-driver behavior and live wire behavior aren't guaranteed to be identical across firmware versions. Debug/Extended Status and Get Device ID are the two exceptions with real-hardware validation behind them; everything else marked "Candidate" or "Implemented (raw send)" is not yet verified this way. Feature Disables' Get direction (empty payload) is confirmed against real PoE hardware (2026-09-13, returned a sane byte), and so is the Set direction on Gen 1 (2026-10-12, with bit 0 as the write flag). Setting bit 6 caused a dropout loop on Gen 1; see [KNOWN_BEHAVIORS.md](KNOWN_BEHAVIORS.md) before using it.
- PoE Motor Parameters' Get direction (`parse_motor_parameters_reply`) is now confirmed against two independent real captures (2026-09-13/14, Gen 1 hardware) and matches the device's actual configured speed end-to-end through the HA integration. This caught a genuine parser bug along the way: the real reply has a 1-byte leading flag before the 19-field struct (observed as `0x00` on a Get) that an earlier version of the parser didn't skip, silently shifting every field by one byte. The Gen 1 Set template (`build_set_motor_speed_payload_gen1`) is still decompile-only, unverified against an actual speed change on real hardware.
- Cloud Update Check/Trigger's (`0x44`) check direction (`parse_cloud_update_reply`) is decompile-only so far - no real Gen 1 shade has replied to it yet, even after 30 seconds (see [KNOWN_BEHAVIORS.md](KNOWN_BEHAVIORS.md)). Even once it is, whether `Result` is on the same numeric scale as Get Device ID's `low_rev`/`high_rev` (and therefore meaningfully comparable as "is an update available") is a separate, harder question the vendor app itself never answers - it only ever displays the raw value to a human, never compares it to anything. The trigger direction is effectively unverifiable from a decompile alone, since the vendor app's own handler doesn't read a reply either.
- Set Server Hostname (`0x0B`) was verified on a Gen 1 shade on 2026-11-27: three writes (an mDNS `.local` name, a LAN IP, then `dashboard.powershades.com` again) built with `build_set_server_hostname_payload` were each acked and read back correctly through Get Serial Number's `server_hostname`. Within seconds of each write the shade dropped its cloud connection and looked up the new value. Not yet tested on Gen 2.
