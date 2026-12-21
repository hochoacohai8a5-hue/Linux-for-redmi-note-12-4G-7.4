#!/bin/sh
set -eu

if [ "$#" -lt 2 ]; then
	echo "usage: $0 <boot/vendor_boot/dtbo image> <outdir>" >&2
	exit 2
fi

img=$1
out=$2
mkdir -p "$out"

echo "[*] input: $img"
sha256sum "$img" | tee "$out/SHA256SUMS"

if command -v file >/dev/null 2>&1; then
	file "$img" | tee "$out/file.txt"
fi

# Preferred path for boot/vendor_boot images.
if command -v unpack_bootimg >/dev/null 2>&1; then
	mkdir -p "$out/unpack_bootimg"
	unpack_bootimg --boot_img "$img" --out "$out/unpack_bootimg" 		>"$out/unpack_bootimg.log" 2>&1 || true
fi

# extract-dtb is useful for kernels and concatenated DTB payloads.
if command -v extract-dtb >/dev/null 2>&1; then
	mkdir -p "$out/extract-dtb"
	extract-dtb "$img" -o "$out/extract-dtb" 		>"$out/extract-dtb.log" 2>&1 || true
fi

# dtboimg.py / mkdtboimg.py naming differs between Android tool packages.
for tool in mkdtboimg.py mkdtboimg; do
	if command -v "$tool" >/dev/null 2>&1; then
		mkdir -p "$out/dtbo"
		"$tool" dump "$img" -b "$out/dtbo/dtbo" 			>"$out/dtbo.log" 2>&1 || true
		break
	fi
done

# Last-resort carving.
if command -v binwalk >/dev/null 2>&1; then
	mkdir -p "$out/binwalk"
	(
		cd "$out/binwalk"
		binwalk -eM "$(readlink -f "$img")"
	) >"$out/binwalk.log" 2>&1 || true
fi

# Decompile every DTB-looking file we found.
if command -v dtc >/dev/null 2>&1; then
	find "$out" -type f \( -name '*.dtb' -o -name '*.dtbo' \) | while read -r f; do
		dst="$f.dts"
		echo "[*] dtc: $f -> $dst"
		dtc -I dtb -O dts -o "$dst" "$f" 2>"$dst.stderr" || true
	done
fi

echo "[*] done"
