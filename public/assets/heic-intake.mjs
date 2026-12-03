/* Local intake only: rely on the browser's native HEVC still-image decoder. */
export const HEIC_HEADER_BYTES = 4096;
const MAX_FILE_SIZE = 8000000;
const MAX_PIXEL_COUNT = 40000000;
const MAX_SIDE = 1600;
const STILL_BRANDS = new Set(['heic', 'heix']);
const UNSUPPORTED_BRANDS = new Set(['msf1', 'hevc', 'hevx', 'hevs', 'hevm', 'avif', 'avis', 'j2ki', 'j2is', 'avci', 'avcs']);

export class HeicIntakeError extends Error {}

function fourCC(bytes, offset) {
  return String.fromCharCode(...bytes.subarray(offset, offset + 4));
}

export function isHeicHeader(bytes) {
  if (bytes.length < 16 || fourCC(bytes, 4) !== 'ftyp') return false;
  const size = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength).getUint32(0);
  // Require an explicit, fully present file-type box with 4-byte compatible brand records.
  if (size < 16 || size > Math.min(bytes.length, HEIC_HEADER_BYTES) || (size % 4) !== 0) return false;
  const brands = [fourCC(bytes, 8)];
  for (let offset = 16; offset < size; offset += 4) brands.push(fourCC(bytes, offset));
  return brands.some(brand => STILL_BRANDS.has(brand))
    && !brands.some(brand => UNSUPPORTED_BRANDS.has(brand));
}

export async function decodeHeicImage(file, signal = new AbortController().signal) {
  if (file.size > MAX_FILE_SIZE) throw new HeicIntakeError('Choose a file no larger than 8 MB.');
  const declaredType = file.type.toLowerCase();
  if (declaredType && !['image/heic', 'image/heif', 'application/octet-stream'].includes(declaredType)) {
    throw new HeicIntakeError('This photo does not match its declared file type. Export it as JPEG or PNG.');
  }
  const header = new Uint8Array(await file.slice(0, HEIC_HEADER_BYTES).arrayBuffer());
  signal.throwIfAborted();
  if (!isHeicHeader(header)) {
    throw new HeicIntakeError('This is not a supported HEIC still photo. Export it as JPEG or PNG.');
  }

  const image = new Image();
  const url = URL.createObjectURL(file.slice(0, file.size, 'image/heic'));
  let cancel, timeout;
  const stopped = new Promise((_, reject) => {
    cancel = () => reject(signal.reason);
    signal.addEventListener('abort', cancel, {once:true});
    timeout = setTimeout(() => reject(new HeicIntakeError('This HEIC photo took too long to open. Export it as JPEG or PNG.')), 15000);
  });
  try {
    image.src = url;
    try { await Promise.race([image.decode(), stopped]); }
    catch (error) {
      signal.throwIfAborted();
      if (error instanceof HeicIntakeError) throw error;
      throw new HeicIntakeError('Could not open this HEIC photo in this browser. Export it as JPEG or PNG and try again.');
    }
    signal.throwIfAborted();
    const {naturalWidth: width, naturalHeight: height} = image;
    if (!width || !height || width * height > MAX_PIXEL_COUNT) {
      throw new HeicIntakeError('This HEIC photo is too large. Choose a smaller photo or export it as JPEG or PNG.');
    }
    const scale = Math.min(1, MAX_SIDE / Math.max(width, height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    const context = canvas.getContext('2d');
    if (!context) throw new HeicIntakeError('Could not prepare this HEIC photo. Export it as JPEG or PNG.');
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener('abort', cancel);
    image.src = '';
    URL.revokeObjectURL(url);
  }
}
