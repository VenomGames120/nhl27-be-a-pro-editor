"""NHL 27 slot, chunk and player layouts."""
from pathlib import Path
import hashlib,os,struct
import lz4.frame as lz4
def lz4_frame_decompress(buf,pos=0):
    decoder=lz4.LZ4FrameDecompressor()
    data=decoder.decompress(buf[pos:],max_length=64*1024*1024)
    if not decoder.eof: raise ValueError('Incomplete or oversized LZ4 frame.')
    return data,len(buf)-pos-len(decoder.unused_data or b'')

def lz4_frame_compress(data):
    return lz4.compress(data,block_size=lz4.BLOCKSIZE_MAX64KB,block_linked=False,
                        content_checksum=True,compression_level=9,store_size=False)

def read_snapshot(slotdir):
    """Bind the displayed contents to these exact INDEX and DATA files."""
    slot = Path(slotdir)
    paths = (slot / "INDEX", slot / "DATA")
    if any(p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in (slot, *paths)):
        raise ValueError("Choose the actual slot folder instead of a link.")

    def revision():
        return tuple((s.st_ino, s.st_size, s.st_mtime_ns) for s in (p.stat() for p in paths))

    before = revision()
    ix, data = (p.read_bytes() for p in paths)
    if before != revision():
        raise ValueError("The save changed during loading. Close the game and reload.")
    fingerprint = (slot.resolve(), before, hashlib.sha256(ix).digest(), hashlib.sha256(data).digest())
    files, order, p = {}, [], 0
    while p < len(ix):
        if p + 48 > len(ix):
            raise ValueError("Truncated slot index.")
        name = ix[p:p + 32].split(b"\0")[0].decode("latin1")
        n, size = struct.unpack_from("<QQ", ix, p + 32)
        q = p + 48
        if not name or name in files or n > (len(ix) - q) // 32:
            raise ValueError("Invalid or duplicate slot index entry.")
        parts = []
        for _ in range(n):
            s, e, _a, _b = struct.unpack_from("<QQQQ", ix, q)
            if not s <= e <= len(data):
                raise ValueError("Slot index points outside DATA.")
            parts.append(data[s:e])
            q += 32
        blob = b"".join(parts)
        if len(blob) != size:
            raise ValueError("slot index doesn't match data for " + name)
        files[name] = blob
        order.append(name)
        p = q
    return files, order, fingerprint


def read_slot(slotdir):
    return read_snapshot(slotdir)[:2]


def write_slot(slotdir, files, order):
    """Serialize into a fresh staging directory. Never overwrite an existing slot."""
    data = bytearray()
    ix = bytearray()
    for name in order:
        blob = files[name]
        start = len(data)
        data += blob
        ix += name.encode("latin1").ljust(32, b"\0")
        ix += struct.pack("<QQQQQQ", 1, len(blob), start, start + len(blob), 0, 0)
    for name, content in (("DATA", data), ("INDEX", ix)):
        with (Path(slotdir) / name).open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())


# ---------------------------------------------------------------- Be a Pro container
class Career:
    """The slot's main file: 16-byte header, 01 + LZ4 frame, u32 raw size.
    Inside: chunks (type 01 = LZ4, 00 = stored, or plain) + directory at the end."""

    PLAYERS_ID = 0xA086F262   # league/player records
    BAP_ID = 0xC0F3C086       # Be a Pro state (pro card ratings block lives here)

    def __init__(self, blob):
        self.size_hdr, self.stamp = struct.unpack_from("<QQ", blob, 0)
        if self.size_hdr != len(blob) - 16 or blob[16] != 1:
            raise ValueError("unexpected save layout (no compressed body)")
        content, used = lz4_frame_decompress(blob, 17)
        tail = blob[17 + used:]
        if len(tail) != 4 or struct.unpack("<I", tail)[0] != len(content):
            raise ValueError("unexpected save layout (trailer)")
        n = struct.unpack_from("<H", content, len(content) - 2)[0]
        d0 = len(content) - 2 - 16 * n
        if d0 < 0:
            raise ValueError("Invalid career directory.")
        self.chunks = []
        seen = set()
        for k in range(n):
            cid, off, cs, rs = struct.unpack_from("<IIII", content, d0 + 16 * k)
            if off + cs > d0 or cid in seen:
                raise ValueError("Invalid or duplicate career chunk.")
            seen.add(cid)
            self.chunks.append({"id": cid, "rs": rs, "blob": content[off:off + cs]})
        self._decoded = {}

    def chunk(self, cid):
        for c in self.chunks:
            if c["id"] == cid:
                return c
        raise KeyError(hex(cid))

    def get(self, cid):
        """Decoded contents of a chunk (as a bytearray you can edit)."""
        if cid not in self._decoded:
            c = self.chunk(cid)
            b = c["blob"]
            if c["rs"] and b[0] == 1:
                raw, used = lz4_frame_decompress(b, 1)
                if used!=len(b)-1:raise ValueError('Unexpected chunk trailer.')
            elif c["rs"] and b[0] == 0:
                raw = b[1:]
            else:
                raw = b
            if c['rs'] and c['rs']!=len(raw):raise ValueError('Invalid chunk length.')
            self._decoded[cid] = bytearray(raw)
        return self._decoded[cid]

    def build(self):
        for cid, raw in self._decoded.items():
            c = self.chunk(cid)
            b = c["blob"]
            if c["rs"] and b[0] == 1:
                c["blob"] = b"\x01" + lz4_frame_compress(bytes(raw))
            elif c["rs"] and b[0] == 0:
                c["blob"] = b"\x00" + bytes(raw)
            else:
                c["blob"] = bytes(raw)
        content = bytearray()
        dir_entries = []
        for c in self.chunks:
            if c["rs"] == 0:
                while len(content) % 4:
                    content.append(0)
            dir_entries.append(struct.pack("<IIII", c["id"], len(content), len(c["blob"]), c["rs"]))
            content += c["blob"]
        while len(content) % 4:
            content.append(0)
        content += b"".join(dir_entries) + struct.pack("<H", len(self.chunks))
        body = b"\x01" + lz4_frame_compress(bytes(content)) + struct.pack("<I", len(content))
        return struct.pack("<QQ", len(body), self.stamp) + body


# ---------------------------------------------------------------- Be a Pro values
# Chunk 0x1B9A22BB starts with a list of (int32 key, int32 value) pairs:
#   [4 bytes] [u32 byte length] then pairs.  Energy = key 242 (found by
#   spending 1 energy in game). Money = key 99 (unconfirmed).
KV_ID = 0x1B9A22BB

def kv_read(career):
    b = career.get(KV_ID)
    n = struct.unpack_from("<I", b, 4)[0] // 8
    return [struct.unpack_from("<Ii", b, 8 + i * 8) for i in range(n)]


def kv_write(career, index, value):
    b = career.get(KV_ID)
    struct.pack_into("<i", b, 8 + index * 8 + 4, value)



GEN_SHOWN, GEN_BASE1, GEN_BASE2 = 0x17D, 0x187, 0x1A8
SK_GEN_SHOWN, SK_GEN_B1, SK_GEN_B2 = GEN_SHOWN, GEN_BASE1, GEN_BASE2
GK_SHOWN,GK_BASE1,GK_BASE2 = 0x1D9,0x1E8,0x20F
FIELDS = [
    ("Overall",            "gen", 5, 4),
    ("Aggressiveness",     "gen", 0, 0),
    ("Agility",            "gen", 1, 1),
    ("Angles",             "gk",  7, 6),
    ("Breakaway",          "gk",  1, 1),
    ("Durability",         "gen", 2, 2),
    ("Endurance",          "gen", 3, 3),
    ("Five Hole",          "gk",  0, 0),
    ("Glove High",         "gk",  3, 3),
    ("Glove Low",          "gk",  4, 4),
    ("Passing",            "gen", 6, 5),
    ("Poise",              "gen", 7, 6),
    ("Poke Check",         "gk",  6, 5),
    ("Puck Playing Freq.", "gk",  8, 7),
    ("Rebound Control",    "gk",  9, 8),
    ("Recover",            "gk", 10, 9),
    ("Speed",              "gen", 9, 8),
    ("Stick High",         "gk", 11, 10),
    ("Stick Low",          "gk", 12, 11),
    ("Vision",             "gk", 13, 12),
]
GROUPS = {
    "gen": (GEN_SHOWN, GEN_BASE1, GEN_BASE2, 10, 9),
    "gk":  (GK_SHOWN, GK_BASE1, GK_BASE2, 14, 13),
}
XP_OFF = 0x17AC      # in the Be a Pro chunk: 19 x uint32 attribute progress
XP_PER_POINT = 1000  # measured: ~980-995 per rating point after one game

XF_NAMES = {
    0: "Wheels",
    1: "Elite Edges",
    2: "Second Wind",
    3: "Rocket",
    4: "Quick Release",
    5: "One T",
    6: "Pressure+",
    7: "Backhand Beauty",
    8: "Send It",
    9: "Tape to Tape",
    10: "Third Eye",
    11: "Ankle Breaker",
    12: "Big Rig",
    13: "Unstoppable",
    14: "Magnetic",
    15: "Big Tipper",
    16: "Quick Draw",
    17: "Born Leader",
    18: "Truculence",
    19: "Spark Plug",
    20: "Jacked Up",
    21: "Hipster",
    22: "Stick 'Em Up",
    23: "Quick Pick",
    24: "No Contest",
    25: "Warrior",
    26: "Post to Post",
    27: "Sponge",
    28: "Dialed In",
    29: "Show Stopper",
    30: "Recharge",
}
XF_TIER_NAMES = {1: "Bronze", 2: "All-Star (blue)", 3: "Elite (red)"}

SK_SHOWN, SK_B1, SK_B2 = 0x1D9, 0x1EB, 0x228
SK_EXTRA = 0x24A
SK_XF_IDS, SK_XF_TIERS = 0x2A7, 0x2B3
SK_XP_COUNT = 25
SK_CARD_OFF, SK_CARD_LEN = 0x182C, 26
TRAIT_POINTS_OFF = 0x197C
XP_MAXED = 99000   # well above what any rating needs; the game caps ratings at 99

# general group: (label, index in shown 10, index in base 9)
SK_GEN = [("Overall", 5, 4), ("Aggressiveness", 0, 0), ("Agility", 1, 1), ("Durability", 2, 2),
          ("Endurance", 3, 3), ("Passing", 6, 5), ("Poise", 7, 6), ("Speed", 9, 8)]
# In record order. Matched against the exhibition database by game_id at +63.
SK_ATTRIBUTES = (
    "Acceleration", "Balance", "Body Checking", "Defensive Awareness",
    "Deking", "Discipline", "Faceoffs", "Fighting Skill", "Hand-Eye",
    "Offensive Awareness", "Puck Control", "Shot Blocking", "Slap Shot Accuracy",
    "Slap Shot Power", "Stick Checking", "Strength", "Wrist Shot Accuracy",
    "Wrist Shot Power",
)
SK_CATEGORIES = ("Defense", "Physical", "Puck Skills", "Senses", "Shooting", "Skating")
SK_FIELDS = ([(lbl, "gen", si, bi) for lbl, si, bi in SK_GEN] +
             [(label, "sk", n, n) for n, label in enumerate(SK_ATTRIBUTES)] +
             [(label, "ex", n, None) for n, label in enumerate(SK_CATEGORIES)])

class SkaterPro:
    def _spot(self, g, si, bi):
        if g == "gen":
            return SK_GEN_SHOWN + si, (SK_GEN_B1 + bi, SK_GEN_B2 + bi)
        if g == "sk":
            return SK_SHOWN + si, (SK_B1 + bi, SK_B2 + bi)
        return SK_EXTRA + si, ()

def bap_trait_points(career):
    """Trait points sit in the Be a Pro chunk (same spot for skaters and goalies).
    Returns None if the value there doesn't look like a point count."""
    bap = career.get(Career.BAP_ID)
    if len(bap) < TRAIT_POINTS_OFF + 4:
        return None
    v = struct.unpack_from("<i", bap, TRAIT_POINTS_OFF)[0]
    return v if 0 <= v <= 999 else None
