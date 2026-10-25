// Checks a chosen photo and shrinks it in the browser before upload, so a 5 MB phone
// photo usually travels as a few hundred KB. The server checks type and size again.

export const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png"];
const MAX_SIDE = 1600;
const JPEG_QUALITY = 0.82;

export function checkPhoto(file: File): string | null {
  if (!ACCEPTED.includes(file.type)) return "The photo must be a JPG or PNG image";
  if (file.size > MAX_PHOTO_BYTES) return "The photo must be at most 5 MB";
  return null;
}

function readAsDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

export async function shrinkPhoto(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
  // If the browser cannot re-encode, send the original; the server still checks it.
  return readAsDataUrl(blob && blob.size < file.size ? blob : file);
}
