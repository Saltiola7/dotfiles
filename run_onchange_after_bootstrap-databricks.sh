#!/bin/sh
# Install only the CLI. Profiles and OAuth belong to the operator.
set -eu

version=1.20.0
case "$(uname -s):$(uname -m)" in
    Linux:aarch64)
        arch=arm64
        expected=98732c98d9ab202094c486fe9e434c7f90b0018904cb13bc5a3dba29cd15a71c
        ;;
    Linux:x86_64)
        arch=amd64
        expected=98e5b44ab804f5039854ae1259b1ad261547988ee1579075c820052dc7551ada
        ;;
    *) exit 0 ;;
esac

bin="$HOME/.local/bin"
target="$bin/databricks"
if [ -f "$target" ] && [ -x "$target" ]; then
    exit 0
fi
if [ -e "$target" ] || [ -L "$target" ]; then
    echo "Databricks bootstrap: preserving conflicting target $target" >&2
    exit 1
fi
if command -v databricks >/dev/null 2>&1; then
    exit 0
fi

mkdir -p "$bin"
stage=$(mktemp -d "$bin/.databricks-bootstrap.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 1' HUP INT TERM
artifact="databricks_cli_${version}_linux_${arch}.tar.gz"
curl -q --fail --location --silent --show-error --proto '=https' --max-time 120 \
    --output "$stage/$artifact" "https://github.com/databricks/cli/releases/download/v$version/$artifact"
actual=$(sha256sum "$stage/$artifact")
if [ "${actual%% *}" != "$expected" ]; then
    echo "Databricks bootstrap: archive checksum mismatch" >&2
    exit 1
fi

tar -xOzf "$stage/$artifact" databricks > "$stage/databricks"
chmod 0755 "$stage/databricks"
mkdir "$stage/home"
reported=$(env -i HOME="$stage/home" PATH=/usr/bin:/bin DATABRICKS_CLI_SKIP_UPDATE_CHECK=1 \
    "$stage/databricks" version)
if [ "$reported" != "Databricks CLI v$version" ]; then
    echo "Databricks bootstrap: staged CLI version mismatch" >&2
    exit 1
fi

# Link from the same filesystem. Never overwrite a concurrently created target.
ln -T -- "$stage/databricks" "$target"
