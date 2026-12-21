#!/usr/bin/env bash
# bsd_ckpt.sh - checkpoint / restore helpers for SharpEdge BSD Run 2 (stage-split).
#
# Integrity contract for every handoff:
#   pack    : manifest.txt (build-dir relative path + size per file, sorted)
#             + build.tar (the .lake/build tree) + build.tar.sha256.
#             All three travel inside ONE upload-artifact bundle.
#             tar uses --sort=name --numeric-owner --owner=0 --group=0
#             (deterministic bytes for identical trees) and, critically,
#             does NOT alter mtimes: extracted trace mtimes are the build
#             mtimes Lake recorded, so the mtime-based up-to-date fallback
#             (Build/Common.lean buildUnlessUpToDate?) sees output newer
#             than inputs exactly as it did in the original shard.
#   restore : recompute sha256(build.tar) and compare, THEN extract, THEN
#             recompute the file manifest and diff against manifest.txt.
#             Any mismatch is a hard failure (exit 2), never a silent rebuild.
#
# Subcommands:
#   snapshot   BUILD_DIR OUT_LIST        sorted .olean relative paths
#   manifest   BUILD_DIR OUT_FILE        sorted "relpath<TAB>size" lines
#   verify-list BUILD_DIR MANIFEST_FILE  recompute manifest, diff (exit 2 on mismatch)
#   pack       LEAN_ROOT STAGE_DIR       manifest + tar .lake/build + sha256
#   verify-tar ARTIFACT_DIR              sha256sum -c inside artifact dir
#   restore    ARTIFACT_DIR LEAN_ROOT    verify-tar + extract + verify-list
set -u

die() { echo "BSD_CKPT_ERROR: $*" >&2; exit 2; }

cmd="${1:-}"
[ -n "$cmd" ] || die "usage: bsd_ckpt.sh <snapshot|manifest|verify-list|pack|verify-tar|restore> ..."

case "$cmd" in
  snapshot)
    build="${2:?}"; out="${3:?}"
    if [ ! -d "$build" ]; then : > "$out"; echo "snapshot: no build dir yet, empty list"; exit 0; fi
    find "$build" -name '*.olean' -printf '%P\n' | sort > "$out"
    echo "snapshot: $(wc -l < "$out") oleans -> $out"
    ;;
  manifest)
    build="${2:?}"; out="${3:?}"
    [ -d "$build" ] || die "manifest: build dir $build missing"
    find "$build" -type f -printf '%P\t%s\n' | sort > "$out"
    echo "manifest: $(wc -l < "$out") files -> $out"
    ;;
  verify-list)
    build="${2:?}"; man="${3:?}"
    [ -d "$build" ] || die "verify-list: build dir $build missing"
    [ -f "$man" ] || die "verify-list: manifest $man missing"
    tmp="$(mktemp)"
    find "$build" -type f -printf '%P\t%s\n' | sort > "$tmp"
    if diff -q "$man" "$tmp" >/dev/null; then
      echo "verify-list OK: $(wc -l < "$man") files match manifest exactly"
      rm -f "$tmp"
    else
      echo "verify-list MISMATCH (manifest vs extracted tree):" >&2
      diff "$man" "$tmp" | head -n 60 >&2 || true
      rm -f "$tmp"
      die "extracted tree does not match checkpoint manifest"
    fi
    ;;
  pack)
    lean="${2:?}"; stage="${3:?}"
    build="$lean/.lake/build"
    [ -d "$build" ] || die "pack: $build missing"
    mkdir -p "$stage"
    find "$build" -type f -printf '%P\t%s\n' | sort > "$stage/manifest.txt"
    echo "pack: manifest $(wc -l < "$stage/manifest.txt") files"
    free_g=$(df -BG "$lean" | awk 'NR==2{print $4}' | tr -d G)
  echo "pack: free disk ${free_g}G (guard requires >=45G)" | tee -a "$stage/pack-disk.txt" || true
  [ "${free_g:-0}" -ge 45 ] || die "pack: insufficient free disk (${free_g}G < 45G) — fail closed, checkpoint NOT packed"
  tar --sort=name --numeric-owner --owner=0 --group=0 -cf - -C "$lean" .lake/build | gzip -1 > "$stage/build.tar.gz" || die "pack: stream tar|gzip failed"
    (cd "$stage" && sha256sum build.tar.gz > build.tar.sha256)
    echo "pack: build.tar.gz $(du -h "$stage/build.tar.gz" | cut -f1) sha256:"
    cat "$stage/build.tar.sha256"
    ;;
  verify-tar)
    dir="${2:?}"
    { [ -f "$dir/build.tar" ] || [ -f "$dir/build.tar.gz" ]; } || die "verify-tar: no tar/tar.gz in $dir"
    [ -f "$dir/build.tar.sha256" ] || die "verify-tar: $dir/build.tar.sha256 missing"
    (cd "$dir" && sha256sum -c build.tar.sha256) || die "verify-tar: sha256 MISMATCH in $dir"
    echo "verify-tar OK: $dir/build.tar"
    ;;
  restore)
    dir="${2:?}"; lean="${3:?}"
    { [ -f "$dir/build.tar" ] || [ -f "$dir/build.tar.gz" ]; } || die "restore: no tar/tar.gz in $dir"
    (cd "$dir" && sha256sum -c build.tar.sha256) || die "restore: sha256 mismatch BEFORE extract"
    echo "restore: tarball sha256 verified"
    mkdir -p "$lean"
    if [ -f "$dir/build.tar.gz" ]; then
      tar -xzf "$dir/build.tar.gz" -C "$lean" || die "restore: tar.gz extract failed"
    else
      tar -xf "$dir/build.tar" -C "$lean" || die "restore: tar extract failed"
    fi
    [ -f "$dir/manifest.txt" ] || die "restore: manifest.txt missing in checkpoint"
    tmp="$(mktemp)"
    find "$lean/.lake/build" -type f -printf '%P\t%s\n' | sort > "$tmp"
    if diff -q "$dir/manifest.txt" "$tmp" >/dev/null; then
      echo "restore OK: extracted tree matches manifest ($(wc -l < "$tmp") files)"
      rm -f "$tmp"
    else
      echo "restore MISMATCH:" >&2
      diff "$dir/manifest.txt" "$tmp" | head -n 60 >&2 || true
      rm -f "$tmp"
      die "restore: extracted tree does not match checkpoint manifest"
    fi
    ;;
  *)
    die "unknown subcommand: $cmd"
    ;;
esac
