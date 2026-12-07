import { useEffect, useRef } from "react";
import type { PDFDocumentProxy, PDFPageProxy } from "pdfjs-dist";

type Props = {
  doc: PDFDocumentProxy;
  pageNumber: number;
  scale: number;
  registerRef: (pageNumber: number, el: HTMLDivElement | null) => void;
};

export function PdfPage({ doc, pageNumber, scale, registerRef }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let cancelled = false;
    let renderTask: ReturnType<PDFPageProxy["render"]> | undefined;

    async function render() {
      const page = await doc.getPage(pageNumber);
      if (cancelled) return;
      const dpr = window.devicePixelRatio || 1;
      const viewport = page.getViewport({ scale: scale * dpr });
      const canvas = canvasRef.current;
      if (!canvas) return;
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      canvas.style.width = `${Math.floor(viewport.width / dpr)}px`;
      canvas.style.height = `${Math.floor(viewport.height / dpr)}px`;
      renderTask = page.render({ canvas, viewport });
      await renderTask.promise;
    }

    render().catch(() => {
      /* render cancelled or failed; ignore stale renders */
    });

    return () => {
      cancelled = true;
      renderTask?.cancel();
    };
  }, [doc, pageNumber, scale]);

  return (
    <div className="pdf-page" ref={(el) => registerRef(pageNumber, el)}>
      <canvas ref={canvasRef} />
      <span className="page-badge">{pageNumber}</span>
    </div>
  );
}
