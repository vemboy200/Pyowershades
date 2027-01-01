"""PowerShades UDP packet building and parsing.

Packet layout (little-endian):
    Length(2) + CRC16-XMODEM(2) + Op(1) + Sequence(1) + Channel(1) + Reserved(1) + Payload
The CRC covers Op + Sequence + Channel + Reserved + Payload.
"""

import struct
from dataclasses import dataclass
from typing import TypedDict

from .const import (
    ADMIN_ACCESS_KEY,
    DISABLE_TCP_CLOUD,
    DISABLES_WRITE_FLAG,
    OP_CLOUD_UPDATE,
    OP_DISABLES,
    OP_GET_DEBUG_INFO,
    OP_GET_DEVICE_ID,
    OP_GET_STATUS,
    OP_POE_MOTOR_PARAMS,
)


class SerialReply(TypedDict):
    """Parsed Get Serial Number reply."""

    model: int
    direction: int
    serial: int
    dhcp_enabled: bool
    server_hostname: str | None


HEADER_SIZE = 8

CrcTable = [
    0x0000,
    0x1021,
    0x2042,
    0x3063,
    0x4084,
    0x50A5,
    0x60C6,
    0x70E7,
    0x8108,
    0x9129,
    0xA14A,
    0xB16B,
    0xC18C,
    0xD1AD,
    0xE1CE,
    0xF1EF,
    0x1231,
    0x0210,
    0x3273,
    0x2252,
    0x52B5,
    0x4294,
    0x72F7,
    0x62D6,
    0x9339,
    0x8318,
    0xB37B,
    0xA35A,
    0xD3BD,
    0xC39C,
    0xF3FF,
    0xE3DE,
    0x2462,
    0x3443,
    0x0420,
    0x1401,
    0x64E6,
    0x74C7,
    0x44A4,
    0x5485,
    0xA56A,
    0xB54B,
    0x8528,
    0x9509,
    0xE5EE,
    0xF5CF,
    0xC5AC,
    0xD58D,
    0x3653,
    0x2672,
    0x1611,
    0x0630,
    0x76D7,
    0x66F6,
    0x5695,
    0x46B4,
    0xB75B,
    0xA77A,
    0x9719,
    0x8738,
    0xF7DF,
    0xE7FE,
    0xD79D,
    0xC7BC,
    0x48C4,
    0x58E5,
    0x6886,
    0x78A7,
    0x0840,
    0x1861,
    0x2802,
    0x3823,
    0xC9CC,
    0xD9ED,
    0xE98E,
    0xF9AF,
    0x8948,
    0x9969,
    0xA90A,
    0xB92B,
    0x5AF5,
    0x4AD4,
    0x7AB7,
    0x6A96,
    0x1A71,
    0x0A50,
    0x3A33,
    0x2A12,
    0xDBFD,
    0xCBDC,
    0xFBBF,
    0xEB9E,
    0x9B79,
    0x8B58,
    0xBB3B,
    0xAB1A,
    0x6CA6,
    0x7C87,
    0x4CE4,
    0x5CC5,
    0x2C22,
    0x3C03,
    0x0C60,
    0x1C41,
    0xEDAE,
    0xFD8F,
    0xCDEC,
    0xDDCD,
    0xAD2A,
    0xBD0B,
    0x8D68,
    0x9D49,
    0x7E97,
    0x6EB6,
    0x5ED5,
    0x4EF4,
    0x3E13,
    0x2E32,
    0x1E51,
    0x0E70,
    0xFF9F,
    0xEFBE,
    0xDFDD,
    0xCFFC,
    0xBF1B,
    0xAF3A,
    0x9F59,
    0x8F78,
    0x9188,
    0x81A9,
    0xB1CA,
    0xA1EB,
    0xD10C,
    0xC12D,
    0xF14E,
    0xE16F,
    0x1080,
    0x00A1,
    0x30C2,
    0x20E3,
    0x5004,
    0x4025,
    0x7046,
    0x6067,
    0x83B9,
    0x9398,
    0xA3FB,
    0xB3DA,
    0xC33D,
    0xD31C,
    0xE37F,
    0xF35E,
    0x02B1,
    0x1290,
    0x22F3,
    0x32D2,
    0x4235,
    0x5214,
    0x6277,
    0x7256,
    0xB5EA,
    0xA5CB,
    0x95A8,
    0x8589,
    0xF56E,
    0xE54F,
    0xD52C,
    0xC50D,
    0x34E2,
    0x24C3,
    0x14A0,
    0x0481,
    0x7466,
    0x6447,
    0x5424,
    0x4405,
    0xA7DB,
    0xB7FA,
    0x8799,
    0x97B8,
    0xE75F,
    0xF77E,
    0xC71D,
    0xD73C,
    0x26D3,
    0x36F2,
    0x0691,
    0x16B0,
    0x6657,
    0x7676,
    0x4615,
    0x5634,
    0xD94C,
    0xC96D,
    0xF90E,
    0xE92F,
    0x99C8,
    0x89E9,
    0xB98A,
    0xA9AB,
    0x5844,
    0x4865,
    0x7806,
    0x6827,
    0x18C0,
    0x08E1,
    0x3882,
    0x28A3,
    0xCB7D,
    0xDB5C,
    0xEB3F,
    0xFB1E,
    0x8BF9,
    0x9BD8,
    0xABBB,
    0xBB9A,
    0x4A75,
    0x5A54,
    0x6A37,
    0x7A16,
    0x0AF1,
    0x1AD0,
    0x2AB3,
    0x3A92,
    0xFD2E,
    0xED0F,
    0xDD6C,
    0xCD4D,
    0xBDAA,
    0xAD8B,
    0x9DE8,
    0x8DC9,
    0x7C26,
    0x6C07,
    0x5C64,
    0x4C45,
    0x3CA2,
    0x2C83,
    0x1CE0,
    0x0CC1,
    0xEF1F,
    0xFF3E,
    0xCF5D,
    0xDF7C,
    0xAF9B,
    0xBFBA,
    0x8FD9,
    0x9FF8,
    0x6E17,
    0x7E36,
    0x4E55,
    0x5E74,
    0x2E93,
    0x3EB2,
    0x0ED1,
    0x1EF0,
]

# Get/Set flag payload for the Get PoE Shade Name command (0 = Get)
GET_SHADE_NAME_PAYLOAD = b"\x00"

# Admin Access (op 0x3C) payload - always this same fixed key.
ADMIN_ACCESS_PAYLOAD = struct.pack("<I", ADMIN_ACCESS_KEY)

# Cloud Update Check/Trigger (op 0x44) payloads - a single flag byte,
# confirmed from the vendor app's own two button handlers
# (frmMain.cs: GetLatestFromServer sends 1, UpdateFromServer sends 2).
CLOUD_UPDATE_CHECK_PAYLOAD = bytes([1])
CLOUD_UPDATE_INSTALL_PAYLOAD = bytes([2])


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFF) ^ CrcTable[((crc >> 8) ^ b) & 0xFF]
    return crc


def build_packet(
    op: int, sequence: int = 0, channel: int = 0, payload: bytes = b""
) -> bytes:
    reserved = 0
    crc_data = struct.pack("<BBBB", op, sequence, channel, reserved) + payload
    crc = crc16_xmodem(crc_data)
    return (
        struct.pack("<HHBBBB", len(payload), crc, op, sequence, channel, reserved)
        + payload
    )


def build_set_position_payload(percent: int) -> bytes:
    mask = 0x0001  # MASK_PERCENT
    tilt = 0
    channel_mask = 0
    return struct.pack("<HhhI", mask, percent, tilt, channel_mask)


def build_set_limit_payload(limit_type: int) -> bytes:
    return struct.pack("<H", limit_type)


def build_set_name_payload(name: str) -> bytes:
    return b"\x01" + name.encode("ascii")[:50].ljust(50, b"\x00")


_SET_SERVER_HOSTNAME_PAYLOAD_SIZE = 120


def build_set_server_hostname_payload(hostname: str) -> bytes:
    """Build a Set Server Hostname payload (op 0x0B).

    120 bytes, ASCII, null-padded, no leading flag byte - confirmed from
    the vendor app's own handler (frmMain.cs's btnSetServerHostname_Click)
    and the UdpPayload struct's actual 120-byte fixed buffer size. The
    vendor app itself copies 122 bytes into that 120-byte buffer (a
    genuine 2-byte overflow past the field, and past the 128-byte WB_MSG
    struct itself) - that's a bug in the vendor's own code, not a real
    122-byte wire format, so it isn't reproduced here.

    Raises ValueError if hostname doesn't fit in 120 ASCII bytes - the
    vendor app has no such check and would crash instead (a .NET
    ArgumentException) if asked to encode something too long.
    """
    encoded = hostname.encode("ascii")
    if len(encoded) > _SET_SERVER_HOSTNAME_PAYLOAD_SIZE:
        raise ValueError(
            f"hostname must be at most {_SET_SERVER_HOSTNAME_PAYLOAD_SIZE} ASCII bytes"
        )
    return encoded.ljust(_SET_SERVER_HOSTNAME_PAYLOAD_SIZE, b"\x00")


def build_json_test_payload(payload: str) -> bytes:
    """Build the payload for the raw JSON test message (op 0x40).

    The device's accepted JSON schema for this op isn't documented anywhere
    in the vendor's own app - this only reproduces the wire framing (a
    fixed 1016-byte ASCII buffer) it uses to send one.
    """
    return payload.encode("ascii")[:1016].ljust(1016, b"\x00")


@dataclass(frozen=True)
class PacketHeader:
    """Parsed packet header."""

    length: int
    crc: int
    op: int
    sequence: int
    channel: int


def parse_header(data: bytes) -> PacketHeader | None:
    if len(data) < HEADER_SIZE:
        return None
    length, crc, op, sequence, channel, _reserved = struct.unpack(
        "<HHBBBB", data[:HEADER_SIZE]
    )
    return PacketHeader(length, crc, op, sequence, channel)


def verify_packet(data: bytes) -> bool:
    """Validate a packet's length field and CRC.

    The CRC covers Op + Sequence + Channel + Reserved + Payload for
    replies as well as commands (verified against real device replies).
    """
    header = parse_header(data)
    if header is None or len(data) < HEADER_SIZE + header.length:
        return False
    return crc16_xmodem(data[4 : HEADER_SIZE + header.length]) == header.crc


_SERIAL_REPLY_HOSTNAME_END = 87  # HEADER_SIZE(8) + 79-byte payload


def parse_serial_reply(data: bytes) -> SerialReply | None:
    """Parse a Get Serial Number reply packet.

    Payload layout (after the 8-byte header): Model(1) Pad1(1) Pad2(1)
    Direction(1) SerialLow(4) SerialHigh(4) DhcpEnabled(1) Unknown(4)
    IP(4) Subnet(4) Gateway(4) ServerHostname(50). Confirmed against a
    real capture (2026-09-14) that revealed a live, non-empty hostname
    value ("dashboard.powershades.com", PowerShades' real cloud
    dashboard domain) - this corrects an earlier version of this
    docstring that placed IP/Subnet/Gateway/ServerHostname 4 bytes too
    early and never surfaced ServerHostname as a field at all. The
    Unknown(4) field between DhcpEnabled and IP is unconfirmed - it
    doesn't affect any field parsed here or previously.

    server_hostname is this integration's only current way to read back
    what Set Server Hostname (op 0x0B, not implemented here) has
    configured - it's the DNS hostname the device resolves for its own
    outbound "server" connections (confirmed from the vendor app's own
    "DNS Hostname" field/confirmation dialog), most likely including
    where Cloud Update Check/Trigger (op 0x44) actually connects.
    server_hostname is None if the reply is too short to carry it (older
    firmware, or a truncated reply) or the field is empty.
    """
    if len(data) < 24:
        return None
    model = data[8]
    direction = data[11]
    serial_low = struct.unpack("<I", data[12:16])[0]
    serial_high = struct.unpack("<I", data[16:20])[0]
    dhcp_enabled = bool(data[20])
    server_hostname = (
        _decode_name(data[37:_SERIAL_REPLY_HOSTNAME_END])
        if len(data) >= _SERIAL_REPLY_HOSTNAME_END
        else None
    )
    return {
        "model": model,
        "direction": direction,
        "serial": (serial_high << 32) | serial_low,
        "dhcp_enabled": dhcp_enabled,
        "server_hostname": server_hostname,
    }


def _decode_name(name_bytes: bytes) -> str | None:
    name = name_bytes.split(b"\x00")[0].decode("ascii", errors="ignore").strip()
    return name or None


def parse_device_name_reply(data: bytes) -> str | None:
    if len(data) < 58:  # 8-byte header + 50-byte name
        return None
    return _decode_name(data[8:58])


def parse_shade_name_reply(data: bytes) -> str | None:
    if len(data) < 59:  # 8-byte header + 1-byte get/set flag + 50-byte name
        return None
    return _decode_name(data[9:59])


@dataclass(frozen=True)
class StatusReply:
    """Parsed status reply."""

    position: int | None
    battery_mv: int


def parse_status_reply(data: bytes) -> StatusReply | None:
    header = parse_header(data)
    if header is None or header.op != OP_GET_STATUS:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < 30:
        return None
    (
        percent,
        _tilt,
        _memory,
        battery_mv,
        _time,
        _cycles,
        _stalls,
        _temperature,
        _raw_percent,
        _raw_tilt,
    ) = struct.unpack("<hhHHIIIhII", payload[:30])
    position = percent if 0 <= percent <= 100 else None
    return StatusReply(position=position, battery_mv=battery_mv)


@dataclass(frozen=True)
class DebugInfoReply:
    """Parsed Get Debug Info reply (op 0x26)."""

    client_state: int
    motor_state: int
    eth_tx_buffer_overflow: int
    eth_rx_buffer_overflow: int
    position_function_case: int
    dry_contact_state: int
    direction: int
    watchdog_trip_count: int
    battery_mv: int
    target_percent: int
    current_percent: int
    motor_duty_cycle: int
    hall_count: int
    end_stop_top: int
    end_stop_bottom: int
    target_hall_count: int
    hall_to_move: int
    velocity_rpm: int
    desired_rpm: int
    thermistor_temp_c: float
    motor_current: float
    error_list: list[int]
    io_red_led: bool
    io_green_led: bool
    io_motor_sleep: bool
    io_motor_direction: int
    io_board_button: bool
    io_poe_status: bool


def parse_error_list(raw: bytes) -> list[int]:
    """Parse Get Debug Info's ErrorList field into PoEErrorCode values.

    The field is ASCII text, not a bitmask or raw byte array: a
    comma-separated list of decimal numbers (e.g. b"9,21,33,\\x00...\\x00"),
    null-padded to 50 bytes. Confirmed by reading how
    PowershadesConfig.NET's frmTest.cs decodes this same field. Look up
    each value in POE_ERROR_CODES for a human-readable name.
    """
    text = raw.decode("ascii", errors="ignore").replace("\x00", "")
    codes = []
    for token in text.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            codes.append(int(token))
        except ValueError:
            continue
    return codes


_DEBUG_INFO_FORMAT = "<8BHhhhiiiiiIIff50s6B"
_DEBUG_INFO_SIZE = struct.calcsize(_DEBUG_INFO_FORMAT)


def parse_debug_info_reply(data: bytes) -> DebugInfoReply | None:
    """Parse a Get Debug Info reply packet."""
    header = parse_header(data)
    if header is None or header.op != OP_GET_DEBUG_INFO:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < _DEBUG_INFO_SIZE:
        return None
    (
        client_state,
        motor_state,
        eth_tx_overflow,
        eth_rx_overflow,
        position_function_case,
        dry_contact_state,
        direction,
        watchdog_trip_count,
        battery_mv,
        target_percent,
        current_percent,
        motor_duty_cycle,
        hall_count,
        end_stop_top,
        end_stop_bottom,
        target_hall_count,
        hall_to_move,
        velocity_rpm,
        desired_rpm,
        thermistor_temp_c,
        motor_current,
        error_list,
        red_led,
        green_led,
        motor_sleep,
        motor_direction,
        board_button,
        poe_status,
    ) = struct.unpack(_DEBUG_INFO_FORMAT, payload[:_DEBUG_INFO_SIZE])
    return DebugInfoReply(
        client_state=client_state,
        motor_state=motor_state,
        eth_tx_buffer_overflow=eth_tx_overflow,
        eth_rx_buffer_overflow=eth_rx_overflow,
        position_function_case=position_function_case,
        dry_contact_state=dry_contact_state,
        direction=direction,
        watchdog_trip_count=watchdog_trip_count,
        battery_mv=battery_mv,
        target_percent=target_percent,
        current_percent=current_percent,
        motor_duty_cycle=motor_duty_cycle,
        hall_count=hall_count,
        end_stop_top=end_stop_top,
        end_stop_bottom=end_stop_bottom,
        target_hall_count=target_hall_count,
        hall_to_move=hall_to_move,
        velocity_rpm=velocity_rpm,
        desired_rpm=desired_rpm,
        thermistor_temp_c=thermistor_temp_c,
        motor_current=motor_current,
        error_list=parse_error_list(error_list),
        io_red_led=bool(red_led),
        io_green_led=bool(green_led),
        io_motor_sleep=bool(motor_sleep),
        io_motor_direction=motor_direction,
        io_board_button=bool(board_button),
        io_poe_status=bool(poe_status),
    )


@dataclass(frozen=True)
class DeviceIdReply:
    """Parsed Get Device ID reply (op 0x2E).

    `status_bits & 3` tells you which firmware bank is active: 1 = the
    bank holding `low_rev`, 2 = the bank holding `high_rev`. `serial_raw`
    and `end_stop_raw` are exposed as-is - their exact purpose (relative
    to the main Get Serial Number reply and the Debug Info end stops)
    isn't confirmed; both read as zero on real PoE hardware so far.
    """

    model: int
    status_bits: int
    serial_raw: tuple[int, int]
    low_rev: int
    high_rev: int
    low_crc: int
    high_crc: int
    device_count: int
    end_stop_raw: tuple[int, int, int]
    dhcp_enabled: bool
    ip_address: int
    subnet: int
    gateway: int
    server_hostname: str | None
    model_version: int


_DEVICE_ID_FORMAT = "<BB2IHHHHI3iBIII50sB"
_DEVICE_ID_SIZE = struct.calcsize(_DEVICE_ID_FORMAT)


def parse_device_id_reply(data: bytes) -> DeviceIdReply | None:
    """Parse a Get Device ID reply packet."""
    header = parse_header(data)
    if header is None or header.op != OP_GET_DEVICE_ID:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < _DEVICE_ID_SIZE:
        return None
    (
        model,
        status_bits,
        serial_a,
        serial_b,
        low_rev,
        high_rev,
        low_crc,
        high_crc,
        device_count,
        end_stop_a,
        end_stop_b,
        end_stop_c,
        dhcp_enabled,
        ip_address,
        subnet,
        gateway,
        hostname_bytes,
        model_version,
    ) = struct.unpack(_DEVICE_ID_FORMAT, payload[:_DEVICE_ID_SIZE])
    return DeviceIdReply(
        model=model,
        status_bits=status_bits,
        serial_raw=(serial_a, serial_b),
        low_rev=low_rev,
        high_rev=high_rev,
        low_crc=low_crc,
        high_crc=high_crc,
        device_count=device_count,
        end_stop_raw=(end_stop_a, end_stop_b, end_stop_c),
        dhcp_enabled=bool(dhcp_enabled),
        ip_address=ip_address,
        subnet=subnet,
        gateway=gateway,
        server_hostname=_decode_name(hostname_bytes),
        model_version=model_version,
    )


@dataclass(frozen=True)
class DisablesReply:
    """Parsed Feature Disables reply (op 0x35)."""

    raw: int
    tcp_cloud_disabled: bool


def parse_disables_reply(data: bytes) -> DisablesReply | None:
    """Parse a Get/Set Disables reply packet.

    Sending this op with an empty payload is a Get (the device replies
    with its current byte); sending it with a 1-byte payload is a Set.
    Both replies share this same shape, but a Set's reply does not
    confirm the byte that was written (real hardware replied 0x00 to a
    write that did take effect) - send a Get afterwards to read it back.
    """
    header = parse_header(data)
    if header is None or header.op != OP_DISABLES:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < 1:
        return None
    raw = payload[0]
    return DisablesReply(raw=raw, tcp_cloud_disabled=bool(raw & DISABLE_TCP_CLOUD))


def build_set_disables_payload(current: int, *, tcp_cloud_disabled: bool) -> bytes:
    """Build a Set Disables payload that only changes the TCP/cloud bit.

    `current` must be the raw byte from a prior Get Disables reply - this
    preserves every other bit exactly as read. Writing a byte with only
    the TCP/cloud bit set (and every other bit blindly cleared) would
    silently undo any other Feature Disables the device already has set,
    e.g. via the official app.

    The write flag (bit 0) is always set, as the vendor app does - the
    device ignores a write without it.
    """
    if tcp_cloud_disabled:
        new_byte = current | DISABLE_TCP_CLOUD
    else:
        new_byte = current & ~DISABLE_TCP_CLOUD & 0xFF
    return bytes([new_byte | DISABLES_WRITE_FLAG])


@dataclass(frozen=True)
class MotorParametersReply:
    """Parsed PoE Motor Parameters reply (op 0x27).

    Confirmed against two independent real captures (2026-09-13, Gen 1
    hardware, byte-for-byte identical) that the reply uses a different,
    more compact layout than the 46-byte Set struct: SoftStopDecelCounts/
    SoftStopDecelTime aren't present at all, and there IS a 1-byte leading
    flag before the 19-field struct below (observed as 0x00 on a Get
    reply - unconfirmed what it holds on a Set reply, so it's skipped
    rather than surfaced as a field). SoftStopDecelCounts/Time's absence
    isn't a guess - the vendor's own receive handler (`frmMain.cs`:
    `this.motorParms = wb_MSG.UdpPoeMotorParameters;`) reads a
    fixed-size union region regardless of the packet's actual Length
    field, so those two trailing fields are stale/uninitialized buffer
    memory on a real reply this short, not real device data - which is
    also exactly why the vendor's own app never reads them back
    anywhere. Every other field decoded from the real capture matches
    the known factory defaults (e.g. DesiredRpmUP=75, MotorPowerUP=100
    matching the maintainer's own screenshot of "Speed (%): 100").
    """

    speed_control_enable: bool
    slow_down_target_input: int
    computer_motor_power_tolerance: int
    jog_dot_power_decel: int
    jog_dot_power: int
    desired_rpm_up: int
    desired_rpm_up_decel: int
    computer_motor_power_time_up: int
    computer_motor_power_time_up_decel: int
    motor_power_up: int
    motor_power_up_decel: int
    desired_rpm_down: int
    desired_rpm_down_decel: int
    computer_motor_power_time_down: int
    computer_motor_power_time_down_decel: int
    motor_power_down: int
    motor_power_down_decel: int
    soft_stop_delay: int
    soft_stop_enable: bool


_MOTOR_PARAMS_REPLY_FORMAT = "<3BhhIIHHhhIIHHhhBB"
_MOTOR_PARAMS_REPLY_STRUCT_SIZE = struct.calcsize(_MOTOR_PARAMS_REPLY_FORMAT)
# +1 for the leading flag byte the struct itself doesn't account for.
_MOTOR_PARAMS_REPLY_SIZE = _MOTOR_PARAMS_REPLY_STRUCT_SIZE + 1

# The outgoing Set struct is a different, longer shape than the reply -
# it includes a leading ParamType byte and the trailing SoftStopDecelCounts/
# SoftStopDecelTime fields the reply never actually sends.
_MOTOR_PARAMS_SET_FORMAT = "<4BhhIIHHhhIIHHhhBBHH"


def parse_motor_parameters_reply(data: bytes) -> MotorParametersReply | None:
    """Parse a Get/Set PoE Motor Parameters reply packet."""
    header = parse_header(data)
    if header is None or header.op != OP_POE_MOTOR_PARAMS:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < _MOTOR_PARAMS_REPLY_SIZE:
        return None
    # Skip the 1-byte leading flag - the struct proper starts right after it.
    (
        speed_control_enable,
        slow_down_target_input,
        computer_motor_power_tolerance,
        jog_dot_power_decel,
        jog_dot_power,
        desired_rpm_up,
        desired_rpm_up_decel,
        computer_motor_power_time_up,
        computer_motor_power_time_up_decel,
        motor_power_up,
        motor_power_up_decel,
        desired_rpm_down,
        desired_rpm_down_decel,
        computer_motor_power_time_down,
        computer_motor_power_time_down_decel,
        motor_power_down,
        motor_power_down_decel,
        soft_stop_delay,
        soft_stop_enable,
    ) = struct.unpack(_MOTOR_PARAMS_REPLY_FORMAT, payload[1:_MOTOR_PARAMS_REPLY_SIZE])
    return MotorParametersReply(
        speed_control_enable=bool(speed_control_enable),
        slow_down_target_input=slow_down_target_input,
        computer_motor_power_tolerance=computer_motor_power_tolerance,
        jog_dot_power_decel=jog_dot_power_decel,
        jog_dot_power=jog_dot_power,
        desired_rpm_up=desired_rpm_up,
        desired_rpm_up_decel=desired_rpm_up_decel,
        computer_motor_power_time_up=computer_motor_power_time_up,
        computer_motor_power_time_up_decel=computer_motor_power_time_up_decel,
        motor_power_up=motor_power_up,
        motor_power_up_decel=motor_power_up_decel,
        desired_rpm_down=desired_rpm_down,
        desired_rpm_down_decel=desired_rpm_down_decel,
        computer_motor_power_time_down=computer_motor_power_time_down,
        computer_motor_power_time_down_decel=computer_motor_power_time_down_decel,
        motor_power_down=motor_power_down,
        motor_power_down_decel=motor_power_down_decel,
        soft_stop_delay=soft_stop_delay,
        soft_stop_enable=bool(soft_stop_enable),
    )


def build_set_motor_speed_payload_gen1(
    percent: int, current: MotorParametersReply
) -> bytes:
    """Build a Set PoE Motor Parameters payload that sets Gen 1 motor speed.

    This is the "Speed (%)" field in the vendor's own app (`frmMain.cs`'s
    `numericMotorSpeed` -> `MotorPowerUP`/`MotorPowerDOWN`), not
    DesiredRpmUP/DOWN. Confirmed valid range is 40-100 - the app itself
    refuses to send anything below 40.

    `current` is the shade's own config from a Get just beforehand. Every
    field is written back unchanged except MotorPowerUP/DOWN and the two
    jog powers, which the vendor app also sets to the speed. The vendor's
    Gen 1 code instead sends a fixed template (`frmMain.cs`'s
    `SetPoeParametersCommand` when `modelVersion == 0`), but the firmware
    stores every field it's sent: on real hardware (2026-10-28) the one
    shade that had been sent that template held its values, including
    MotorPowerUpDECEL/DownDECEL=50 instead of the installed 100, which
    made it crawl through the last stretch past SlowDownTargetInput.

    SoftStopDecelCounts/SoftStopDecelTime aren't in a Get reply (see
    MotorParametersReply), so they can't be preserved and are sent as 0,
    as the vendor template does. Gen 2 behaves differently (scales the
    value x10) and is not supported by this function - check hardware
    generation before calling this.
    """
    if not 40 <= percent <= 100:
        raise ValueError("percent must be between 40 and 100 (Gen 1 device floor)")
    return struct.pack(
        _MOTOR_PARAMS_SET_FORMAT,
        1,  # ParamType: 1 = Set
        int(current.speed_control_enable),
        current.slow_down_target_input,
        current.computer_motor_power_tolerance,
        percent,  # JogDotPowerDecel - vendor sets this to MotorPowerUP too
        percent,  # JogDotPower
        current.desired_rpm_up,
        current.desired_rpm_up_decel,
        current.computer_motor_power_time_up,
        current.computer_motor_power_time_up_decel,
        percent,  # MotorPowerUP
        current.motor_power_up_decel,
        current.desired_rpm_down,
        current.desired_rpm_down_decel,
        current.computer_motor_power_time_down,
        current.computer_motor_power_time_down_decel,
        percent,  # MotorPowerDOWN
        current.motor_power_down_decel,
        current.soft_stop_delay,
        int(current.soft_stop_enable),
        0,  # SoftStopDecelCounts - not in a Get reply
        0,  # SoftStopDecelTime - not in a Get reply
    )


@dataclass(frozen=True)
class CloudUpdateReply:
    """Parsed Cloud Update Check/Trigger reply (op 0x44).

    `result` is a raw 4-byte unsigned int - confirmed from
    `PowershadesCommon.dll`'s `UdpGenericResponse.Result` and from the
    vendor app's own "Check Latest From Server" button, which shows this
    exact value, unmodified, in a dialog titled "Latest Firmware on
    Server" (`frmMain.cs`). That's evidence it's meant to be a firmware
    build/revision number for the device's own cloud dashboard, in the
    same raw-integer style Get Device ID's `low_rev`/`high_rev` already
    use for the currently-installed firmware - but the vendor app never
    decomposes or compares it to anything, so whether it's actually on
    the same numeric scale as `low_rev`/`high_rev` (and therefore
    meaningfully comparable to them) is unconfirmed, not proven.

    A trigger (install) request most likely gets this same generic reply
    shape back (matching how every other command is acknowledged), but
    the vendor app's own trigger handler doesn't read a reply at all, so
    what `result` holds on that response - if anything - isn't confirmed
    either.
    """

    result: int


_CLOUD_UPDATE_REPLY_FORMAT = "<I"
_CLOUD_UPDATE_REPLY_SIZE = struct.calcsize(_CLOUD_UPDATE_REPLY_FORMAT)


def parse_cloud_update_reply(data: bytes) -> CloudUpdateReply | None:
    """Parse a Cloud Update Check/Trigger reply packet."""
    header = parse_header(data)
    if header is None or header.op != OP_CLOUD_UPDATE:
        return None
    payload = data[HEADER_SIZE : HEADER_SIZE + header.length]
    if len(payload) < _CLOUD_UPDATE_REPLY_SIZE:
        return None
    (result,) = struct.unpack(
        _CLOUD_UPDATE_REPLY_FORMAT, payload[:_CLOUD_UPDATE_REPLY_SIZE]
    )
    return CloudUpdateReply(result=result)


# Full is the low end of what 15 Gen 1 shades read on PoE (12.22-12.37 V).
# Empty is an estimate: one shade ran down to 10.4 V without shutting off, so
# the real cutoff is somewhere below that. Gen 2 hasn't been measured.
_BATTERY_EMPTY_MV = 10000
_BATTERY_FULL_MV = 12200


def battery_percentage(battery_mv: int | None) -> int | None:
    """Convert battery voltage (mV) to a rough percentage (10.0V=0%, 12.2V=100%)."""
    if battery_mv is None:
        return None
    span = _BATTERY_FULL_MV - _BATTERY_EMPTY_MV
    percentage = (battery_mv - _BATTERY_EMPTY_MV) * 100 // span
    return max(0, min(100, percentage))
