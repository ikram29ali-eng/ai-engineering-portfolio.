#!/usr/bin/env bash
# Isolated source build. Requires Python 3.11+, Git, curl, and a native C/C++ toolchain.
set -euo pipefail
research_dir="$(cd "$(dirname "$0")" && pwd)"
build_dir="$research_dir/.native-work"
baseline=39765d2ec5ffb83575cd6519df1be8c0d449a25e
if [ "$(uname -s)/$(uname -m)" != Darwin/x86_64 ]; then
    echo 'This reproduction script targets the verified macOS x86_64 build.' >&2
    exit 1
fi
mkdir -p "$build_dir"
export RUSTUP_HOME="$build_dir/rustup"
export CARGO_HOME="$build_dir/cargo"
export CARGO_TARGET_DIR="$build_dir/target"
export PATH="$CARGO_HOME/bin:$PATH"
if [ ! -d "$build_dir/source/.git" ]; then
    git init "$build_dir/source"
    git -C "$build_dir/source" fetch --depth 1 https://github.com/NVIDIA/NeMo-Relay.git "$baseline"
    git -C "$build_dir/source" checkout --detach FETCH_HEAD
fi
test "$(git -C "$build_dir/source" rev-parse HEAD)" = "$baseline"
test -z "$(git -C "$build_dir/source" status --porcelain)"
if [ ! -x "$CARGO_HOME/bin/rustc" ]; then
    rust_host=x86_64-apple-darwin
    rustup_version=1.28.2
    rustup_init_digest=20a2c6f4f17bbee73cbf8f6386a0ad13c7f7e447762f85be02f2722158f1b3f0
    curl --fail --location --silent --show-error \
        "https://static.rust-lang.org/rustup/archive/$rustup_version/$rust_host/rustup-init" -o "$build_dir/rustup-init"
    python3 -c 'import hashlib,sys; from pathlib import Path; assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2]' "$build_dir/rustup-init" "$rustup_init_digest"
    chmod u+x "$build_dir/rustup-init"
    "$build_dir/rustup-init" -y --no-modify-path --profile minimal --default-toolchain 1.96.1
fi
protoc_archive=osx-x86_64
buf_platform=Darwin-x86_64
buf_digest=ff6d0979143c661d59178a032c57be883b2ac03dc9bf7d00ffca222b0354bd46
protoc_digest=485e87088b18614c25a99b1c0627918b3ff5b9fde54922fb1c920159fab7ba29
mkdir -p "$build_dir/tools"
curl --fail --location --silent --show-error \
    "https://github.com/bufbuild/buf/releases/download/v1.75.0/buf-$buf_platform" -o "$build_dir/tools/buf"
python3 -c 'import hashlib,sys; from pathlib import Path; assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2]' "$build_dir/tools/buf" "$buf_digest"
curl --fail --location --silent --show-error \
    "https://github.com/protocolbuffers/protobuf/releases/download/v31.1/protoc-31.1-$protoc_archive.zip" -o "$build_dir/protoc.zip"
python3 -c 'import hashlib,sys; from pathlib import Path; assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2]' "$build_dir/protoc.zip" "$protoc_digest"
python3 -m zipfile -e "$build_dir/protoc.zip" "$build_dir/tools/protoc"
chmod u+x "$build_dir/tools/buf" "$build_dir/tools/protoc/bin/protoc"
export PROTOC="$build_dir/tools/protoc/bin/protoc"
export BUF="$build_dir/tools/buf"
export BUF_CACHE_DIR="$build_dir/buf-cache"
python3 -m venv "$build_dir/venv"
python_executable="$build_dir/venv/bin/python"
"$python_executable" -m pip --isolated install 'maturin==1.16.0'
"$python_executable" -m maturin build \
    --manifest-path "$build_dir/source/crates/python/Cargo.toml" \
    --locked --profile dev --out "$build_dir/wheels"
wheel_files=("$build_dir"/wheels/nemo_relay-1.0.0-*.whl)
test "${#wheel_files[@]}" -eq 1
test -f "${wheel_files[0]}"
"$python_executable" -m pip --isolated install --no-deps "${wheel_files[0]}"
# Runtime verification and all child cycles run with network access denied.
native_runner=(/usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/sandbox-exec
    -p '(version 1) (allow default) (deny network*)' "$python_executable" -B)
"${native_runner[@]}" "$research_dir/verify_native.py" \
    --source "$build_dir/source" --git-repository "$build_dir/source" \
    --wheel "${wheel_files[0]}" > "$build_dir/native-provenance.json"
"${native_runner[@]}" "$research_dir/experiment.py" --relay --provenance "$build_dir/native-provenance.json" > "$build_dir/native-results.json"
"${native_runner[@]}" "$research_dir/experiment.py" --relay --provenance "$build_dir/native-provenance.json" > "$build_dir/native-results-repeat.json"
cmp "$build_dir/native-results.json" "$build_dir/native-results-repeat.json"
echo "Verified native results and provenance: $build_dir"
