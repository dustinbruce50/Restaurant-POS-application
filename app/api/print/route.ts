import { execFile } from "node:child_process"
import { resolve } from "node:path"
import { promisify } from "node:util"

export const runtime = "nodejs"

const runFile = promisify(execFile)

/** Windows virtual environments use Scripts/python.exe. */
function resolveVenvPython() {
  if (process.platform === "win32") {
    return resolve(".venv", "Scripts", "python.exe")
  }

  return resolve(".venv", "bin", "python")
}

export async function GET() {
  try {
    const { stdout, stderr } = await runFile(
      resolveVenvPython(),
      ["-B", resolve("printers/__init__.py")],
      { encoding: "utf8", timeout: 30_000 },
    )
    if (stderr.trim()) console.info(stderr.trimEnd())
    return Response.json(JSON.parse(stdout))
  } catch (error) {
    console.error("Printer discovery failed", error)
    return Response.json({ error: "Printer discovery failed" }, { status: 500 })
  }
}

export async function POST(request: Request) {
  let body: { receipt?: unknown; report?: unknown; printerId?: unknown } | null

  try {
    body = await request.json()
  } catch {
    return Response.json({ error: "Invalid JSON" }, { status: 400 })
  }

  const isReport = body?.report !== undefined
  const document = isReport ? body.report : body?.receipt
  if (typeof document !== "string" || !document.trim() || document.length > 10_000) {
    return Response.json(
      { error: `${isReport ? "Report" : "Receipt"} must be a non-empty string of up to 10,000 characters` },
      { status: 400 },
    )
  }

  const python = resolveVenvPython()
  const reportScript = resolve("app/api/print/z-report_print.py")
  const documentArg = `--${isReport ? "report" : "receipt"}=${document}`
  const printerId = body?.printerId === undefined ? "dummy" : body.printerId
  if (printerId !== "dummy") {
    const usb = typeof printerId === "string"
      ? /^usb:(\d{1,3}):(\d{1,3}):([0-9a-f]{4}):([0-9a-f]{4})$/.exec(printerId)
      : null
    if (!usb) return Response.json({ error: "Unsupported printer" }, { status: 400 })

    const [, bus, address, vendor, product] = usb
    try {
      await runFile(python, [
        "-B", isReport ? reportScript : resolve("app/api/print/real-print.py"), documentArg,
        "usb", `0x${vendor}`, `0x${product}`, "--bus", bus, "--address", address,
      ], { timeout: 30_000 })
      return Response.json({ status: "sent" })
    } catch (error) {
      const stderr = (error as { stderr?: string }).stderr
      console.error("USB printing failed", stderr?.trimEnd() || "No diagnostics available")
      return Response.json({ error: "USB printing failed" }, { status: 500 })
    }
  }

  const previewArgs = isReport
    ? ["-B", reportScript, documentArg, "dummy"]
    : ["-B", resolve("app/api/print/dummy-printer.py"), documentArg]

  try {
    const { stdout } = await runFile(python, previewArgs, {
      encoding: 'buffer',
      timeout: 5_000,
    })
    return new Response(new Uint8Array(stdout), {
      headers: {
        "Content-Type": "image/png",
      },
    })
  } catch (error) {
    const stderr = (error as { stderr?: Buffer }).stderr
    console.error("Dummy printer failed", stderr?.toString("utf8").trimEnd() || "No diagnostics available")
    return Response.json({ error: "Dummy printer failed" }, { status: 500 })
  }
}
