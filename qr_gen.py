"""Minimal pure-Python QR code generator (Byte mode, ECC Level M, Versions 1-6)."""

from __future__ import annotations

from collections.abc import Iterable

# QR Version specs for ECC Level M: (size, data_codewords, ec_codewords_per_block, blocks, alignment_centers)
_VERSION_SPECS: dict[int, tuple[int, int, int, int, tuple[int, ...]]] = {
    1: (21, 16, 10, 1, ()),
    2: (25, 28, 16, 1, (6, 18)),
    3: (29, 44, 26, 1, (6, 22)),
    4: (33, 64, 18, 2, (6, 26)),
    5: (37, 86, 24, 2, (6, 30)),
    6: (41, 108, 16, 4, (6, 34)),
}

# GF(256) with primitive polynomial 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        factor = [1, _EXP[i]]
        nxt = [0] * (len(poly) + 1)
        for p_idx, p_val in enumerate(poly):
            for f_idx, f_val in enumerate(factor):
                nxt[p_idx + f_idx] ^= _gf_mul(p_val, f_val)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    msg = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = msg[i]
        if coef != 0:
            for j in range(len(gen)):
                msg[i + j] ^= _gf_mul(gen[j], coef)
    return msg[len(data) :]


def _encode_data(payload: bytes) -> tuple[int, list[int]]:
    length = len(payload)
    version = next(
        (v for v, spec in _VERSION_SPECS.items() if spec[1] >= length + 2),
        None,
    )
    if version is None:
        raise ValueError(f"Payload too long ({length} bytes) for QR Versions 1-6")

    _, data_cw, ec_cw, blocks, _ = _VERSION_SPECS[version]

    bits: list[int] = []

    def push_bits(val: int, count: int) -> None:
        for shift in range(count - 1, -1, -1):
            bits.append((val >> shift) & 1)

    # Mode indicator: Byte (0100), 8-bit char count for versions 1-9
    push_bits(0b0100, 4)
    push_bits(length, 8)
    for b in payload:
        push_bits(b, 8)

    # Terminator up to 4 zeros
    max_bits = data_cw * 8
    push_bits(0, min(4, max_bits - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = [
        sum(bits[i + j] << (7 - j) for j in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(codewords) < data_cw:
        codewords.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # Split into equal blocks (Versions 1-6 Level M all have uniform block sizes)
    block_size = data_cw // blocks
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for _ in range(blocks):
        blk = codewords[offset : offset + block_size]
        offset += block_size
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_cw))

    interleaved: list[int] = []
    for i in range(block_size):
        for blk in data_blocks:
            interleaved.append(blk[i])
    for i in range(ec_cw):
        for eblk in ec_blocks:
            interleaved.append(eblk[i])

    return version, interleaved


def _format_bits(mask: int) -> int:
    # ECC Level M = 00
    data = (0b00 << 3) | mask
    rem = data << 10
    gen = 0b10100110111
    for i in range(14, 9, -1):
        if (rem >> i) & 1:
            rem ^= gen << (i - 10)
    return ((data << 10) | rem) ^ 0b101010000010010


def _build_base_matrix(version: int) -> tuple[list[list[int | None]], list[list[bool]]]:
    size, _, _, _, align = _VERSION_SPECS[version]
    mat: list[list[int | None]] = [[None] * size for _ in range(size)]
    fixed: list[list[bool]] = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int) -> None:
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = val
            fixed[r][c] = True

    def place_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if dr in (-1, 7) or dc in (-1, 7):
                    set_mod(r, c, 0)
                elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                    set_mod(r, c, 1)
                else:
                    set_mod(r, c, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    for r in align:
        for c in align:
            if fixed[r][c]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                    set_mod(r + dr, c + dc, val)

    # Timing patterns
    for i in range(8, size - 8):
        bit = 1 if i % 2 == 0 else 0
        if not fixed[6][i]:
            set_mod(6, i, bit)
        if not fixed[i][6]:
            set_mod(i, 6, bit)

    # Dark module
    set_mod(size - 8, 8, 1)

    # Reserve format info cells
    for i in range(9):
        if not fixed[8][i]:
            fixed[8][i] = True
            mat[8][i] = 0
        if not fixed[i][8]:
            fixed[i][8] = True
            mat[i][8] = 0
    for i in range(8):
        fixed[8][size - 1 - i] = True
        mat[8][size - 1 - i] = 0
        if i < 7:
            fixed[size - 1 - i][8] = True
            mat[size - 1 - i][8] = 0

    return mat, fixed


def _mask_condition(mask: int, r: int, c: int) -> bool:
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _apply_format_info(mat: list[list[int]], mask: int) -> None:
    size = len(mat)
    fmt = _format_bits(mask)
    for i in range(15):
        bit = (fmt >> (14 - i)) & 1
        # Copy 1 around top-left finder
        if i < 6:
            mat[8][i] = bit
        elif i < 8:
            mat[8][i + 1] = bit
        elif i == 8:
            mat[7][8] = bit
        else:
            mat[14 - i][8] = bit

        # Copy 2 around bottom-left and top-right finders
        if i < 7:
            mat[size - 1 - i][8] = bit
        else:
            mat[8][size - 15 + i] = bit


def _penalty_score(mat: list[list[int]]) -> int:
    size = len(mat)
    score = 0

    # Rule 1: 5+ consecutive modules in row/col
    for line in list(mat) + [[mat[r][c] for r in range(size)] for c in range(size)]:
        run = 1
        for i in range(1, size):
            if line[i] == line[i - 1]:
                run += 1
            else:
                if run >= 5:
                    score += 3 + (run - 5)
                run = 1
        if run >= 5:
            score += 3 + (run - 5)

    # Rule 2: 2x2 blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3

    # Rule 4: Dark/light ratio
    dark = sum(sum(row) for row in mat)
    total = size * size
    pct = (dark * 100) // total
    score += (abs(pct - 50) // 5) * 10
    return score


def make_qr_matrix(text: str) -> list[list[int]]:
    """Return a 2D QR module matrix (1=dark, 0=light) without quiet zone."""
    version, codewords = _encode_data(text.encode("utf-8"))
    base, fixed = _build_base_matrix(version)
    size = len(base)

    data_bits = [(cw >> shift) & 1 for cw in codewords for shift in range(7, -1, -1)]

    # Place data bits in standard zig-zag order
    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows: Iterable[int] = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not fixed[r][c]:
                    bit = data_bits[bit_idx] if bit_idx < len(data_bits) else 0
                    bit_idx += 1
                    base[r][c] = bit
        col -= 2
        upward = not upward

    best_mat: list[list[int]] | None = None
    best_score = 10**9
    for mask in range(8):
        cand = [
            [
                (base[r][c] ^ 1) if (not fixed[r][c] and _mask_condition(mask, r, c)) else int(base[r][c] or 0)
                for c in range(size)
            ]
            for r in range(size)
        ]
        _apply_format_info(cand, mask)
        s = _penalty_score(cand)
        if s < best_score:
            best_score = s
            best_mat = cand

    assert best_mat is not None
    return best_mat


def qr_to_svg(text: str, box_size: int = 8, quiet: int = 4) -> str:
    """Render QR code as a crisp inline SVG string."""
    mat = make_qr_matrix(text)
    size = len(mat) + 2 * quiet
    px = size * box_size
    rects = []
    for r, row in enumerate(mat):
        for c, val in enumerate(row):
            if val:
                x = (c + quiet) * box_size
                y = (r + quiet) * box_size
                rects.append(f'<rect x="{x}" y="{y}" width="{box_size}" height="{box_size}"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {px} {px}" '
        f'width="{px}" height="{px}" shape-rendering="crispEdges">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<g fill="#000000">{"".join(rects)}</g></svg>'
    )


def qr_to_terminal(text: str, quiet: int = 2) -> str:
    """Render QR code using compact Unicode half-block characters for terminals."""
    mat = make_qr_matrix(text)
    n = len(mat)
    padded = [[0] * (n + 2 * quiet) for _ in range(quiet)]
    for row in mat:
        padded.append([0] * quiet + row + [0] * quiet)
    padded.extend([[0] * (n + 2 * quiet) for _ in range(quiet)])

    lines: list[str] = []
    for r in range(0, len(padded), 2):
        top = padded[r]
        bot = padded[r + 1] if r + 1 < len(padded) else [0] * len(top)
        chars = []
        for t, b in zip(top, bot):
            # Inverted for dark terminal backgrounds: 0=white module, 1=dark module
            if t == 0 and b == 0:
                chars.append("█")
            elif t == 0 and b == 1:
                chars.append("▀")
            elif t == 1 and b == 0:
                chars.append("▄")
            else:
                chars.append(" ")
        lines.append("".join(chars))
    return "\n".join(lines)


def qr_to_pil(text: str, box_size: int = 8, quiet: int = 4):
    """Render QR code as a Pillow RGB Image (for tkinter desktop UI)."""
    from PIL import Image

    mat = make_qr_matrix(text)
    size = len(mat) + 2 * quiet
    img = Image.new("RGB", (size, size), "white")
    pixels = img.load()
    for r, row in enumerate(mat):
        for c, val in enumerate(row):
            if val:
                pixels[c + quiet, r + quiet] = (0, 0, 0)
    return img.resize((size * box_size, size * box_size), Image.Resampling.NEAREST)
