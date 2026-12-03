import { AnnotationMode, PDFWorker, VerbosityLevel, getDocument } from './pdfjs-6.5.438/pdf.min.mjs';

export class PdfIntakeError extends Error {}

export async function renderSinglePagePdf(file, signal) {
  const data = new Uint8Array(await file.arrayBuffer());
  signal.throwIfAborted();
  const port = new Worker(new URL('./pdfjs-6.5.438/pdf.worker.min.mjs', import.meta.url), {type:'module'});
  const worker = new PDFWorker({port, verbosity:VerbosityLevel.ERRORS});
  let timeout, cancel, renderTask;
  const stopped = new Promise((_, reject) => {
    timeout = setTimeout(() => reject(new PdfIntakeError('This PDF took too long to open. Export the page as JPEG or PNG.')), 15000);
    cancel = () => reject(signal.reason);
    signal.addEventListener('abort', cancel, {once:true});
    port.addEventListener('error', () => reject(new PdfIntakeError('The local PDF reader is unavailable. Export the page as JPEG or PNG.')), {once:true});
  });
  try {
    // Use only local bytes, never the viewer, XFA, annotation actions or network data sources.
    const loaded = getDocument({
      data, worker, disableWorkerRendering:true, enableXfa:false, useWorkerFetch:false,
      disableRange:true, disableStream:true, disableAutoFetch:true,
      useWasm:false, stopAtErrors:true, maxImageSize:16000000, canvasMaxAreaInBytes:64000000,
      verbosity:VerbosityLevel.ERRORS
    });
    const pdf = await Promise.race([loaded.promise, stopped]);
    if (pdf.numPages !== 1) {
      throw new PdfIntakeError('This PDF has ' + pdf.numPages + ' pages. Choose a single-page PDF, or export and check each page separately.');
    }
    const page = await Promise.race([pdf.getPage(1), stopped]);
    const natural = page.getViewport({scale:1});
    if (!Number.isFinite(natural.width) || !Number.isFinite(natural.height) || Math.min(natural.width,natural.height) <= 0) {
      throw new PdfIntakeError('This PDF has an invalid page size. Export the page as JPEG or PNG.');
    }
    const viewport = page.getViewport({scale:Math.min(2,1600/Math.max(natural.width,natural.height))});
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1,Math.round(viewport.width));
    canvas.height = Math.max(1,Math.round(viewport.height));
    renderTask = page.render({canvas,viewport,annotationMode:AnnotationMode.DISABLE,background:'#fff'});
    await Promise.race([renderTask.promise, stopped]);
    return canvas;
  } catch (error) {
    if (error.name === 'PasswordException') {
      throw new PdfIntakeError('This PDF is password-protected. Export the page as JPEG or PNG on your device.');
    }
    throw error;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener('abort', cancel);
    renderTask?.cancel();
    worker.destroy();
    port.terminate();
  }
}
