import { deflateSync } from "node:zlib";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { mkdir, writeFile } from "node:fs/promises";

const extensionRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const accent = [40, 103, 167, 255];
const ring = [135, 176, 214, 255];
const white = [255, 255, 255, 255];
const glyph = [
  "11110",
  "10001",
  "10001",
  "11110",
  "10100",
  "10010",
  "10001",
];

const crcTable = new Uint32Array(256);
for (let index = 0; index < 256; index += 1) {
  let value = index;
  for (let bit = 0; bit < 8; bit += 1) {
    value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
  }
  crcTable[index] = value >>> 0;
}

function crc32(data) {
  let crc = 0xffffffff;
  for (const byte of data) crc = crcTable[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const name = Buffer.from(type, "ascii");
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const checksum = Buffer.alloc(4);
  checksum.writeUInt32BE(crc32(Buffer.concat([name, data])));
  return Buffer.concat([length, name, data, checksum]);
}

function drawIcon(size) {
  const pixels = new Uint8Array(size * size * 4);
  const center = (size - 1) / 2;
  const radius = size * 0.46;
  const thickness = Math.max(1, size * 0.025);

  function setPixel(x, y, color) {
    const offset = (y * size + x) * 4;
    pixels.set(color, offset);
  }

  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const distance = Math.hypot(x - center, y - center);
      if (distance <= radius) setPixel(x, y, accent);
      if (
        distance <= radius &&
        [0.53, 0.76].some((ratio) => Math.abs(distance - radius * ratio) <= thickness)
      ) {
        setPixel(x, y, ring);
      }
    }
  }

  const scale = Math.max(1, Math.floor(size / 10));
  const glyphWidth = 5 * scale;
  const glyphHeight = 7 * scale;
  const startX = Math.floor((size - glyphWidth) / 2);
  const startY = Math.floor((size - glyphHeight) / 2);
  glyph.forEach((row, rowIndex) => {
    [...row].forEach((filled, columnIndex) => {
      if (filled !== "1") return;
      for (let dy = 0; dy < scale; dy += 1) {
        for (let dx = 0; dx < scale; dx += 1) {
          setPixel(startX + columnIndex * scale + dx, startY + rowIndex * scale + dy, white);
        }
      }
    });
  });

  const scanlines = Buffer.alloc(size * (size * 4 + 1));
  for (let y = 0; y < size; y += 1) {
    const rowStart = y * (size * 4 + 1);
    scanlines[rowStart] = 0;
    scanlines.set(pixels.subarray(y * size * 4, (y + 1) * size * 4), rowStart + 1);
  }

  const header = Buffer.alloc(13);
  header.writeUInt32BE(size, 0);
  header.writeUInt32BE(size, 4);
  header[8] = 8;
  header[9] = 6;

  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(scanlines)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

const iconDirectory = join(extensionRoot, "icons");
await mkdir(iconDirectory, { recursive: true });
for (const size of [16, 32, 48, 128]) {
  await writeFile(join(iconDirectory, `icon${size}.png`), drawIcon(size));
}
console.log("Generated Competitor Radar icons at 16, 32, 48, and 128 pixels.");
