import { AnnotationMode, PDFWorker, VerbosityLevel, getDocument } from './pdfjs-6.5.438/pdf.min.mjs';

export class PdfIntakeError extends Error {}

export async function renderPdfPages(file, signal) {
  const data = new Uint8Array(await file.arrayBuffer());
  signal.throwIfAborted();
  const port = new Worker(new URL('./pdfjs-6.5.438/pdf.worker.min.mjs', import.meta.url), {type:'module'});
  const worker = new PDFWorker({port, verbosity:VerbosityLevel.ERRORS});
  let timeout, cancel, renderTask;
  const pages = [];
  const stopped = new Promise((_, reject) => {
    timeout = setTimeout(() => reject(new PdfIntakeError('This PDF took too long to open. Export the pages as JPEG or PNG.')), 15000);
    cancel = () => reject(signal.reason);
    signal.addEventListener('abort', cancel, {once:true});
    port.addEventListener('error', () => reject(new PdfIntakeError('The local PDF reader is unavailable. Export the pages as JPEG or PNG.')), {once:true});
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
    if (pdf.numPages < 1 || pdf.numPages > 5) {
      throw new PdfIntakeError('This PDF has ' + pdf.numPages + ' pages. Choose a PDF with at most five pages.');
    }
    for (let index = 1; index <= pdf.numPages; index++) {
      const page = await Promise.race([pdf.getPage(index), stopped]);
      const natural = page.getViewport({scale:1});
      if (!Number.isFinite(natural.width) || !Number.isFinite(natural.height) || Math.min(natural.width,natural.height) <= 0) {
        throw new PdfIntakeError('This PDF has an invalid page size. Export the pages as JPEG or PNG.');
      }
      const viewport = page.getViewport({scale:Math.min(2,1600/Math.max(natural.width,natural.height))});
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1,Math.round(viewport.width));
      canvas.height = Math.max(1,Math.round(viewport.height));
      renderTask = page.render({canvas,viewport,annotationMode:AnnotationMode.DISABLE,background:'#fff'});
      pages.push(canvas);
      await Promise.race([renderTask.promise, stopped]);
      page.cleanup();
    }
    return pages;
  } catch (error) {
    renderTask?.cancel();
    for (const canvas of pages) canvas.width = canvas.height = 0;
    if (error.name === 'PasswordException') {
      throw new PdfIntakeError('This PDF is password-protected. Export the pages as JPEG or PNG on your device.');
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
