#!/bin/sh
# Install only the CLI. Profiles and OAuth belong to the operator.
set -eu

version=1.3.42-stable
case "$(uname -s):$(uname -m)" in
    Linux:aarch64)
        arch=arm64
        expected_deb=68013fedc5c5954f29b0bc2dae8d7ab1fcadef39a2901e59e37a9d5ac9a8819c
        expected_bin=0c867fdaf96397ccace04ee67e9557f0dd9bdd870626d7916dfda261a0070c1a
        ;;
    Linux:x86_64)
        arch=amd64
        expected_deb=2cfde821918cf2648abfc1ad086f57662091f5a73958398d3030b792dd49543b
        expected_bin=51e554964e5f1272dcdd3587af91434c6a06bb059801fb58941a081a1813bdb8
        ;;
    *) exit 0 ;;
esac

bin="$HOME/.local/bin"
target="$bin/acli"
if [ -f "$target" ] && [ -x "$target" ]; then
    exit 0
fi
if [ -e "$target" ] || [ -L "$target" ]; then
    echo "ACLI bootstrap: preserving conflicting target $target" >&2
    exit 1
fi
if command -v acli >/dev/null 2>&1; then
    exit 0
fi

mkdir -p "$bin"
stage=$(mktemp -d "$bin/.acli-bootstrap.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 1' HUP INT TERM
artifact="acli_${version}_linux_${arch}.deb"
curl -q --fail --silent --show-error --proto '=https' --proto-redir '=https' --tlsv1.2 --max-time 120 \
    --output "$stage/$artifact" "https://acli.atlassian.com/linux/deb/pool/stable/a/ac/$artifact"
actual_deb=$(sha256sum "$stage/$artifact")
if [ "${actual_deb%% *}" != "$expected_deb" ]; then
    echo "ACLI bootstrap: package checksum mismatch" >&2
    exit 1
fi

bsdtar -xOf "$stage/$artifact" data.tar.gz > "$stage/data.tar.gz"
bsdtar -xOf "$stage/data.tar.gz" ./usr/bin/acli > "$stage/acli"
actual_bin=$(sha256sum "$stage/acli")
if [ "${actual_bin%% *}" != "$expected_bin" ]; then
    echo "ACLI bootstrap: executable checksum mismatch" >&2
    exit 1
fi

chmod 0755 "$stage/acli"
mkdir "$stage/home"
reported=$(env -i HOME="$stage/home" PATH=/usr/bin:/bin "$stage/acli" --version)
case "$reported" in
    "acli version $version"*) ;;
    *)
        echo "ACLI bootstrap: staged CLI version mismatch" >&2
        exit 1
        ;;
esac

# Link from the same filesystem. Never overwrite a concurrently created target.
ln -T -- "$stage/acli" "$target"
