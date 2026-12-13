"use client"

import { useEffect, useRef, useState } from "react"
import { IconDownload, IconPrinter } from "@tabler/icons-react"
import type { ZReport } from "@/components/shift/shift-provider"
import { zReportCsv, zReportHtml, zRows } from "@/components/shift/z-report"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { downloadFile, printHtml } from "@/lib/download"

type PrinterCandidate = { id: string; label: string; kind: "usb" | "serial" | "network" }

export function ZReportPrintControls({ report, business }: { report: ZReport; business: string }) {
  const [printerId, setPrinterId] = useState("dummy")
  const [printers, setPrinters] = useState<PrinterCandidate[]>([])
  const [discovery, setDiscovery] = useState<"loading" | "ready" | "failed">("loading")
  const [pending, setPending] = useState(false)
  const [preview, setPreview] = useState<string | null>(null)
  const [status, setStatus] = useState("")
  const printRequest = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    async function discover() {
      try {
        const response = await fetch("/api/print", { signal: controller.signal })
        if (!response.ok) throw new Error("Printer discovery failed")
        const { printers } = await response.json()
        if (controller.signal.aborted) return
        setPrinters(printers)
        setDiscovery("ready")
      } catch {
        if (!controller.signal.aborted) setDiscovery("failed")
      }
    }

    void discover()
    return () => controller.abort()
  }, [])

  useEffect(() => () => printRequest.current?.abort(), [])

  useEffect(() => {
    if (preview) return () => URL.revokeObjectURL(preview)
  }, [preview])

  function clearOutput() {
    setPreview(null)
    setStatus("")
  }

  async function printReport() {
    if (printRequest.current) return
    clearOutput()
    if (printerId === "browser") {
      if (!printHtml(`Z-report ${report.number}`, zReportHtml(report, business))) {
        setStatus("Allow pop-ups to open the print dialog.")
      }
      return
    }

    const controller = new AbortController()
    printRequest.current = controller
    setPending(true)
    try {
      const response = await fetch("/api/print", {
        method: "POST",
        signal: controller.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          printerId,
          report: JSON.stringify({ business, number: report.number, rows: zRows(report) }),
        }),
      })
      if (!response.ok) throw new Error("Print request failed")
      if (printerId === "dummy") {
        const image = await response.blob()
        if (image.type !== "image/png") throw new Error("Expected a PNG preview")
        if (!controller.signal.aborted) setPreview(URL.createObjectURL(image))
      } else {
        setStatus(`${report.number} sent to printer.`)
      }
    } catch {
      if (controller.signal.aborted) return
      setPrinterId("browser")
      setStatus("Printer output failed. Use Browser print dialog to try again.")
    } finally {
      printRequest.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }

  return (
    <>
      <div className="grid gap-2">
        <Label htmlFor="z-report-printer">Printer</Label>
        <Select value={printerId} onValueChange={(value) => {
          setPrinterId(value)
          clearOutput()
        }} disabled={pending}>
          <SelectTrigger id="z-report-printer"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="dummy">Dummy printer (preview)</SelectItem>
            <SelectItem value="browser">Browser print dialog</SelectItem>
            {printers.map((printer) => (
              <SelectItem key={printer.id} value={printer.id} disabled={printer.kind !== "usb"}>
                {printer.label}{printer.kind !== "usb" && " (not configured)"}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {discovery === "loading" && <p role="status">Looking for printers…</p>}
        {discovery === "failed" && <p role="status">Printer discovery failed.</p>}
        {status && <p role="status">{status}</p>}
      </div>
      <DialogFooter className="gap-2">
        <Button
          variant="outline"
          className="gap-1.5 rounded-xl"
          onClick={() => downloadFile(`${report.number}.csv`, zReportCsv(report), "text/csv")}
        >
          <IconDownload className="h-4 w-4" /> CSV
        </Button>
        <Button id="z-report-print-button" className="gap-1.5 rounded-xl" onClick={printReport} disabled={pending}>
          <IconPrinter className="h-4 w-4" /> {pending ? "Working…" : "Print"}
        </Button>
      </DialogFooter>
      <Dialog open={preview !== null} onOpenChange={(open) => { if (!open) setPreview(null) }}>
        <DialogContent
          className="max-h-[85dvh] grid-rows-[auto_minmax(0,1fr)] sm:max-w-md"
          onCloseAutoFocus={(event) => {
            event.preventDefault()
            document.getElementById("z-report-print-button")?.focus()
          }}
        >
          <DialogHeader>
            <DialogTitle>Z-report {report.number} preview</DialogTitle>
            <DialogDescription>80 mm thermal print preview</DialogDescription>
          </DialogHeader>
          <div className="min-h-0 overflow-y-auto">
            {preview && <img src={preview} alt={`Thermal print preview for ${report.number}`} className="mx-auto h-auto max-w-full" />}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
