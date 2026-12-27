#!/bin/bash
# Provision the disposable macOS 26 Intel runner. Tablet target remains ARM64e.
set -euo pipefail
test "$(uname -m)" = x86_64
test "$(brew --prefix)" = /usr/local
export HOMEBREW_NO_INSTALL_UPGRADE=1
export HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK=1
export HOMEBREW_NO_AUTO_UPDATE=1
for tool in cmake ninja pkgconf zstd; do
  command -v "$tool"
done
test -f "$(brew --prefix openssl@3)/include/openssl/evp.h"
llvm="$(brew --prefix llvm@20)"
"$llvm/bin/clang" --version
for bin in clang llvm-objcopy llvm-rc llvm-nm llvm-lib; do
  test -x "$llvm/bin/$bin" || { echo "Missing LLVM 20 tool $bin"; exit 1; }
done
brew install --force-bottle dtc bison unifdef
# The hosted image already provides both dependencies of lld@20: llvm@20 and zstd.
# Do not let a version upgrade rebuild either one on this Intel host.
brew install --force-bottle --ignore-dependencies lld@20
lld="$(brew --prefix lld@20)"
"$lld/bin/lld-link" --version
brew install mtools
for cmd in dtc mcopy mformat; do command -v "$cmd"; done
# The companion scripts use the unversioned Homebrew lookup locations.
link_prefix() {
  local src="$1" dest="$2"
  if [[ ! -e "$dest" && ! -L "$dest" ]]; then
    ln -s "$src" "$dest"
  fi
  test "$src" -ef "$dest"
}
link_prefix "$llvm" /usr/local/opt/llvm
link_prefix "$lld" /usr/local/opt/lld
test "$(brew --prefix llvm)/bin/llvm-objcopy" -ef "$llvm/bin/llvm-objcopy"

staging="$RUNNER_TEMP/dual24-host"
mkdir -p "$staging/bin"
cd "$staging"
fetch_checked() {
  local file="$1" digest="$2" url="$3"
  curl --proto '=https' --proto-redir '=https' -fsSL --retry 4 -o "$file" "$url"
  printf '%s  %s\n' "$digest" "$file" | shasum -a 256 -c -
}
fetch_checked ipsw.tgz 2d5f28e30846598c8ef9b1a222e3403b98da8b3154f274d4f39a0a18fbec3dae \
  https://github.com/blacktop/ipsw/releases/download/v3.1.763/ipsw_3.1.763_macOS_x86_64.tar.gz
tar -xzf ipsw.tgz -C bin ipsw
fetch_checked glslang.tgz acda3719606175cb4617ef6b510ddf5048d46b9106c7c4482c377b176cb43972 \
  https://github.com/KhronosGroup/glslang/releases/download/16.7.0/glslang-16.7.0-macos-universal-release.tar.gz
tar -xzf glslang.tgz bin/glslang
ln -s glslang bin/glslangValidator
bin/glslangValidator --version
bin/ipsw --help >/dev/null
echo "$staging/bin" >> "$GITHUB_PATH"
if ! command -v rustup >/dev/null; then
  fetch_checked rustup-init 33cf85df9142bc6d29cbc62fa5ca1d4c29622cddb55213a4c1a43c457fb9b2d7 \
    https://static.rust-lang.org/rustup/archive/1.29.0/x86_64-apple-darwin/rustup-init
  chmod 700 rustup-init
  ./rustup-init -y --no-modify-path --default-toolchain none --profile minimal
fi
df -h .
