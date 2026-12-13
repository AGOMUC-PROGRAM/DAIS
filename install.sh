#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
if [[ $EUID == 0 ]]; then
  echo "Run as your regular Ubuntu user, without sudo." >&2
  exit 1
fi
source /etc/os-release
case "$(uname -m)" in
  x86_64) arch=x64; minimum=22.04 ;;
  aarch64|arm64) arch=arm64; minimum=24.04 ;;
  *) echo "DAIS needs 64-bit Intel/AMD or ARM Ubuntu."; exit 1 ;;
esac
echo "DAIS Mark 1 | ${PRETTY_NAME} | $arch"
if [[ $ID != ubuntu ]] || ! dpkg --compare-versions "$VERSION_ID" ge "$minimum"; then
  echo "This installer targets Ubuntu $minimum or later for $arch." >&2
  exit 1
fi
ram=$(awk '/^MemTotal:/{print int($2/1024)}' /proc/meminfo)
disk=$(df -Pm . | awk 'END{print $4}')
echo "Memory: $ram MiB | Free storage: $disk MiB"
if (( ram < 7000 )); then echo "Low memory. 8 GB RAM or more is recommended for 4B."; fi
if (( disk < 5120 )) && [[ ! -f .venv/Qwen3-4B-Q4_K_M.gguf ]]; then
  echo "Free at least 5 GiB on the installation drive." >&2
  exit 1
fi
packages=(python3 ca-certificates libgomp1 libstdc++6 libzstd1 zlib1g)
if grep -qi microsoft /proc/sys/kernel/osrelease || [[ -n ${WSL_INTEROP:-} ]]; then
  echo "Ubuntu on Windows detected. DAIS targets WSL2 (experimental)."
  if [[ $PWD =~ ^/mnt/[a-zA-Z]/ ]]; then
    echo "Copy the extracted DAIS folder to your Ubuntu home first, then run bash install.sh there." >&2
    exit 1
  fi
else
  packages+=(xdg-utils xdg-user-dirs)
fi
missing=()
for pkg in "${packages[@]}"; do
  if ! dpkg-query -W -f='${db:Status-Status}\n' "$pkg" 2>/dev/null | grep -qx installed; then
    missing+=("$pkg")
  fi
done
if (( ${#missing[@]} )); then
  echo "Ubuntu packages needed: ${missing[*]}"
  sudo apt-get update
  sudo apt-get install -y "${missing[@]}"
fi
python3 -B ubuntu_setup.py "$arch"
chmod +x start.sh
if [[ ${1:-} != --no-launch ]]; then exec ./start.sh --open; fi
