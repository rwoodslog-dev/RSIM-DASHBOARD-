"""RSIM - ajoute le module « Départ » (rsim_depart.py) à PacenotePal.exe.

Usage : python3.13 patch_pnp.py <PacenotePal.exe d'origine> <PacenotePal.exe RSIM à écrire>
Le code de Pacenote Pal n'est pas modifié : seul le script de lancement est enveloppé. rsim_depart.py est INTÉGRÉ
dans l'exe (pas besoin de RSIM Dash) ; un rsim_depart.py posé à côté de l'exe le remplace (mise à jour sans repatcher).
Doit tourner avec le même Python que l'exe (3.13 pour Pacenote Pal 2025-2026).
"""
import marshal
import struct
import sys
import zlib

MAGIC = b"MEI\014\013\012\013\016"
CK = "!8sIIii64s"
MARK = "RSIM_PATCH_DEPART_2"

WRAP = r'''
import sys as _rs, os as _ro, marshal as _rm
def _rsim_depart_charge():
    d = _ro.path.dirname(_ro.path.abspath(_rs.executable))
    f = _ro.path.join(d, "rsim_depart.py")              # un rsim_depart.py a cote de l'exe remplace celui integre (mise a jour)
    try:
        import types
        if _ro.path.isfile(f):
            src, fn = open(f, encoding="utf-8").read(), f
        else:
            src, fn = _RSIM_SRC, "rsim_depart.py"
        m = types.ModuleType("rsim_depart")
        m.__file__ = _ro.path.join(d, "rsim_depart.py")
        exec(compile(src, fn, "exec"), m.__dict__)
        _rs.modules["rsim_depart"] = m
        m.install()
    except Exception:
        try:
            import traceback
            open(_ro.path.join(d, "rsim_depart_erreur.txt"), "w", encoding="utf-8").write(traceback.format_exc())
        except Exception:
            pass
_RSIM_SRC = %r
_rsim_depart_charge()
del _rsim_depart_charge
_RSIM_MARK = %r
exec(_rm.loads(%r), globals())
'''


def read(path):
    b = open(path, "rb").read()
    p = b.rfind(MAGIC)
    if p < 0:
        raise SystemExit("pas un exe PyInstaller")
    _, pkglen, tocoff, toclen, pyver, pylib = struct.unpack(CK, b[p:p + struct.calcsize(CK)])
    end = p + struct.calcsize(CK)
    start = end - pkglen
    pkg, toc, i = b[start:end], [], tocoff
    while i < tocoff + toclen:
        elen, off, clen, ulen, cflag, typ = struct.unpack("!IIIIBc", pkg[i:i + 18])
        toc.append([pkg[i + 18:i + elen].rstrip(b"\0").decode("utf-8"), typ, cflag, ulen, pkg[off:off + clen]])
        i += elen
    return b[:start], toc, pyver, pylib, b[end:]


def write(path, head, toc, pyver, pylib, tail):
    data, ents = b"", b""
    for name, typ, cflag, ulen, blob in toc:
        off = len(data)
        data += blob
        nb = name.encode("utf-8") + b"\0"
        elen = 18 + len(nb)
        pad = (16 - elen % 16) % 16
        ents += struct.pack("!IIIIBc", elen + pad, off, len(blob), ulen, cflag, typ) + nb + b"\0" * pad
    ck = struct.pack(CK, MAGIC, len(data) + len(ents) + struct.calcsize(CK), len(data), len(ents), pyver, pylib)
    open(path, "wb").write(head + data + ents + ck + tail)


def main(src, dst):
    head, toc, pyver, pylib, tail = read(src)
    if pyver != sys.version_info[0] * 100 + sys.version_info[1]:
        raise SystemExit("il faut Python %d.%d pour cet exe" % (pyver // 100, pyver % 100))
    ent = next(e for e in toc if e[0] == "main" and e[1] == b"s")
    raw = zlib.decompress(ent[4]) if ent[2] else ent[4]
    co = marshal.loads(raw)
    if any(isinstance(c, str) and c.startswith("RSIM_PATCH_DEPART") for c in co.co_consts):
        raise SystemExit("déjà patché : pars du PacenotePal.exe d'origine")
    import os
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rsim_depart.py"), encoding="utf-8").read()
    new = compile(WRAP % (src, MARK, raw), co.co_filename, "exec")
    nraw = marshal.dumps(new)
    ent[3], ent[4], ent[2] = len(nraw), zlib.compress(nraw, 9), 1
    write(dst, head, toc, pyver, pylib, tail)
    print("ok :", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
