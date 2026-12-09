from collections.abc import Sequence
from zlib import crc32

GROUP_COUNT = 7
MODES = (0x41, 0x81, 0xC1)
MAX_SEQ = 0xFFFFFFFF


def encode_group(mode: int, o: int, n: int) -> bytes:
    if mode not in MODES:
        raise ValueError("MODE 可选 41、81、C1")
    if not (0 <= o <= 15 and 0 <= n <= 15):
        raise ValueError("O 和 N 的范围为 0–15")
    return bytes((16 * (15 - n) + 15, mode, (o << 4) | n))


def build_frame(seq: int, seed: int, groups: Sequence[tuple[int, int, int]]) -> bytes:
    if not 0 <= seq <= MAX_SEQ:
        raise ValueError("SEQ 的范围为 0–4294967295")
    if not 0 <= seed <= 255:
        raise ValueError("Seed 的范围为 0–255")
    if len(groups) != GROUP_COUNT:
        raise ValueError("需要 7 组参数")

    payload = seq.to_bytes(4, "little") + bytes((0x40, seed, 0xFF))
    payload += b"".join(encode_group(*group) for group in groups)
    return payload + crc32(payload).to_bytes(4, "little")
