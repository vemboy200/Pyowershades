# Known behaviors and limitations

This is different from [PROTOCOL.md](PROTOCOL.md), which documents the protocol's structure (opcodes, struct layouts, field meanings) from decompiled vendor source and packet captures. This file instead tracks empirically observed real-world *behaviors* - things a shade actually does on a live network - that don't yet have a confirmed root cause, so anyone debugging similar symptoms doesn't have to rediscover them from scratch.

## Green LED activity: overlapping, with occasional all-shades-at-once events (unconfirmed cause)

First observed 2026-09-13 on the maintainer's own installation (15 PoE shades, tracked via Home Assistant's Logbook): the green status LED (`io_green_led` in Debug Info, exposed as the `led_color` sensor) doesn't stay idle - it lights up for roughly 110 seconds at a time, then goes dark, on shades all around the house (bedroom, game room, kitchen, office, etc.).

**Correction - it is not one shade at a time.** The first observation suggested only one shade's LED was ever lit at once, rotating around the house. A week of history for a Home Assistant template sensor counting how many of the 15 shades have their green LED lit (2026-09-17 to 2026-09-24) disproves that: overlaps of 2-7 shades are common.

**Coordination is confirmed, though.** In that same week, all 15 green LEDs lit at the same time on five separate occasions (around Sep 17, Sep 18, Sep 21, and twice on Sep 24). Fifteen independent per-device timers wouldn't line up exactly like that, so something is triggering every shade at once. The timing of these all-at-once events looks sporadic - no fixed interval or time of day is apparent yet.

**Leading hypothesis:** each PoE shade also maintains a separate TCP connection to PowerShades' cloud dashboard (distinct from the local UDP protocol this library implements - see the Cloud sync note in PROTOCOL.md's command reference for `0x44`). A server-side event that reaches every shade on an account at once (a dashboard sync, a broadcast command, a reconnect after a server restart) would explain the all-at-once events, with the smaller overlaps being each shade's own routine check-ins. The earlier theory that check-ins were deliberately staggered one shade at a time no longer fits.

**Two confounding facts, both true at once for the observing installation, so this can't yet be attributed to one or the other:**

1. All shades are registered to the same PowerShades cloud/dashboard account.
2. All shades are on the same LAN/subnet.

Because both are simultaneously true, this observation alone can't distinguish "the PowerShades cloud service triggers every shade on an account" from "something on the shared LAN triggers them" (a local broadcast/discovery mechanism, switch-level behavior, or something else entirely). Confirming the real cause needs either a packet capture during an all-at-once event (watching for outbound TCP traffic to an external host), or a comparison case where shades share an account but not a LAN (or vice versa) - neither of which the maintainer currently has a way to test.

**Update, November 2026: the 2-minute light is a new cloud connection.** With a logging relay standing in for PowerShades' server (see [The cloud connection](#the-cloud-connection-tcp-port-60) below), every 2-minute green window on the relayed shades started a few seconds after the shade opened a new TCP connection to it. Data flowing over an already-open connection never lit it: one shade's 18-hour session carried about 2,300 server messages with no LED activity. Failed connection attempts show as short 10-20 second green blips instead. This still doesn't explain the all-at-once events, though a server-side restart that drops every shade's connection at once would fit. Not every flash is a cloud connection either: one shade also flashed twice in a day with no connection and no DNS lookup, cause unknown.

**Update, December 2026: the blink codes are documented.** PowerShades' LED guide for firmware 100 and newer lists the green LED (DHCP) as 1 blink = no network link, 2 = link down, 3 = getting a DHCP address, 4 = trying to connect to PowerShades' cloud server, and solid = connected (the red LED has the same codes for a static IP, without 3). Alternating green and red is an error: 2 = low battery, 3 = overcurrent, 4 = stall. The guide also says the green LED blinks fast 3 times at power-on. This matches what was seen: while the stand-in server was down after a power outage, two Gen 1 shades (firmware 109) blinked green 4 times in a loop, which Home Assistant's 10-second LED poll only recorded as the short blips above. "Solid" doesn't last, though: on these shades it stays on for about 2 minutes after each new connection, then goes off. The README's [What the shade's LEDs mean](https://github.com/vemboy200/hass-powershades#what-the-shades-leds-mean) section has the full table.

**Update, December 2026: dropping every connection at once does light every LED at once.** Restarting the local stand-in server on 2026-12-06 dropped the open connections of the three shades on it. All three reconnected within 8 seconds, and their green LEDs came on together for the usual 2 minutes. That's the same pattern as the all-at-once events above, so a restart on PowerShades' side fits them well. It's still unconfirmed for the real cloud, since nobody has caught one of those events in a packet capture. A reconnect like this doesn't move the shade's daily check-in: after a stand-in restart on 2026-12-04, one shade reconnected and then still did its normal check-in 17 minutes later.

## Brief "Unavailable" transitions end exactly when the green LED lights up (cause unconfirmed)

Local UDP polls intermittently time out, which shows up in Home Assistant as a shade going `unavailable` for anywhere from about 10 seconds to a couple of minutes before recovering on its own.

In 24 hours of history from the maintainer's installation (2026-09-23 to 2026-09-24), all 12 of these unavailable blips, spread across 11 different shades and lasting 10 to 156 seconds, ended at the exact moment that same shade's green LED lit up (often a short 10-60 second green blip, then a normal ~110-120 second window right after). So the shade stops answering local UDP just *before* its green LED activity, then comes back as the LED turns on - not during the LED window, as first assumed.

It doesn't happen every time: the same day had 81 green LED windows in total, and only 12 were preceded by an unavailable blip. Whatever the shade is doing right before its green LED lights up (most likely the same cloud connection activity described above) seems to sometimes block it from answering local polls for long enough to miss one or more.

**Update, November 2026:** relay logs show the daily blip is the shade reconnecting its cloud session (see below). The shade stops answering local UDP for about 10-30 seconds while it does.

**Update, December 2026: the shade most likely restarts, and the cloud reconnect follows from that.** Ten days of data from the PoE switch the 15 shades are plugged into (2026-12-19 to 2026-12-29, read every 30 seconds) shows more than a cloud reconnect:

- The switch port's network link went down 11 times, every time at that shade's daily dropout.
- The PoE power the shade draws fell from about 1 W to 0-0.3 W 14 times, also every time at that shade's daily dropout. The switch reported it was still delivering PoE throughout. With a reading only every 30 seconds, most dropouts fall between two readings, so these counts are a minimum.
- The shade opens its new cloud connection without closing the old one first (see [The cloud connection](#the-cloud-connection-tcp-port-60)), which is what a device that lost its connection state would do.

A restart of the whole controller explains all three, but no uptime reading confirms it. A reset of only the network side isn't ruled out, and neither is why it happens about every 24 hours. It isn't caused by the switch cutting power: Gen 1 shades keep running when PoE is cut (see [Battery in PoE shades](#battery-in-poe-shades-confirmed-on-15-gen-1-shades)). One shade was also left without PoE for 37 hours, and it skipped both daily dropouts that fell in that time. The likely reason is that the firmware holds off its daily restart while on battery: when another shade was told to reboot without PoE, it stayed off the network until PoE came back (see the same section). That's a strong guess, not confirmed.

## Motor RPM moves in steps of about 3.3 (seen on one Gen 1 shade)

`velocity_rpm` in Get Debug Info isn't exact to 1 RPM. Every value seen on one Gen 1 shade over three days of moves was 0, 3, 16, 20, 23, 30, 33 or 36, which are all multiples of 3⅓ with the decimals dropped. So a reading that jumps between 33 and 36 is probably a steady speed somewhere in between, and a real change smaller than about 3 RPM may not show up. To compare speeds, time the whole move instead. The cause is probably how the shade counts motor pulses over a short time, but that's a guess.

## Battery in PoE shades (confirmed on 15 Gen 1 shades)

**Confirmed on all 15 Gen 1 shades on one installation by cutting PoE.** Gen 2 is untested.

PowerShades' [2026 motor spec sheet](https://static1.squarespace.com/static/6408dfef2503a11907728666/t/699876757e562565734b5b21/1771599477848/motor-specs-2026.pdf) doesn't mention a battery for its two TruePoE motors, but it may only describe newer hardware than the Gen 1 shades tested here. Its numbers hint at stored energy anyway: the 45 mm motor is rated for 6 Nm at 20 RPM, which is about 12.6 W of mechanical power, from a 5 W PoE input. That doesn't say whether it's a battery.

Both motors are listed with a 12 V motor output, so a voltage around 12 V doesn't prove a shade has a battery, and no known field in the protocol says whether it does. The only check known so far is to cut PoE and see if the shade still answers.

First tested on one Gen 1 PoE shade (firmware 109) on 2026-12-29, by turning PoE off at the switch port for 51 seconds while polling Debug Info twice a second. The shade answered every poll. `io_poe_status` went false when PoE was cut and true again when it came back, and `battery_mv` went from about 12,286 to 12,273 and stayed there. So this shade has its own power source, and it and its network link keep working without PoE for at least that long.

The same day, all 15 shades on the installation read between 12,221 and 12,369 mV with PoE on. On 2027-01-01 PoE was cut for 10 minutes on each of the other 14. Every one kept answering, with `io_poe_status` false and the voltage down by 27-53 mV at most.

**How long it lasts:** the first shade, about 6 years old, ran for 37.4 hours without PoE (2026-12-30 to 2027-01-01), from 12.29 V down to 10.40 V, with a few moves along the way. It never shut off or logged an error, and the test was stopped there, so the real cutoff is somewhere below 10.4 V. Moves got slower as the voltage fell: a slow close took 43.0 s at 10.73 V, against about 35.8 s on PoE. Recharging took about 12 hours: the port drew 3.2-3.7 W for almost 11 hours, then tapered back to the usual 1.0 W or so.

**Speed follows the battery's charge, probably even on PoE (one shade):** opening took about 22.2 s on each of six days with a full battery on PoE (33-36 RPM), 25.3 s at 11.02 V without PoE (30-33 RPM), and 24.1 s at 11.90 V with PoE back on and the battery still charging (33-36 RPM, mostly 33). That suggests the motor runs mainly off the battery and PoE only refills it. There's only one move while charging so far, and these times come from Home Assistant checking about every 2 seconds, so the 24.1 s result could partly be timing.

**Rebooting on battery (one try, one shade):** a shade with PoE off dropped off the network as soon as it got a Reboot command, and was still gone 3 minutes later. It answered again 15 seconds after PoE was turned back on, with its position intact. Whether it was fully off or only its network was down is unknown. This is unlikely in a normal power outage, since the network is down too.

**Recharging after a move:** ten days of PoE readings from the switch (every 30 seconds) cover moves on four of the shades, including the one tested without PoE. They idle at about 1.0 W. About 30 seconds after opening, they still draw 1.3-1.8 W, which usually fades back to idle over 1 to 2.5 minutes. After closing, they're back to 1.0-1.2 W almost at once. That fits a shade that uses stored energy to lift its weight and then tops it up. The other 11 shades didn't move in that time. The voltage of an empty battery and the battery's chemistry are unknown.

## Turning cloud off makes the daily check-in drop the shade over and over (Gen 1, observed once)

Every PoE shade normally drops off local UDP for about 15-30 seconds once a day, at what looks like its cloud check-in. That moment drifts about 6-7 minutes later each day (about every 24h06m).

On 2026-11-15 at 23:33 UTC, the maintainer set Feature Disables (`0x35`) bit 6 (`DISABLE_TCP_CLOUD`) on one Gen 1 shade. At its next check-in time (about 22:30 UTC on 2026-11-16, right where the daily drift put it), the shade did not drop off once. It went unavailable every 1-2 minutes, for 10-60 seconds each time, for 80 minutes straight. Clearing the bit again stopped it right away.

Clearing the bit was itself hard during the loop. The read-modify-write (Get, Set, then Get to confirm) failed twice because the shade dropped out partway through, and only the third attempt landed.

The cause is unconfirmed. The pattern fits the shade's firmware still trying its cloud connection on schedule, failing because TCP/cloud is disabled, and retrying in a loop that blocks local UDP each time. A packet capture during the loop would confirm or rule that out. This was seen on one shade, once, so it isn't known whether it happens every time or on Gen 2.

**Practical advice:** don't set bit 6. Home Assistant's `hass-powershades` integration removed its Allow Cloud Connection switch for this reason. If a shade is dropping off every minute or two instead of about once a day, check whether bit 6 is set and clear it, retrying until a Get confirms it.

## Cloud Update Check (`0x44`, flag 1) never replies (Gen 1)

The vendor's Config.NET app sends the check once and waits 10 seconds for a reply. On the maintainer's Gen 1 shades, no shade has ever answered it.

On 2026-11-16, a direct test on one shade waited 30 seconds with no retries and got no reply. At the time:

- the shade's cloud connection was on (Disables read `0x00`);
- Debug Info showed `ClientState` 7 and an empty error list;
- the shade was answering every other command normally;
- from the same LAN, `dashboard.powershades.com` and `cloudserver.powershades.com` both resolved and accepted TCP connections on port 60.

So a longer timeout won't fix this. Why the shade doesn't answer is unknown. Possible causes include the firmware ignoring the op, the check needing the shade registered a certain way on PowerShades' dashboard, or the dashboard not answering it. None of these have been tested. `parse_cloud_update_reply` is still unverified against a real reply for the same reason.

## The cloud connection (TCP port 60)

Observed in November 2026 on Gen 1 shades, by pointing powershades.com at a logging relay on the LAN with a DNS rewrite:

- Each shade keeps one **persistent** TCP connection to its Server Hostname on port 60 (`dashboard.powershades.com` on Gen 1). It isn't a once-a-day connection: the server sends a 16-byte message about every minute and the shade answers.
- **The server speaks first** (32 bytes). The handshake that follows always has the same shape (32, 48, 16, 112, 32, then 16-byte messages), but different bytes every time.
- **It's encrypted.** Every message is a multiple of 16 bytes and looks random, which suggests a 16-byte block cipher (AES is likely but unconfirmed).
- **It's real challenge-response.** Replaying a recorded server handshake fails: the shade's replies differ every attempt even with an identical server opener, and it hangs up after the third message. So a stand-in server can't complete the handshake without the key and algorithm.
- **Once a day the shade reconnects.** It opens a new connection while the old one is still open, and on most days drops that new one about 2 minutes 25 seconds later and connects again about 11 seconds after that. It keeps the last one for about a day. The time drifts about 6-7 minutes later each day, and each shade has its own time.
- **A dropped connection is retried right away.** When the server end goes away (a restart), the shade reconnects within seconds. When nothing answers at all, it keeps retrying (every 3 to 70 minutes in one 10-hour case) and blinks its green LED 4 times in a loop (see below).
- **Changing the Server Hostname** (`0x0B`) makes the shade drop its connection and look up the new value within seconds.
- **The hostname always goes through DNS.** Set to a LAN IP address or an mDNS `.local` name, the shade sent it to its DNS server as an ordinary `A` query (the IP literally, as if it were a name), got NXDOMAIN, and never connected. So only a name your DNS server resolves works.

## Keeping a shade off the PowerShades cloud (Gen 1)

The shade needs *something* to connect to, or it drops off local UDP more often. What was tried, each on one or two shades:

| Method | Result |
|---|---|
| Cloud reachable (normal) | 1-2 short drops a day, at the daily reconnect |
| Feature Disables bit 6 (`DISABLE_TCP_CLOUD`) | Dropped off every 1-2 minutes, for 80 minutes (see above) |
| DNS block (NXDOMAIN for powershades.com) | Dropped off for about 12-14 seconds every 5-10 minutes |
| Server Hostname set to a LAN IP or `.local` name | Lookup fails the same way as a DNS block (see above) |
| Local server replaying a recorded handshake | No drops, but the handshake fails within seconds and the shade reconnects every 5-10 seconds (about 8,400 times a day), so its green LED stays lit |
| Name resolves, but nothing accepts the connection (a local stand-in that was down for about 10 hours after a power cut) | No drops at all, but the green LED blinked 4 times in a loop the whole time ("trying to connect to PowerShades' cloud server" in the LED guide) |
| Local server that accepts the connection and never replies | Same as the real cloud: one 12-15 second drop and one or two 2-minute green LED windows a day per shade, over 7 days on two shades (firmware 109). The two longer drops in that time came from a power cut and unplugged network gear, and also hit a shade on the real cloud. While connected, the shade sends a 48-byte message about every 2 minutes and doesn't seem to need an answer. |
| Full internet outage | Untested. The shade only reaches out when it opens a new connection (its daily check-in, or after its connection breaks), so an outage that doesn't overlap one of those likely goes unnoticed. |

The last one is what [powershades-cloud-stub](https://github.com/vemboy200/powershades-cloud-stub) does in its `listen` mode, with a DNS rewrite pointing powershades.com at it. None of this has been tested on Gen 2, which uses `cloudserver.powershades.com`. Firmware 117 (Gen 1) is being tried next.

## How to help confirm or rule these out

- A packet capture on the LAN during a green LED "on" window (ideally an all-at-once event), checking for outbound TCP SYN packets to any external host at the moment it lights up - and in the seconds *before* it lights up, when local polls sometimes stop being answered.
- A packet capture while a shade with Feature Disables bit 6 set is stuck in the dropout loop above, to see what it's actually retrying. Expect it to disturb that shade until the bit is cleared.
- A reply to Cloud Update Check from any shade (any generation or firmware), with the raw reply bytes.
- Reports from other installations: does this activity show up for shades that *don't* share a cloud account, or that aren't all on the same LAN?
- Any of the cloud connection or "keeping a shade off the cloud" results above repeated on a Gen 2 shade.
