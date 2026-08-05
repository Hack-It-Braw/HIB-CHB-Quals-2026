#!/usr/bin/env python3
"""Reference solver for peekaboo (easy tier).

Intended path
-------------
The parent's ``unwrap_flag()`` is just a row of INT3 bytes -- there is no
arithmetic in it at all, so there is nothing to reverse there.  All the
semantics live in the CHILD's trap handler (``child_brain`` -> ``apply_round``),
which is a plain XOR against a fixed key:

    buf[j] ^= xor_key[(j + round) % KEY_LEN]

Symbols are kept in this tier, so both operands of that XOR can be lifted
straight out of the ELF symbol table: ``xor_key`` (the child's key) and
``enc_flag`` (the ciphertext the parent hands it).  The only thing the parent
contributes is *how many* rounds it asks for -- and we do not need to read the
parent for that either, we just try round counts until the plaintext looks
like a flag.

So: no debugger, no reversing of the trap-laden parent, no running the target.

The second half of this script demonstrates the *other* intended route: the
binary does eventually print the flag on its own, but ``sync_barrier()`` stalls
it for six hours first behind a call chain that reads like post-fork
synchronisation. Patch that one function to ``ret`` and the wait is gone.

Usage:  ./solve.py [path-to-peekaboo]     (default: ../dist/peekaboo)
"""

import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

FLAG_RE = re.compile(rb"^HIBCHB26\{[ -~]+\}$")
MAX_ROUNDS = 32
RET = b"\xc3"


# --------------------------------------------------------------------------
# Minimal ELF64 reader -- enough to pull a named object's bytes out of a file.
# --------------------------------------------------------------------------
class Elf64:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        if self.data[:4] != b"\x7fELF" or self.data[4] != 2:
            raise ValueError("%s is not a 64-bit ELF" % path)

        e_shoff, = struct.unpack_from("<Q", self.data, 0x28)
        e_shentsize, e_shnum = struct.unpack_from("<HH", self.data, 0x3A)

        self.sections = []
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            (_name, _type, _flags, sh_addr, sh_offset, sh_size,
             sh_link, _info, _align, _entsize) = struct.unpack_from(
                "<IIQQQQIIQQ", self.data, off)
            self.sections.append(dict(type=_type, addr=sh_addr, offset=sh_offset,
                                      size=sh_size, link=sh_link))

        self.symbols = {}
        for sec in self.sections:
            if sec["type"] != 2:            # SHT_SYMTAB
                continue
            strtab = self.sections[sec["link"]]
            for off in range(sec["offset"], sec["offset"] + sec["size"], 24):
                st_name, _info, _other, st_shndx, st_value, st_size = \
                    struct.unpack_from("<IBBHQQ", self.data, off)
                if not st_name or not st_size:
                    continue
                base = strtab["offset"] + st_name
                end = self.data.index(b"\0", base)
                name = self.data[base:end].decode("ascii", "replace")
                self.symbols[name] = (st_shndx, st_value, st_size)

    def file_offset(self, name):
        if name not in self.symbols:
            raise KeyError("symbol %r not found (binary stripped?)" % name)
        shndx, value, _size = self.symbols[name]
        sec = self.sections[shndx]
        return sec["offset"] + (value - sec["addr"])

    def object_bytes(self, name):
        start = self.file_offset(name)
        size = self.symbols[name][2]
        return self.data[start:start + size]


# --------------------------------------------------------------------------
# The child's transform, reimplemented offline.
# --------------------------------------------------------------------------
def apply_rounds(buf, key, rounds):
    out = bytearray(buf)
    for r in range(rounds):
        for j in range(len(out)):
            out[j] ^= key[(j + r) % len(key)]
    return bytes(out)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "dist", "peekaboo")
    target = os.path.abspath(target)

    print("[*] target        : %s" % target)

    elf = Elf64(target)
    key = elf.object_bytes("xor_key")
    enc = elf.object_bytes("enc_flag")

    print("[*] xor_key       : %s (%d bytes, from the child's apply_round)"
          % (key.hex(), len(key)))
    print("[*] enc_flag      : %s (%d bytes)" % (enc.hex(), len(enc)))

    # We never read the parent: just ask "how many rounds makes this a flag?"
    flag = None
    for rounds in range(1, MAX_ROUNDS + 1):
        cand = apply_rounds(enc, key, rounds)
        if FLAG_RE.match(cand):
            print("[+] round count   : %d (recovered by search, parent never read)"
                  % rounds)
            flag = cand
            break

    if flag is None:
        print("[-] no round count in 1..%d produced a flag" % MAX_ROUNDS)
        return 1

    print("[+] FLAG          : %s" % flag.decode())

    # ---------------------------------------------------------------------
    # Cross-check via the other intended route: kill the six-hour stall and
    # let the binary hand us the flag itself.
    # ---------------------------------------------------------------------
    units = int.from_bytes(elf.object_bytes("barrier_units"), "little")
    slice_ms = int.from_bytes(elf.object_bytes("barrier_slice_ms"), "little")
    print("[*] stall          : %d x %dms = %.2f h in sync_barrier()"
          % (units, slice_ms, units * slice_ms / 3600000.0))

    tmpdir = tempfile.mkdtemp(prefix="peekaboo-")
    try:
        patched = os.path.join(tmpdir, "peekaboo")
        shutil.copy(target, patched)
        os.chmod(patched, 0o755)

        off = elf.file_offset("sync_barrier")
        with open(patched, "r+b") as f:
            f.seek(off)
            f.write(RET)                      # sync_barrier: ret
        print("[+] patched        : sync_barrier -> ret (file offset 0x%x)" % off)

        out = subprocess.run([patched], capture_output=True, timeout=60).stdout
        live = [l for l in out.split(b"\n") if l.startswith(b"flag{")]
        live = live[0] if live else b"(none)"
        ok = "MATCH" if live == flag else "MISMATCH"
        print("[*] patched run    : %s  -> %s" % (live.decode(errors="replace"), ok))
        if live != flag:
            return 1
    except (OSError, subprocess.TimeoutExpired) as exc:
        print("[*] patched run skipped: %s" % exc)
        return 1
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
