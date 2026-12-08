import type { RefObject } from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { PdfPage } from "./PdfPage";

type Props = {
  doc: PDFDocumentProxy;
  numPages: number;
  scale: number;
  scrollRef: RefObject<HTMLDivElement | null>;
  registerRef: (pageNumber: number, el: HTMLDivElement | null) => void;
  onScroll: () => void;
  dragActive?: boolean;
};

export function PdfPane({
  doc,
  numPages,
  scale,
  scrollRef,
  registerRef,
  onScroll,
  dragActive,
}: Props) {
  return (
    <div
      className={"pdf-scroll" + (dragActive ? " drag" : "")}
      ref={scrollRef}
      onScroll={onScroll}
    >
      {Array.from({ length: numPages }, (_, i) => (
        <PdfPage
          key={i + 1}
          doc={doc}
          pageNumber={i + 1}
          scale={scale}
          registerRef={registerRef}
        />
      ))}
    </div>
  );
}
