#!/usr/bin/env python3
"""Inspect regular, already extracted Android images. No adb, mounts or writes to input."""
import argparse, hashlib, io, gzip, json, re, shutil, stat, struct, subprocess, zlib
from pathlib import Path

LIMIT = 256 * 1024**2
NAMES = ("boot", "init_boot", "vendor_boot", "recovery", "dtbo", "vbmeta",
         "vbmeta_system", "vbmeta_vendor", "super", "system_dlkm", "vendor_dlkm", "odm_dlkm")
def align(n, page):
    return (n + page - 1) // page * page
def part(data, start, length):
    if start < 0 or length < 0 or start + length > len(data):
        raise ValueError("section outside input")
    return data[start:start+length]
def cstr(data):
    return data.split(b"\0",1)[0].decode("utf-8","replace")
def text_files(buf, out):
    # Never materialize archive paths, ownership, links, executable files or special devices.
    items = []
    pos = 0
    trailers = 0
    while pos < len(buf):
        if buf[pos] == 0:
            pos += 1
            continue
        header = part(buf,pos,110)
        if header[:6] not in (b"070701",b"070702"):
            raise ValueError("expected newc/crc cpio")
        fields = [int(header[6+i*8:14+i*8],16) for i in range(13)]
        mode, size, n = fields[1], fields[6], fields[11]
        if not (0 < n <= 4096) or size < 0:
            raise ValueError("invalid cpio lengths")
        name = cstr(part(buf,pos+110,n))
        data_off = align(pos+110+n,4)
        if data_off + size > len(buf):
            raise ValueError("short cpio entry")
        pos = align(data_off+size,4)
        if name == 'TRAILER!!!':
            trailers += 1
            continue
        leaf = name.split('/')[-1]
        if not stat.S_ISREG(mode) or not re.fullmatch(
            r'(?:fstab[\w.-]*|[\w.-]+\.fstab|modules\.(?:load|options|blocklist|dep|softdep|alias)[\w.-]*)',leaf):
            continue
        if len(items) >= 256 or size > 8*1024**2:
            raise ValueError("file count or size exceeds report limit")
        dest = f"{len(items):03d}-{leaf[:96]}"
        (out/dest).write_bytes(buf[data_off:data_off+size])
        items.append({"original":name, "copy":dest})
    if not trailers:
        raise ValueError("missing cpio trailer")
    return items
def ramdisk(data, out):
    out.mkdir()
    (out/"ramdisk.bin").write_bytes(data)
    result = {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}
    try:
        if data.startswith(b'\x1f\x8b'):
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
                raw = f.read(LIMIT+1)
        elif data[:4] in (b'\x02\x21\x4c\x18',b'\x04\x22\x4d\x18'):
            if not shutil.which("lz4"):
                raise ValueError("lz4 not installed, kept compressed ramdisk")
            with subprocess.Popen(["lz4","-dc",str(out/"ramdisk.bin")],stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as p:
                raw = p.stdout.read(LIMIT+1)
                if len(raw)>LIMIT:
                    p.kill()
                if p.wait():
                    raise ValueError("lz4 failed or output too large")
        else:
            raw = data
        if len(raw)>LIMIT:
            raise ValueError("ramdisk too large")
        result['files'] = text_files(raw,out)
    except (OSError,ValueError,EOFError,zlib.error) as exc:
        result['warning'] = str(exc)
    return result
def unpack(data, out):
    u32 = lambda off: struct.unpack_from('<I',data,off)[0]
    if data.startswith(b'ANDROID!'):
        v = u32(40)
        if v not in (3,4) or u32(20)!={3:1580,4:1584}[v]:
            raise ValueError("unsupported boot header")
        k,r = u32(8),u32(12)
        info = {"header":v, "kernel_bytes":k, "ramdisk_bytes":r,
                "cmdline":cstr(part(data,44,1536))}
        if k:
            (out/'kernel.bin').write_bytes(part(data,4096,k))
        if r:
            info["ramdisk"] = ramdisk(part(data,4096+align(k,4096),r),out/'generic')
        return info
    if not data.startswith(b'VNDRBOOT'):
        raise ValueError("unexpected image magic")
    v,pg,rs = u32(8),u32(12),u32(24)
    if v not in (3,4) or pg not in (2048,4096,8192,16384,32768,65536) or u32(2096)!={3:2112,4:2128}[v]:
        raise ValueError("unsupported vendor header")
    dt = u32(2100)
    start = align(u32(2096),pg)
    dtoff = start + align(rs,pg)
    rd = part(data,start,rs)
    info = {"header":v, "cmdline":cstr(part(data,28,2048)), "dtb_bytes":dt,
            "page_size":pg,"vendor_ramdisk_bytes":rs, "fragments":[]}
    if dt:
        (out/"dtb.img").write_bytes(part(data,dtoff,dt))
    count = 0
    if v==4:
        tab, count, size, bc = struct.unpack_from('<4I',data,2112)
        toff = dtoff + align(dt,pg)
        table = part(data,toff,tab)
        if count>256 or (count and size<108) or count*size!=tab:
            raise ValueError("invalid fragment table")
        if bc:
            (out/"bootconfig.txt").write_bytes(part(data,toff+align(tab,pg),bc))
        seen = []
        for i in range(count):
            row = part(table,i*size,size)
            n,off,typ = struct.unpack_from('<3I',row)
            if any(off<b and off+n>a for a,b in seen):
                raise ValueError("overlapping vendor fragments")
            seen.append((off,off+n))
            detail = ramdisk(part(rd,off,n),out/f"fragment-{i:03d}")
            detail.update(name=cstr(row[12:44]), offset=off, type_id=typ,
                          board_id=list(struct.unpack_from('<16I',row,44)))
            info["fragments"].append(detail)
    if rs and not count:
        info["fragments"].append(ramdisk(rd,out/"vendor"))
    return info
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    a = parser.parse_args()
    src,out = a.input.resolve(),a.output.resolve()
    if not src.is_dir() or src in out.parents or src==out:
        parser.error("use an existing input directory and a new, separate output directory")
    inputs=[(name,p) for name in NAMES for slot in ('','_a','_b')
            if (p:=src/(name+slot+'.img')).is_file() and not p.is_symlink()]
    if not inputs:
        parser.error("no supported regular image files")
    out.mkdir(parents=True,exist_ok=False,mode=0o700)
    results={"missing":[s for s in NAMES if not any(n==s for n,f in inputs)],"images":{}}
    for name,p in inputs:
        sub=out/p.stem
        sub.mkdir()
        info={"bytes":p.stat().st_size}
        results["images"][p.name]=info
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(2**20),b''):
                h.update(chunk)
        info["sha256"]=h.hexdigest()
        if name in ("boot","vendor_boot","init_boot","recovery"):
            try:
                if info["bytes"]>LIMIT:
                    raise ValueError("image above 256 MiB, not unpacked")
                info.update(unpack(p.read_bytes(),sub))
            except (OSError,ValueError,struct.error,EOFError) as e:
                info["error"]=str(e)
        if name=="super":
            extra=["lpdump",str(p)]
        elif name.startswith("vbmeta"):
            extra=["avbtool","info_image","--image",str(p)]
        else:
            continue
        if shutil.which(extra[0]):
            with (sub/(extra[0]+'.txt')).open('wb') as o:
                info[extra[0]+'_exit']=subprocess.run(extra,stdout=o,stderr=subprocess.STDOUT).returncode
        else:
            info['warning']=extra[0]+' not installed'
    (out/'report.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print(out/'report.json')
    if any('error' in x for x in results['images'].values()):
        raise SystemExit(1)
if __name__=="__main__":
    main()
