#!/bin/sh
set -eu

if [ "$#" -lt 2 ]; then
	echo "usage: $0 <kernel-module-or-ELF> <outdir>" >&2
	exit 2
fi

bin=$1
out=$2
mkdir -p "$out"

base=$(basename "$bin")

sha256sum "$bin" > "$out/$base.sha256"
file "$bin" > "$out/$base.file.txt" 2>&1 || true

if command -v modinfo >/dev/null 2>&1; then
	modinfo "$bin" > "$out/$base.modinfo.txt" 2>&1 || true
fi

if command -v readelf >/dev/null 2>&1; then
	readelf -hW "$bin" > "$out/$base.elf-header.txt" 2>&1 || true
	readelf -SW "$bin" > "$out/$base.sections.txt" 2>&1 || true
	readelf -sW "$bin" > "$out/$base.symbols.txt" 2>&1 || true
	readelf -rW "$bin" > "$out/$base.relocations.txt" 2>&1 || true
	readelf -dW "$bin" > "$out/$base.dynamic.txt" 2>&1 || true
fi

objdump=
for x in llvm-objdump objdump; do
	if command -v "$x" >/dev/null 2>&1; then
		objdump=$x
		break
	fi
done

if [ -n "$objdump" ]; then
	"$objdump" -dr "$bin" > "$out/$base.disasm.txt" 2>&1 || true
fi

if command -v strings >/dev/null 2>&1; then
	strings -a -n 4 "$bin" > "$out/$base.strings.txt" 2>&1 || true
fi

if command -v nm >/dev/null 2>&1; then
	nm -an "$bin" > "$out/$base.nm.txt" 2>&1 || true
fi

# Pull likely MMIO constants out of disassembly/strings as a first triage pass.
grep -Eio '0x(0c|10|11|12|13|14|15|16|17|18|1a|1b|1c)[0-9a-f]{6}' 	"$out/$base.disasm.txt" "$out/$base.strings.txt" 2>/dev/null 	| sort -u > "$out/$base.mmio-candidates.txt" || true

echo "analysis written to $out"
