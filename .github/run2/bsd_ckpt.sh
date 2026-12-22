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
die_manifest_only() { echo "BSD_CKPT_ERROR: $*" >&2; exit 3; }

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
    # Calculated disk requirement (replaces the arbitrary >=45G threshold
    # that killed run 50808609580 shard 2 at 43G free with a healthy build).
    #   need = ceil(0.35 * uncompressed_build_bytes) + SAFETY_MARGIN
    # 0.35x bounds gzip -1 on olean trees (measured 0.118x); the
    # margin (5G) absorbs tar overhead + partial-write slack. Floor:
    # BSD_CKPT_MIN_FREE_G (default 10G). Fail closed BEFORE writing.
    build_bytes=$(du -sb "$build" | cut -f1)
    # measured tar.gz ratio on this tree = 0.118x (run 50961402520 evidence:
    # 32.33GB tar -> 3.81GB zip). Ceiling 0.35x is ~3x headroom over
    # measured; the old 1.2x bound overshot 10x and false-failed a
    # completed build (35G free vs 42G 'need' for a 4G output).
    est_bytes=$(( build_bytes * 35 / 100 ))
    need_g=$(( (est_bytes + 5368709120) / 1073741824 ))
    min_g="${BSD_CKPT_MIN_FREE_G:-10}"
    [ "$need_g" -lt "$min_g" ] && need_g="$min_g"
    # df -BG is GNU-coreutils only; use portable -k and convert.
    free_g=$(df -k "$lean" 2>/dev/null | awk 'NR==2{print $4}')
    free_g=$(( ${free_g:-0} / 1048576 ))
    echo "pack: build_bytes=$build_bytes need=${need_g}G free=${free_g}G (floor ${min_g}G)" | tee -a "$stage/pack-disk.txt" || true
    [ "${free_g:-0}" -ge "$need_g" ] || die "pack: insufficient free disk (${free_g}G < ${need_g}G incl. 5G headroom) -- fail closed, checkpoint NOT packed"
    tar --sort=name --numeric-owner --owner=0 --group=0 -cf - -C "$lean" .lake/build | gzip -1 > "$stage/build.tar.gz" || die "pack: stream tar|gzip failed"
    (cd "$stage" && sha256sum build.tar.gz > build.tar.sha256)
    (cd "$stage" && sha256sum manifest.txt > manifest.sha256)
    echo "pack: build.tar.gz $(du -h "$stage/build.tar.gz" | cut -f1) sha256:"
    cat "$stage/build.tar.sha256" "$stage/manifest.sha256"
    ;;
  verify-tar)
    dir="${2:?}"
    { [ -f "$dir/build.tar" ] || [ -f "$dir/build.tar.gz" ]; } || die "verify-tar: no tar/tar.gz in $dir"
    [ -f "$dir/build.tar.sha256" ] || die "verify-tar: $dir/build.tar.sha256 missing"
    (cd "$dir" && sha256sum -c build.tar.sha256) || die "verify-tar: sha256 MISMATCH in $dir"
    if [ -f "$dir/manifest.sha256" ]; then
      (cd "$dir" && sha256sum -c manifest.sha256) || die "verify-tar: manifest sha256 MISMATCH in $dir"
    fi
    echo "verify-tar OK: $dir (tarball + manifest sha verified)"
    ;;
  restore)
    strict="no"
    dir="${2:?}"; lean="${3:?}"
    if [ "$dir" = "--strict" ]; then strict="yes"; dir="${3:?}"; lean="${4:?}"; fi
    if [ ! -f "$dir/build.tar" ] && [ ! -f "$dir/build.tar.gz" ]; then
      [ "$strict" = "yes" ] && die "restore --strict: no tar/tar.gz in $dir (strict rehearsal requires a real checkpoint)"
      if [ -f "$dir/manifest.txt" ]; then
        die_manifest_only "restore: manifest-only artifact in $dir (manifest.txt present, NO tarball) -- refusing silent fresh start; a previous pack failed"
      fi
      die "restore: no tar/tar.gz in $dir"
    fi
    (cd "$dir" && sha256sum -c build.tar.sha256) || die "restore: sha256 mismatch BEFORE extract"
    echo "restore: tarball sha256 verified"
    if [ -f "$dir/manifest.sha256" ]; then
      (cd "$dir" && sha256sum -c manifest.sha256) || die "restore: manifest sha256 mismatch BEFORE extract"
      echo "restore: manifest sha256 verified"
    fi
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
