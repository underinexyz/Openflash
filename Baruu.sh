#!/usr/bin/env bash
set -Eeuo pipefail

# Bitflash 1.2.39 official Miner — Codespaces setup
# Reuses Bootstrap V2; does NOT delete existing chain/wallet data.

VERSION="1.2.39"
WALLET="BK79HGarV3WjD9yzk6EmTPbEXMRPLGG8hw"
THREADS=3
ARCHIVE_NAME="bitflash-bootstrap-codespaces-v2.tar.gz"
RELEASE_BASE="https://gitlab.com/bitflash-dev/bitflash/-/releases/v${VERSION}/downloads"
PACKAGE="Bitflash-Miner-${VERSION}-linux.tar.gz"
PACKAGE_SHA256="2ca9d51149f54b0579f967cb37cd68f21f7e65754466d42f02c2e472b7a98903"
KEY_FINGERPRINT="910A2B4CCA879E81FB4B2AEA1D4A53D3B78AA4B8"
HOME_DIR="${HOME}"
DATA="${HOME_DIR}/.bitflash-p2pool"
DEFAULT_DATA="${HOME_DIR}/.bitflash"
INSTALL="${HOME_DIR}/bitflash-miner-${VERSION}"
LOGDIR="${HOME_DIR}/bitflash-logs"
mkdir -p "$LOGDIR"

say(){ printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
die(){ echo "GAGAL: $*" >&2; exit 1; }
trap 'echo; echo "Setup berhenti pada baris $LINENO. Log: $LOGDIR";' ERR

[[ "$(uname -m)" == "x86_64" ]] || die "Codespaces harus Linux x86_64."
command -v curl >/dev/null || die "curl tidak tersedia."
command -v tar >/dev/null || die "tar tidak tersedia."
command -v sha256sum >/dev/null || die "sha256sum tidak tersedia."

say "Memeriksa Bootstrap V2 di repo/workspace..."
BOOT=""
for candidate in \
  "$PWD/$ARCHIVE_NAME" \
  "$PWD/bitflash-bootstrap-codespaces.tar.gz" \
  "$HOME_DIR/$ARCHIVE_NAME" \
  "/workspaces/$ARCHIVE_NAME"; do
  if [[ -f "$candidate" ]]; then BOOT="$candidate"; break; fi
done

# Jika bootstrap sudah pernah diekstrak ke DATA, arsip tidak wajib ada.
if [[ ! -f "$DATA/blkindex.dat" && -z "$BOOT" ]]; then
  die "Bootstrap V2 tidak ditemukan. Letakkan $ARCHIVE_NAME di folder utama repo (jangan ekstrak manual)."
fi

if [[ -n "$BOOT" ]]; then
  ACTUAL="$(sha256sum "$BOOT" | awk '{print $1}')"
  EXPECTED="44fc38f42c5fe5e5d7cab5bf44177f5febbd782e740e0ca9f6a059d36a5eb4ed"
  [[ "$ACTUAL" == "$EXPECTED" ]] || die "Checksum Bootstrap V2 tidak cocok. Arsip tidak disentuh."
fi

say "Menghentikan proses Bitflash/XMRig lama (jika ada)..."
pkill -x bitflash-node 2>/dev/null || true
pkill -x bitflash 2>/dev/null || true
pkill -x xmrig 2>/dev/null || true
sleep 2

say "Menyiapkan data chain tanpa menghapus data yang ada..."
mkdir -p "$DATA"
if [[ ! -f "$DATA/blkindex.dat" ]]; then
  tar -xzf "$BOOT" -C "$DATA"
fi
[[ -f "$DATA/blkindex.dat" ]] || die "blkindex.dat tidak ditemukan setelah ekstraksi."
[[ -f "$DATA/blk0001.dat" ]] || die "blk0001.dat tidak ditemukan setelah ekstraksi."

# Official Miner defaults to ~/.bitflash. Point that path to the already
# bootstrapped directory only if it is not already occupied by real data.
if [[ -e "$DEFAULT_DATA" && ! -L "$DEFAULT_DATA" ]]; then
  die "$DEFAULT_DATA sudah berisi direktori nyata. Demi keamanan tidak ditimpa. Data bootstrap tetap aman di $DATA."
fi
if [[ -L "$DEFAULT_DATA" ]]; then
  TARGET="$(readlink -f "$DEFAULT_DATA" || true)"
  [[ "$TARGET" == "$(readlink -f "$DATA")" ]] || die "$DEFAULT_DATA adalah symlink ke lokasi lain; tidak diubah."
elif [[ ! -e "$DEFAULT_DATA" ]]; then
  ln -s "$DATA" "$DEFAULT_DATA"
fi

say "Mengunduh Bitflash Miner resmi v${VERSION}..."
mkdir -p "$INSTALL"
TMP="$INSTALL/$PACKAGE.part"
curl -fL --retry 4 --retry-delay 2 "$RELEASE_BASE/$PACKAGE" -o "$TMP"
GOT="$(sha256sum "$TMP" | awk '{print $1}')"
[[ "$GOT" == "$PACKAGE_SHA256" ]] || die "Checksum paket Miner tidak cocok."
mv "$TMP" "$INSTALL/$PACKAGE"

say "Mengekstrak paket..."
mkdir -p "$INSTALL/package"
tar -xzf "$INSTALL/$PACKAGE" -C "$INSTALL/package"
MINE="$(find "$INSTALL/package" -type f -name mine.sh -print -quit)"
[[ -n "$MINE" ]] || die "mine.sh tidak ditemukan dalam paket resmi."
chmod +x "$MINE"
MINER_DIR="$(dirname "$MINE")"

# Set XMRig CPU thread hint where the official bundle has a config file.
# This is a hint; launcher/node behavior remains owned by official mine.sh.
CFG="$(find "$MINER_DIR" -type f -name config.json -print -quit)"
if [[ -n "$CFG" ]] && command -v python3 >/dev/null; then
  python3 - "$CFG" "$THREADS" <<'PY'
import json,sys
p,n=sys.argv[1],int(sys.argv[2])
with open(p,encoding="utf-8") as f: d=json.load(f)
cpu=d.setdefault("cpu",{})
cpu["max-threads-hint"]=n
with open(p,"w",encoding="utf-8") as f: json.dump(d,f,indent=2)
PY
fi

say "Paket siap. Memulai launcher resmi: pool zero/P2Pool, wallet lama, 3 thread."
say "Data chain: $DATA (Bootstrap V2, bukan genesis)."
cd "$MINER_DIR"
nohup bash "$MINE" "$WALLET" >"$LOGDIR/miner-launcher.log" 2>&1 </dev/null &
echo $! > "$LOGDIR/launcher.pid"
sleep 5

if kill -0 "$(cat "$LOGDIR/launcher.pid")" 2>/dev/null; then
  say "Launcher berjalan. PID $(cat "$LOGDIR/launcher.pid")."
else
  tail -n 80 "$LOGDIR/miner-launcher.log" || true
  die "Launcher berhenti saat startup."
fi

cat <<EOF

SETUP SELESAI DIMULAI
- Versi: Bitflash Miner ${VERSION}
- Mode: pool zero / P2Pool resmi
- Wallet payout: ${WALLET}
- Thread hint: ${THREADS}
- Bootstrap: ${DATA}
- Log: ${LOGDIR}/miner-launcher.log

Catatan:
Node harus melanjutkan sync dari blok Bootstrap V2 (sekitar 104.760),
bukan mengunduh ulang dari genesis. Mining baru benar-benar terkonfirmasi
setelah log menunjukkan node tersambung/sinkron dan XMRig menerima job/share.
EOF
